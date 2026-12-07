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
