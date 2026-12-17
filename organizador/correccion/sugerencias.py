"""Sugerencias de reubicación, sospecha de mezclas y pares para juntar."""

from dataclasses import dataclass
import numpy as np

import config
from organizador.correccion.estado import EstadoCorreccion
from organizador.instancia import Instancia


@dataclass
class Candidata:
    carpeta: str
    distancia: float


@dataclass
class Propuesta:
    foto_id: str
    segura: bool
    candidatas: list[Candidata]


def _cargar_huella_segura(inst: Instancia, foto_id: str, rostro: int | None) -> np.ndarray | None:
    if rostro is None:
        return None
    try:
        return inst.almacen.cargar_huella((foto_id, rostro))
    except FileNotFoundError:
        return None


def _ejemplos_por_persona(
    inst: Instancia,
    estado: EstadoCorreccion,
) -> dict[str, list[np.ndarray]]:
    """Devuelve las huellas representantes actuales de cada carpeta persona_N."""
    ejemplos: dict[str, list[np.ndarray]] = {}
    for u in estado.ubicaciones.values():
        if not u.carpeta.startswith("persona_"):
            continue
        vec = _cargar_huella_segura(inst, u.foto_id, u.rostro)
        if vec is not None:
            ejemplos.setdefault(u.carpeta, []).append(vec)
    return ejemplos


def proponer(inst: Instancia, estado: EstadoCorreccion) -> list[Propuesta]:
    """Propone hasta MAX_CANDIDATAS carpetas persona_N para cada foto en por_organizar."""
    ejemplos = _ejemplos_por_persona(inst, estado)
    pendientes = sorted(
        (u for u in estado.ubicaciones.values() if u.carpeta == "por_organizar"),
        key=lambda u: u.foto_id,
    )

    propuestas: list[Propuesta] = []
    for u in pendientes:
        vec = _cargar_huella_segura(inst, u.foto_id, u.rostro)
        if vec is None or not ejemplos:
            propuestas.append(Propuesta(foto_id=u.foto_id, segura=False, candidatas=[]))
            continue

        candidatas: list[Candidata] = []
        for carpeta, lista_vecs in ejemplos.items():
            if carpeta == u.origen:
                continue
            dist = float(np.mean([float(np.linalg.norm(vec - v)) for v in lista_vecs]))
            candidatas.append(Candidata(carpeta=carpeta, distancia=dist))

        candidatas.sort(key=lambda c: (c.distancia, c.carpeta))
        candidatas = candidatas[: config.MAX_CANDIDATAS]

        segura = False
        if candidatas and candidatas[0].distancia < config.UMBRAL_SEGURA:
            if len(candidatas) == 1 or (
                candidatas[1].distancia - candidatas[0].distancia >= config.MARGEN_SEGURA
            ):
                segura = True

        propuestas.append(
            Propuesta(foto_id=u.foto_id, segura=segura, candidatas=candidatas)
        )

    return propuestas
