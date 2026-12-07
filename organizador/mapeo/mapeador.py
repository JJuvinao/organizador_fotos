"""Mapeo foto por foto: detección, calidad, puntos faciales y huellas."""

from pathlib import Path
from typing import Callable

import numpy as np

import config
from organizador.almacen import Almacen, crear_foto_id
from organizador.instancia import Instancia
from organizador.mapeo.calidad import evaluar_calidad
from organizador.mapeo.detector import detectar_rostros
from organizador.mapeo.huellas import calcular_huella
from organizador.mapeo.imagen import abrir_imagen, ampliar_caja, listar_fotos, recortar_rostro
from organizador.mapeo.modelos import ErrorModelo, precargar_modelos
from organizador.mapeo.puntos import detectar_puntos
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _io_min(caja_a: tuple[int, int, int, int], caja_b: tuple[int, int, int, int]) -> float:
    x1, y1, w1, h1 = caja_a
    x2, y2, w2, h2 = caja_b
    xi = max(x1, x2)
    yi = max(y1, y2)
    wi = min(x1 + w1, x2 + w2) - xi
    hi = min(y1 + h1, y2 + h2) - yi
    if wi <= 0 or hi <= 0:
        return 0.0
    inter = wi * hi
    area_min = min(w1 * h1, w2 * h2)
    return inter / area_min if area_min > 0 else 0.0


def _marcar_duplicados(
    rostros: list[RostroRegistro],
    huellas_locales: dict[int, np.ndarray],
) -> None:
    """Marca con aviso='duplicado' el rostro de menor área cuando dos cajas se solapan y coinciden."""
    for i in range(len(rostros)):
        ra = rostros[i]
        if ra.estado != "mapeado" or ra.aviso == "duplicado" or ra.indice not in huellas_locales:
            continue
        for j in range(i + 1, len(rostros)):
            rb = rostros[j]
            if rb.estado != "mapeado" or rb.aviso == "duplicado" or rb.indice not in huellas_locales:
                continue
            if _io_min(ra.caja, rb.caja) >= config.DUPLICADO_IOU_MIN:
                dist = float(np.linalg.norm(huellas_locales[ra.indice] - huellas_locales[rb.indice]))
                if dist < config.DUPLICADO_DIST_MAX:
                    area_a = ra.caja[2] * ra.caja[3]
                    area_b = rb.caja[2] * rb.caja[3]
                    if area_a < area_b:
                        ra.aviso = "duplicado"
                        break
                    else:
                        rb.aviso = "duplicado"


def mapear_foto(ruta: Path, ruta_relativa: str, almacen: Almacen) -> FotoRegistro:
    """Procesa una foto individual, guarda registro, miniaturas y huellas válidas."""
    foto_id = crear_foto_id(ruta_relativa)
    try:
        imagen = abrir_imagen(ruta)
    except Exception as exc:
        registro = FotoRegistro(
            foto_id=foto_id,
            ruta_relativa=ruta_relativa,
            estado="error",
            motivo=str(exc),
            rostros=[],
        )
        almacen.guardar_foto(registro)
        return registro

    try:
        cajas = detectar_rostros(imagen)
        if not cajas:
            registro = FotoRegistro(
                foto_id=foto_id,
                ruta_relativa=ruta_relativa,
                estado="sin_rostro",
                motivo=None,
                rostros=[],
            )
            almacen.guardar_foto(registro)
            return registro

        rostros: list[RostroRegistro] = []
        huellas_locales: dict[int, np.ndarray] = {}
        for indice, caja in enumerate(cajas):
            caja_ampliada = ampliar_caja(caja, imagen.size)
            recorte_pil = recortar_rostro(imagen, caja_ampliada)
            recorte_np = np.asarray(recorte_pil)

            motivo = evaluar_calidad(recorte_np)
            puntos: list[tuple[float, float]] | None = None
            aviso: str | None = None

            if motivo is None:
                puntos = detectar_puntos(imagen, caja_ampliada)
                if puntos is None:
                    aviso = "sin_puntos"

                try:
                    caja_huella = ampliar_caja(caja, imagen.size, margen=config.MARGEN_HUELLA)
                    recorte_huella = np.asarray(recortar_rostro(imagen, caja_huella))
                    huella = calcular_huella(recorte_huella)
                except Exception:
                    huella = None
                    motivo = "sin_huella"

                if motivo is None and huella is not None:
                    almacen.guardar_huella((foto_id, indice), huella)
                    huellas_locales[indice] = huella

            almacen.guardar_miniatura((foto_id, indice), recorte_pil)
            rostros.append(
                RostroRegistro(
                    indice=indice,
                    caja=caja,
                    puntos=puntos,
                    estado="mapeado" if motivo is None else "fallido",
                    motivo=motivo,
                    aviso=aviso,
                )
            )

        _marcar_duplicados(rostros, huellas_locales)
        estado_foto = "con_fallos" if any(r.estado == "fallido" for r in rostros) else "mapeada"
        registro = FotoRegistro(
            foto_id=foto_id,
            ruta_relativa=ruta_relativa,
            estado=estado_foto,
            motivo=None,
            rostros=rostros,
        )
        almacen.guardar_foto(registro)
        return registro
    except (OSError, ErrorModelo):
        raise
    except Exception as exc:
        registro = FotoRegistro(
            foto_id=foto_id,
            ruta_relativa=ruta_relativa,
            estado="error",
            motivo=f"{type(exc).__name__}: {exc}",
            rostros=[],
        )
        almacen.guardar_foto(registro)
        return registro
    finally:
        imagen.close()


def mapear_instancia(
    instancia: Instancia,
    progreso: Callable[[int, int], None] | None = None,
) -> list[FotoRegistro]:
    """Mapea todas las fotos pendientes de una instancia, una por una."""
    precargar_modelos()
    rutas = listar_fotos(instancia.originales)
    total = len(rutas)
    registros: list[FotoRegistro] = []

    for i, ruta in enumerate(rutas, start=1):
        ruta_rel = ruta.relative_to(instancia.originales).as_posix()
        foto_id = crear_foto_id(ruta_rel)
        existente = instancia.almacen.cargar_foto(foto_id)
        if existente is not None:
            registros.append(existente)
        else:
            registros.append(mapear_foto(ruta, ruta_rel, instancia.almacen))

        if progreso is not None:
            progreso(i, total)

    instancia.establecer_estado("mapeada")
    return registros
