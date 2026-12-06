"""Agrupamiento jerárquico de fotos individuales por persona."""

from dataclasses import dataclass
import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import pdist

import config
from organizador.modelos_datos import FotoRegistro, RostroId


@dataclass
class Persona:
    id: int
    rostros: list[RostroId]
    fotos: list[str]  # foto_id, sin repetir


def separar_individuales_y_grupos(
    registros: list[FotoRegistro],
) -> tuple[list[FotoRegistro], list[FotoRegistro]]:
    """Separa registros con 1 rostro detectado (individuales) de 2 o más (grupos)."""
    individuales = [r for r in registros if len(r.rostros) == 1]
    grupos = [r for r in registros if len(r.rostros) >= 2]
    return individuales, grupos


def agrupar_individuales(
    huellas: dict[RostroId, np.ndarray],
    umbral: float | None = None,
) -> list[Persona]:
    """Agrupa huellas de individuales usando linkage 'average' con corte por distancia."""
    if umbral is None:
        umbral = config.UMBRAL_PERSONA

    if not huellas:
        return []

    ids = list(huellas.keys())
    if len(ids) == 1:
        rid = ids[0]
        return [Persona(id=1, rostros=[rid], fotos=[rid[0]])]

    vectores = np.stack([np.asarray(huellas[rid], dtype=np.float32) for rid in ids])
    distancias = pdist(vectores, metric="euclidean")
    enlace = linkage(distancias, method="average")
    etiquetas = fcluster(enlace, t=umbral, criterion="distance")

    clusters: dict[int, list[RostroId]] = {}
    for rid, etq in zip(ids, etiquetas):
        clusters.setdefault(int(etq), []).append(rid)

    grupos_ordenados = sorted(
        clusters.values(),
        key=lambda rostros: (-len(dict.fromkeys(r[0] for r in rostros)), rostros[0][0]),
    )

    personas: list[Persona] = []
    for idx, rostros in enumerate(grupos_ordenados, start=1):
        fotos = list(dict.fromkeys(r[0] for r in rostros))
        personas.append(Persona(id=idx, rostros=rostros, fotos=fotos))
    return personas
