import errno
import numpy as np
from PIL import Image
import pytest

from organizador.instancia import Instancia
from organizador.mapeo import mapeador


def _crear_foto(ruta, tamano=(200, 200)):
    rng = np.random.default_rng(10)
    arr = rng.integers(60, 200, size=(tamano[1], tamano[0], 3), dtype=np.uint8)
    Image.fromarray(arr).save(ruta)


def test_foto_con_tres_rostros_tres_huellas(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "grupo.jpg", tamano=(400, 300))
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(
        mapeador,
        "detectar_rostros",
        lambda img: [(10, 10, 80, 80), (120, 10, 80, 80), (240, 10, 80, 80)],
    )
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda img, caja: [(10.0, 10.0)])

    contador = {"n": 0}

    def fake_huella(rec):
        contador["n"] += 1
        return np.full((512,), float(contador["n"]), dtype=np.float32)

    monkeypatch.setattr(mapeador, "calcular_huella", fake_huella)

    registros = mapeador.mapear_instancia(inst)
    assert len(registros) == 1
    reg = registros[0]
    assert reg.estado == "mapeada"
    assert len(reg.rostros) == 3

    h0 = inst.almacen.cargar_huella((reg.foto_id, 0))
    h1 = inst.almacen.cargar_huella((reg.foto_id, 1))
    h2 = inst.almacen.cargar_huella((reg.foto_id, 2))
    assert not np.allclose(h0, h1)
    assert not np.allclose(h1, h2)
    assert inst.estado() == "mapeada"


def test_foto_danada_queda_en_error_y_continua(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "danada.jpg").write_bytes(b"esto no es una imagen")
    _crear_foto(orig / "buena.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [])

    registros = mapeador.mapear_instancia(inst)
    assert len(registros) == 2
    por_ruta = {r.ruta_relativa: r for r in registros}
    assert por_ruta["danada.jpg"].estado == "error"
    assert por_ruta["danada.jpg"].motivo is not None
    assert por_ruta["buena.jpg"].estado == "sin_rostro"


def test_foto_sin_rostro(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "paisaje.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [])

    registros = mapeador.mapear_instancia(inst)
    assert len(registros) == 1
    assert registros[0].estado == "sin_rostro"
    assert registros[0].rostros == []


def test_reanuda_sin_repetir(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg")
    _crear_foto(orig / "b.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")

    llamadas = []

    def fake_detectar(img):
        llamadas.append(1)
        return []

    monkeypatch.setattr(mapeador, "detectar_rostros", fake_detectar)
    mapeador.mapear_foto(orig / "a.jpg", "a.jpg", inst.almacen)
    assert len(llamadas) == 1

    llamadas.clear()
    reabierta = Instancia.abrir(tmp_path / "inst")
    registros = mapeador.mapear_instancia(reabierta)
    assert len(registros) == 2
    assert len(llamadas) == 1  # solo b.jpg


def test_disco_lleno_avisa(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [])

    def fail_guardar(reg):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(inst.almacen, "guardar_foto", fail_guardar)

    with pytest.raises(OSError, match="No space left on device"):
        mapeador.mapear_instancia(inst)

    assert inst.estado() == "creada"


def test_error_del_detector_en_una_foto_no_aborta(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg")
    _crear_foto(orig / "b.jpg")
    _crear_foto(orig / "c.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")

    llamadas = {"n": 0}

    def fake_detectar(img):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise RuntimeError("Fallo interno en detector")
        return []

    monkeypatch.setattr(mapeador, "precargar_modelos", lambda: None)
    monkeypatch.setattr(mapeador, "detectar_rostros", fake_detectar)

    registros = mapeador.mapear_instancia(inst)
    assert len(registros) == 3
    por_ruta = {r.ruta_relativa: r for r in registros}
    assert por_ruta["a.jpg"].estado == "sin_rostro"
    assert por_ruta["b.jpg"].estado == "error"
    assert por_ruta["b.jpg"].motivo == "RuntimeError: Fallo interno en detector"
    assert por_ruta["c.jpg"].estado == "sin_rostro"


def test_modelo_faltante_detiene_con_mensaje(tmp_path, monkeypatch):
    from organizador.mapeo.modelos import ErrorModelo

    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg")
    _crear_foto(orig / "b.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")

    def fail_precargar():
        raise ErrorModelo("Falta modelos/face_landmarker.task")

    monkeypatch.setattr(mapeador, "precargar_modelos", fail_precargar)

    with pytest.raises(ErrorModelo, match="face_landmarker.task"):
        mapeador.mapear_instancia(inst)

    assert inst.almacen.listar_fotos() == []
    assert inst.estado() == "creada"


def test_disco_lleno_sigue_propagando(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "precargar_modelos", lambda: None)
    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [])

    def fail_guardar(reg):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(inst.almacen, "guardar_foto", fail_guardar)
    with pytest.raises(OSError, match="No space left on device"):
        mapeador.mapear_instancia(inst)


def test_miniatura_usa_caja_ampliada(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg", tamano=(400, 400))
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "precargar_modelos", lambda: None)
    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [(100, 100, 80, 80)])
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda img, caja: [(10.0, 10.0)])
    monkeypatch.setattr(
        mapeador, "calcular_huella", lambda rec: np.zeros((512,), dtype=np.float32)
    )

    reg = mapeador.mapear_foto(orig / "a.jpg", "a.jpg", inst.almacen)
    min_path = inst.almacen.ruta_miniatura((reg.foto_id, 0))
    with Image.open(min_path) as min_img:
        assert min_img.size == (120, 120)


def test_registro_guarda_caja_original(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg", tamano=(400, 400))
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "precargar_modelos", lambda: None)
    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [(100, 100, 80, 80)])
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda img, caja: [(10.0, 10.0)])
    monkeypatch.setattr(
        mapeador, "calcular_huella", lambda rec: np.zeros((512,), dtype=np.float32)
    )

    reg = mapeador.mapear_foto(orig / "a.jpg", "a.jpg", inst.almacen)
    assert reg.rostros[0].caja == (100, 100, 80, 80)


def test_rostro_sin_puntos_se_mapea_con_huella(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg", tamano=(200, 200))
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [(10, 10, 80, 80)])
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda img, caja: None)
    monkeypatch.setattr(
        mapeador, "calcular_huella", lambda rec: np.ones((512,), dtype=np.float32)
    )

    reg = mapeador.mapear_foto(orig / "a.jpg", "a.jpg", inst.almacen)
    rostro = reg.rostros[0]
    assert rostro.estado == "mapeado"
    assert rostro.motivo is None
    assert rostro.puntos is None
    assert rostro.aviso == "sin_puntos"
    assert np.allclose(inst.almacen.cargar_huella((reg.foto_id, 0)), 1.0)


def test_foto_con_rostro_sin_puntos_es_mapeada(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg", tamano=(200, 200))
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [(10, 10, 80, 80)])
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda img, caja: None)
    monkeypatch.setattr(
        mapeador, "calcular_huella", lambda rec: np.ones((512,), dtype=np.float32)
    )

    reg = mapeador.mapear_foto(orig / "a.jpg", "a.jpg", inst.almacen)
    assert reg.estado == "mapeada"


def test_calidad_sigue_bloqueando(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg", tamano=(200, 200))
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [(10, 10, 80, 80)])
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: "borroso")

    reg = mapeador.mapear_foto(orig / "a.jpg", "a.jpg", inst.almacen)
    assert reg.estado == "con_fallos"
    assert reg.rostros[0].estado == "fallido"
    assert reg.rostros[0].motivo == "borroso"


def test_huella_usa_margen_huella_separado_de_miniatura(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "a.jpg", tamano=(400, 400))
    inst = Instancia.crear(orig, tmp_path / "inst")

    tamanos_huella = []
    monkeypatch.setattr(mapeador, "detectar_rostros", lambda img: [(100, 100, 80, 80)])
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda img, caja: [(10.0, 10.0)])

    def fake_huella(rec):
        tamanos_huella.append(rec.shape[:2])
        return np.zeros((512,), dtype=np.float32)

    monkeypatch.setattr(mapeador, "calcular_huella", fake_huella)

    reg = mapeador.mapear_foto(orig / "a.jpg", "a.jpg", inst.almacen)
    assert tamanos_huella == [(80, 80)]
    with Image.open(inst.almacen.ruta_miniatura((reg.foto_id, 0))) as min_img:
        assert min_img.size == (120, 120)


def test_mapear_foto_marca_duplicado_menor(tmp_path, monkeypatch):
    orig = tmp_path / "orig"
    orig.mkdir()
    _crear_foto(orig / "dup.jpg", tamano=(400, 400))
    inst = Instancia.crear(orig, tmp_path / "inst")

    monkeypatch.setattr(
        mapeador,
        "detectar_rostros",
        lambda img: [(100, 100, 100, 100), (110, 110, 50, 50)],
    )
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda img, caja: [(10.0, 10.0)])
    monkeypatch.setattr(
        mapeador, "calcular_huella", lambda rec: np.ones((512,), dtype=np.float32)
    )

    reg = mapeador.mapear_foto(orig / "dup.jpg", "dup.jpg", inst.almacen)
    assert reg.estado == "mapeada"
    assert reg.rostros[0].aviso is None
    assert reg.rostros[1].estado == "mapeado"
    assert reg.rostros[1].aviso == "duplicado"
