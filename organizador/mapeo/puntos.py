"""Detección y dibujo de puntos faciales con MediaPipe Face Landmarker."""

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from mediapipe import Image as MPImage, ImageFormat
from mediapipe.tasks.python.core.base_options import BaseOptions
from mediapipe.tasks.python.vision import (
    FaceLandmarker,
    FaceLandmarkerOptions,
    RunningMode,
)

from organizador.mapeo.modelos import ErrorModelo

MODELO_PUNTOS = Path(__file__).resolve().parents[2] / "modelos" / "face_landmarker.task"
_landmarker = None


def _obtener_landmarker() -> FaceLandmarker:
    global _landmarker
    if _landmarker is None:
        if not MODELO_PUNTOS.exists():
            raise ErrorModelo(
                f"No se encontró el modelo de puntos faciales en {MODELO_PUNTOS}. "
                "Consulta el README.md para descargarlo."
            )
        try:
            opciones = FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(MODELO_PUNTOS)),
                running_mode=RunningMode.IMAGE,
                num_faces=1,
            )
            _landmarker = FaceLandmarker.create_from_options(opciones)
        except Exception as exc:
            raise ErrorModelo(
                f"No se pudo cargar el modelo de puntos faciales ({MODELO_PUNTOS}): {exc}"
            ) from exc
    return _landmarker


def detectar_puntos(
    imagen: Image.Image,
    caja: tuple[int, int, int, int],
) -> list[tuple[float, float]] | None:
    """Detecta puntos faciales sobre el recorte de `caja` en coordenadas del recorte."""
    x, y, ancho, alto = caja
    recorte = imagen.crop((x, y, x + ancho, y + alto)).convert("RGB")
    if recorte.width == 0 or recorte.height == 0:
        return None

    rgb = np.asarray(recorte)
    mp_image = MPImage(ImageFormat.SRGB, rgb)
    resultado = _obtener_landmarker().detect(mp_image)
    if not resultado.face_landmarks:
        return None

    landmarks = resultado.face_landmarks[0]
    return [(float(lm.x * ancho), float(lm.y * alto)) for lm in landmarks]


def dibujar_puntos(
    recorte: Image.Image,
    puntos: list[tuple[float, float]] | None,
) -> Image.Image:
    """Devuelve una copia de `recorte` con los puntos faciales dibujados."""
    copia = recorte.convert("RGB").copy()
    if not puntos:
        return copia

    draw = ImageDraw.Draw(copia)
    radio = max(1, min(copia.size) // 64)
    for px, py in puntos:
        draw.ellipse(
            (px - radio, py - radio, px + radio, py + radio),
            fill=(0, 255, 128),
        )
    return copia
