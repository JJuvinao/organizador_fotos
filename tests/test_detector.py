from types import SimpleNamespace
import numpy as np
from PIL import Image

from organizador.mapeo import detector, imagen


def test_caja_no_se_multiplica_dos_veces(monkeypatch):
    img = Image.new("RGB", (400, 300), color=(128, 128, 128))
    det = SimpleNamespace(
        bounding_box=SimpleNamespace(origin_x=100, origin_y=50, width=80, height=90),
        categories=[SimpleNamespace(score=0.95)],
    )
    fake_result = SimpleNamespace(detections=[det])

    class FakeDetector:
        def detect(self, mp_image):
            return fake_result

    monkeypatch.setattr(detector, "_detector", FakeDetector())
    cajas = detector.detectar_rostros(img)
    assert cajas == [(100, 50, 80, 90)]


def test_listar_incluye_mayusculas(tmp_path):
    (tmp_path / "a.Jpg").write_bytes(b"fake")
    (tmp_path / "b.PNG").write_bytes(b"fake")
    (tmp_path / "c.txt").write_text("no")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "d.HeIc").write_bytes(b"fake")

    encontradas = imagen.listar_fotos(tmp_path)
    nombres = [p.name for p in encontradas]
    assert "a.Jpg" in nombres
    assert "b.PNG" in nombres
    assert "d.HeIc" in nombres
    assert "c.txt" not in nombres


def test_exif_gira_la_imagen(tmp_path):
    img = Image.new("RGB", (200, 100), color=(10, 20, 30))
    exif = img.getexif()
    exif[274] = 6  # Orientation: Rotate 90 CW (intercambia ancho y alto)
    ruta = tmp_path / "rotada.jpg"
    img.save(ruta, exif=exif)

    abierta = imagen.abrir_imagen(ruta)
    assert abierta.size == (100, 200)
    assert abierta.mode == "RGB"


def test_recorte_es_copia():
    img = Image.new("RGB", (100, 100), color=(50, 100, 150))
    arr_orig = np.array(img)
    recorte = imagen.recortar_rostro(img, (10, 10, 40, 40))
    arr_rec = np.array(recorte)
    arr_rec[:] = 0

    assert np.array_equal(np.array(img), arr_orig)
    assert recorte.size == (40, 40)


def test_detector_sin_codigo_heredado():
    heredados = (
        "IMAGE_EXTENSIONS",
        "is_image_file",
        "scan_images",
        "_load_image_rgb",
        "detect_faces_in_image",
        "process_folder",
        "_mediapipe_image_from_array",
        "logging",
    )
    for nombre in heredados:
        assert not hasattr(detector, nombre), f"detector aún contiene {nombre}"
