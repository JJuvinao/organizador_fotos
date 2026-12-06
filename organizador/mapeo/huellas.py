"""Extracción de huellas faciales de 512 dimensiones usando FaceNet."""

import numpy as np
from PIL import Image as PILImage
import torch
from facenet_pytorch import InceptionResnetV1

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
_model = None


def get_model() -> InceptionResnetV1:
    """Carga y devuelve el modelo FaceNet una sola vez."""
    global _model
    if _model is None:
        _model = InceptionResnetV1(pretrained="vggface2").eval().to(DEVICE)
    return _model


def calcular_huella(recorte: np.ndarray) -> np.ndarray:
    """Calcula el vector de huella facial (512,) float32 a partir de un recorte RGB."""
    pil_img = PILImage.fromarray(np.asarray(recorte, dtype=np.uint8)).convert("RGB")
    pil_img = pil_img.resize((160, 160), PILImage.LANCZOS)

    tensor = torch.tensor(np.asarray(pil_img), dtype=torch.float32)
    tensor = tensor.permute(2, 0, 1).unsqueeze(0)
    tensor = (tensor - 127.5) / 128.0
    tensor = tensor.to(DEVICE)

    modelo = get_model()
    with torch.no_grad():
        huella = modelo(tensor)

    return huella.squeeze(0).cpu().numpy().astype(np.float32)
