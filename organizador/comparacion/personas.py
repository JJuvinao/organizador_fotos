"""Agrupamiento conjunto de todos los rostros y asignación por frecuencia."""

from dataclasses import dataclass, field
import numpy as np
from scipy.spatial.distance import pdist, squareform

import config
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroId


@dataclass
class Persona:
    id: int
    rostros: list[RostroId]
    fotos: list[str]  # foto_id, sin repetir


@dataclass
class ResultadoComparacion:
    por_persona: dict[int, list[str]]
    grupos_sin_coincidencia: list[str]
    sin_rostro: list[str]
    revisar: list[str]
    errores: list[str]
    rostro_por_foto: dict[str, int] = field(default_factory=dict)


def agrupar_rostros(
    huellas: dict[RostroId, np.ndarray],
    umbral: float | None = None,
) -> list[Persona]:
    """Agrupa todos los rostros con UPGMA impidiendo unir rostros de la misma foto."""
    if umbral is None:
        umbral = config.UMBRAL_PERSONA

    if not huellas:
        return []

    ids = sorted(huellas.keys())
    n = len(ids)
    if n == 1:
        rid = ids[0]
        return [Persona(id=1, rostros=[rid], fotos=[rid[0]])]

    vectores = np.stack([np.asarray(huellas[rid], dtype=np.float32) for rid in ids])
    matriz = squareform(pdist(vectores, metric="euclidean")).astype(np.float64)
    np.fill_diagonal(matriz, np.inf)

    # Prohibir fusionar rostros que pertenecen a la misma foto
    fotos_ids = [rid[0] for rid in ids]
    for i in range(n):
        fi = fotos_ids[i]
        for j in range(i + 1, n):
            if fotos_ids[j] == fi:
                matriz[i, j] = np.inf
                matriz[j, i] = np.inf

    miembros: list[list[RostroId]] = [[rid] for rid in ids]
    fotos_por_grupo: list[set[str]] = [{rid[0]} for rid in ids]
    tamano = np.ones(n, dtype=np.float64)
    activo = np.ones(n, dtype=bool)

    for _ in range(n - 1):
        idx_flat = int(np.argmin(matriz))
        i = idx_flat // n
        j = idx_flat % n
        dist_min = matriz[i, j]
        if not np.isfinite(dist_min) or dist_min >= umbral:
            break

        if i > j:
            i, j = j, i

        ni = tamano[i]
        nj = tamano[j]
        # Actualización UPGMA vectorizada
        nueva_fila = (ni * matriz[i, :] + nj * matriz[j, :]) / (ni + nj)
        # Si alguno era inf (misma foto o inactivo), permanece inf
        inf_mask = (~np.isfinite(matriz[i, :])) | (~np.isfinite(matriz[j, :]))
        nueva_fila[inf_mask] = np.inf
        nueva_fila[i] = np.inf
        nueva_fila[j] = np.inf

        matriz[i, :] = nueva_fila
        matriz[:, i] = nueva_fila
        matriz[j, :] = np.inf
        matriz[:, j] = np.inf

        tamano[i] = ni + nj
        fotos_por_grupo[i] |= fotos_por_grupo[j]
        miembros[i].extend(miembros[j])
        activo[j] = False

    grupos_activos = [sorted(miembros[i]) for i in range(n) if activo[i]]
    grupos_activos.sort(
        key=lambda rostros: (-len({r[0] for r in rostros}), rostros[0])
    )

    personas: list[Persona] = []
    for idx, rostros in enumerate(grupos_activos, start=1):
        fotos = sorted({r[0] for r in rostros})
        personas.append(Persona(id=idx, rostros=rostros, fotos=fotos))
    return personas


def asignar_fotos(
    personas: list[Persona],
    registros: list[FotoRegistro],
) -> ResultadoComparacion:
    """Asigna cada foto a la persona más frecuente entre sus rostros o a su carpeta especial."""
    personas_por_foto: dict[str, list[Persona]] = {}
    for p in personas:
        for fid in p.fotos:
            personas_por_foto.setdefault(fid, []).append(p)

    # Clave de orden determinista para una persona: (-n_fotos, min(rostros))
    clave_persona = {
        p.id: (-len(p.fotos), min(p.rostros))
        for p in personas
    }

    asignadas_por_persona: dict[int, list[str]] = {}
    rostro_por_foto: dict[str, int] = {}
    grupos_sin_coincidencia: list[str] = []
    sin_rostro: list[str] = []
    revisar: list[str] = []
    errores: list[str] = []

    for reg in sorted(registros, key=lambda r: r.foto_id):
        if reg.estado == "sin_rostro":
            sin_rostro.append(reg.foto_id)
            continue
        if reg.estado == "error":
            errores.append(reg.foto_id)
            continue

        candidatas = personas_por_foto.get(reg.foto_id, [])
        if not candidatas:
            revisar.append(reg.foto_id)
            continue

        elegida = min(candidatas, key=lambda p: clave_persona[p.id])
        rostro_elegido = min(idx for fid_r, idx in elegida.rostros if fid_r == reg.foto_id)
        if len(reg.rostros) >= 2 and len(elegida.fotos) == 1:
            grupos_sin_coincidencia.append(reg.foto_id)
        else:
            asignadas_por_persona.setdefault(elegida.id, []).append(reg.foto_id)
            rostro_por_foto[reg.foto_id] = rostro_elegido

    # Numerar persona_N de más fotos asignadas a menos
    grupos_ordenados = sorted(
        asignadas_por_persona.items(),
        key=lambda item: (-len(item[1]), clave_persona[item[0]]),
    )
    por_persona: dict[int, list[str]] = {
        nuevo_id: sorted(fids)
        for nuevo_id, (_, fids) in enumerate(grupos_ordenados, start=1)
    }

    return ResultadoComparacion(
        por_persona=por_persona,
        grupos_sin_coincidencia=sorted(grupos_sin_coincidencia),
        sin_rostro=sorted(sin_rostro),
        revisar=sorted(revisar),
        errores=sorted(errores),
        rostro_por_foto=rostro_por_foto,
    )


def comparar_instancia(instancia: Instancia) -> ResultadoComparacion:
    """Ejecuta el agrupamiento y asignación sobre los datos mapeados, excluyendo duplicados."""
    registros = instancia.almacen.listar_fotos()
    huellas: dict[RostroId, np.ndarray] = {}
    for reg in registros:
        for r in reg.rostros:
            if r.estado == "mapeado" and r.aviso != "duplicado":
                rid = (reg.foto_id, r.indice)
                huellas[rid] = instancia.almacen.cargar_huella(rid)

    personas = agrupar_rostros(huellas)
    resultado = asignar_fotos(personas, registros)
    instancia.establecer_estado("comparada")
    return resultado
