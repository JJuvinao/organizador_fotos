"""Tipos de datos compartidos entre las etapas del organizador."""

from dataclasses import dataclass
from typing import Literal

RostroId = tuple[str, int]  # (foto_id, indice_de_rostro)


@dataclass
class RostroRegistro:
    indice: int
    caja: tuple[int, int, int, int]  # x, y, ancho, alto en píxeles de la imagen ya orientada
    puntos: list[tuple[float, float]] | None
    estado: Literal["mapeado", "fallido"]
    motivo: str | None  # "muy_pequeno" | "borroso" | "oscuro" | "sobreexpuesto" | "sin_puntos" | "sin_huella"


@dataclass
class FotoRegistro:
    foto_id: str  # sha1 de la ruta relativa
    ruta_relativa: str
    estado: Literal["mapeada", "con_fallos", "sin_rostro", "error"]
    motivo: str | None  # solo para "error"
    rostros: list[RostroRegistro]
