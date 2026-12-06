"""Detección de cajas de rostros con MediaPipe Tasks."""

from pathlib import Path
import numpy as np
from PIL import Image as PILImage
from mediapipe import Image as MPImage, ImageFormat
from mediapipe.tasks.python.core.base_options import BaseOptions
from mediapipe.tasks.python.vision import (
    FaceDetector as MPFaceDetector,
    FaceDetectorOptions,
    RunningMode,
)

import config

MODEL_PATH = Path(__file__).resolve().parents[2] / "modelos" / "face_detection.tflite"

_options = FaceDetectorOptions(
    base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
    running_mode=RunningMode.IMAGE,
    min_detection_confidence=config.DETECCION_CONFIANZA,
)
_detector = MPFaceDetector.create_from_options(_options)


def _calcular_iou(
    caja_a: tuple[int, int, int, int],
    caja_b: tuple[int, int, int, int],
) -> float:
    x1, y1, w1, h1 = caja_a
    x2, y2, w2, h2 = caja_b
    xi = max(x1, x2)
    yi = max(y1, y2)
    wi = min(x1 + w1, x2 + w2) - xi
    hi = min(y1 + h1, y2 + h2) - yi
    if wi <= 0 or hi <= 0:
        return 0.0
    inter = wi * hi
    union = w1 * h1 + w2 * h2 - inter
    return inter / union if union > 0 else 0.0


def detectar_rostros(imagen: PILImage.Image) -> list[tuple[int, int, int, int]]:
    """Detecta rostros y devuelve cajas (x, y, ancho, alto) en píxeles."""
    rgb = np.asarray(imagen.convert("RGB"))
    h, w, _ = rgb.shape
    mp_image = MPImage(ImageFormat.SRGB, rgb)
    detecciones = _detector.detect(mp_image)
    if not detecciones.detections:
        return []

    candidatos: list[tuple[int, int, int, int]] = []
    for det in detecciones.detections:
        bbox = det.bounding_box
        x = max(0, int(bbox.origin_x))
        y = max(0, int(bbox.origin_y))
        bw = min(w - x, int(bbox.width))
        bh = min(h - y, int(bbox.height))
        if bw < 10 or bh < 10:
            continue
        candidatos.append((x, y, bw, bh))

    cajas: list[tuple[int, int, int, int]] = []
    for caja in candidatos:
        if not any(_calcular_iou(caja, previa) > config.DETECCION_IOU_DUPLICADOS for previa in cajas):
            cajas.append(caja)
    return cajas
