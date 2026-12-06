import numpy as np
from PIL import Image, ImageFilter

from organizador.mapeo.calidad import evaluar_calidad
from organizador.mapeo.huellas import calcular_huella
from organizador.mapeo.puntos import dibujar_puntos


def test_recorte_negro_es_fallido():
    negro = np.zeros((64, 64, 3), dtype=np.uint8)
    assert evaluar_calidad(negro) == "oscuro"


def test_recorte_sobreexpuesto_es_fallido():
    blanco = np.full((64, 64, 3), 250, dtype=np.uint8)
    assert evaluar_calidad(blanco) == "sobreexpuesto"


def test_recorte_borroso():
    # Imagen gris uniforme / muy desenfocada tiene varianza del Laplaciano ~ 0
    base = Image.new("RGB", (96, 96), color=(120, 120, 120))
    borrosa = base.filter(ImageFilter.GaussianBlur(radius=4))
    assert evaluar_calidad(np.asarray(borrosa)) == "borroso"


def test_recorte_pequeno():
    rng = np.random.default_rng(1)
    pequeno = rng.integers(80, 180, size=(50, 50, 3), dtype=np.uint8)
    assert evaluar_calidad(pequeno) == "muy_pequeno"


def test_recorte_bueno_devuelve_none():
    rng = np.random.default_rng(2)
    bueno = rng.integers(80, 180, size=(96, 96, 3), dtype=np.uint8)
    assert evaluar_calidad(bueno) is None


def test_calcular_huella_y_dibujar_puntos():
    rng = np.random.default_rng(3)
    recorte = rng.integers(60, 200, size=(96, 96, 3), dtype=np.uint8)
    huella = calcular_huella(recorte)
    assert huella.shape == (512,)
    assert huella.dtype == np.float32

    img_puntos = dibujar_puntos(Image.fromarray(recorte), [(20.0, 30.0), (50.0, 30.0)])
    assert img_puntos.size == (96, 96)
