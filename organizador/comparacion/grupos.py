"""Comparación de personas individuales contra fotos grupales y entre grupos."""

from dataclasses import dataclass
import numpy as np

import config
from organizador.comparacion.individuales import (
    Persona,
    agrupar_individuales,
    separar_individuales_y_grupos,
)
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroId


@dataclass
class ResultadoComparacion:
    por_persona: dict[int, list[str]]  # persona_id -> foto_ids (individuales + grupales asignadas)
    grupos_sin_coincidencia: list[str]
    sin_rostro: list[str]
    revisar: list[str]
    errores: list[str]


def _rostros_comparables(
    registro: FotoRegistro,
    huellas: dict[RostroId, np.ndarray],
) -> list[RostroId]:
    return [
        (registro.foto_id, r.indice)
        for r in registro.rostros
        if r.estado == "mapeado" and (registro.foto_id, r.indice) in huellas
    ]


def _distancia_rostro_a_persona(
    rostro_vec: np.ndarray,
    rostros_persona: list[RostroId],
    huellas: dict[RostroId, np.ndarray],
) -> float:
    dists = [
        float(np.linalg.norm(rostro_vec - huellas[rid]))
        for rid in rostros_persona
        if rid in huellas
    ]
    return float(np.mean(dists)) if dists else float("inf")


def _distancia_foto_a_persona(
    comparables: list[RostroId],
    rostros_persona: list[RostroId],
    huellas: dict[RostroId, np.ndarray],
) -> tuple[float, RostroId | None]:
    mejor_dist = float("inf")
    mejor_rostro: RostroId | None = None
    for rid in comparables:
        d = _distancia_rostro_a_persona(huellas[rid], rostros_persona, huellas)
        if d < mejor_dist:
            mejor_dist = d
            mejor_rostro = rid
    return mejor_dist, mejor_rostro


def comparar(
    personas: list[Persona],
    grupos: list[FotoRegistro],
    huellas: dict[RostroId, np.ndarray],
    umbral: float | None = None,
) -> ResultadoComparacion:
    """Asigna fotos grupales a personas existentes o las compara entre sí."""
    if umbral is None:
        umbral = config.UMBRAL_GRUPO

    personas_ordenadas = sorted(personas, key=lambda p: (-len(p.fotos), p.id))
    por_persona: dict[int, list[str]] = {
        p.id: list(dict.fromkeys(p.fotos)) for p in personas_ordenadas
    }

    revisar: list[str] = []
    grupos_pendientes: list[FotoRegistro] = []

    for g in grupos:
        if _rostros_comparables(g, huellas):
            grupos_pendientes.append(g)
        else:
            revisar.append(g.foto_id)

    # 1-3. Recorrer personas de más a menos fotos y retirar la foto completa al coincidir
    for persona in personas_ordenadas:
        restantes: list[FotoRegistro] = []
        for g in grupos_pendientes:
            comparables = _rostros_comparables(g, huellas)
            dist, _ = _distancia_foto_a_persona(comparables, persona.rostros, huellas)
            if dist < umbral:
                por_persona[persona.id].append(g.foto_id)
            else:
                restantes.append(g)
        grupos_pendientes = restantes

    # 4. Comparar grupos restantes entre sí
    siguiente_id = max(por_persona.keys(), default=0) + 1
    grupos_sin_coincidencia: list[str] = []

    while grupos_pendientes:
        base = grupos_pendientes.pop(0)
        comp_base = _rostros_comparables(base, huellas)
        coincidencias: list[FotoRegistro] = []

        for rid_base in comp_base:
            rostros_persona = [rid_base]
            restantes = []
            for otro in grupos_pendientes:
                comp_otro = _rostros_comparables(otro, huellas)
                dist, mejor_rid = _distancia_foto_a_persona(comp_otro, rostros_persona, huellas)
                if dist < umbral and mejor_rid is not None:
                    coincidencias.append(otro)
                    rostros_persona.append(mejor_rid)
                else:
                    restantes.append(otro)
            grupos_pendientes = restantes
            if coincidencias:
                break

        if coincidencias:
            por_persona[siguiente_id] = [base.foto_id] + [c.foto_id for c in coincidencias]
            siguiente_id += 1
        else:
            if any(r.estado == "fallido" for r in base.rostros):
                revisar.append(base.foto_id)
            else:
                grupos_sin_coincidencia.append(base.foto_id)

    return ResultadoComparacion(
        por_persona=por_persona,
        grupos_sin_coincidencia=grupos_sin_coincidencia,
        sin_rostro=[],
        revisar=revisar,
        errores=[],
    )


def comparar_instancia(instancia: Instancia) -> ResultadoComparacion:
    """Ejecuta la comparación completa sobre los datos mapeados de una instancia."""
    registros = instancia.almacen.listar_fotos()
    sin_rostro = [r.foto_id for r in registros if r.estado == "sin_rostro"]
    errores = [r.foto_id for r in registros if r.estado == "error"]

    individuales, grupos = separar_individuales_y_grupos(registros)
    huellas: dict[RostroId, np.ndarray] = {}
    revisar_ind: list[str] = []

    for reg in individuales:
        r = reg.rostros[0]
        if r.estado == "mapeado":
            rid = (reg.foto_id, r.indice)
            huellas[rid] = instancia.almacen.cargar_huella(rid)
        else:
            revisar_ind.append(reg.foto_id)

    for reg in grupos:
        for r in reg.rostros:
            if r.estado == "mapeado":
                rid = (reg.foto_id, r.indice)
                huellas[rid] = instancia.almacen.cargar_huella(rid)

    huellas_ind = {
        (reg.foto_id, reg.rostros[0].indice): huellas[(reg.foto_id, reg.rostros[0].indice)]
        for reg in individuales
        if reg.rostros[0].estado == "mapeado"
    }
    personas = agrupar_individuales(huellas_ind)
    resultado = comparar(personas, grupos, huellas)
    resultado.sin_rostro = sin_rostro
    resultado.errores = errores
    resultado.revisar = revisar_ind + resultado.revisar

    instancia.establecer_estado("comparada")
    return resultado
