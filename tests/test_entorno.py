import numpy as np
import torch
from facenet_pytorch import InceptionResnetV1


def test_facenet_devuelve_huella_de_512():
    modelo = InceptionResnetV1(pretrained="vggface2").eval()
    rng = np.random.default_rng(42)
    imagen = rng.uniform(-1.0, 1.0, size=(1, 3, 160, 160)).astype(np.float32)
    tensor = torch.from_numpy(imagen)

    with torch.no_grad():
        huella = modelo(tensor).squeeze(0).cpu().numpy().astype(np.float32)

    assert huella.shape == (512,)
    assert huella.dtype == np.float32
