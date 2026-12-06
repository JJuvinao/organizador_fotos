from organizador.almacen import crear_foto_id
from organizador.comparacion.grupos import ResultadoComparacion
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro
from web.rutas import crear_app


def test_terminar_sin_confirmar_devuelve_400(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": False})
    assert resp.status_code == 400
    assert inst.datos_dir.exists()


def test_terminar_borra_solo_datos(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "a.jpg").write_bytes(b"orig")
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": True})
    assert resp.status_code == 200
    assert not inst.datos_dir.exists()
    assert (orig / "a.jpg").exists()


def test_terminar_conserva_fotos_organizadas(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    (inst.fotos_dir / "persona_1").mkdir(parents=True)
    foto_out = inst.fotos_dir / "persona_1" / "foto.jpg"
    foto_out.write_bytes(b"copia")
    inst.establecer_estado("organizada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": True})
    assert resp.status_code == 200
    assert foto_out.exists()
    assert foto_out.read_bytes() == b"copia"


def test_terminar_antes_de_organizar_devuelve_409(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("comparada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": True})
    assert resp.status_code == 409
    assert inst.datos_dir.exists()


def test_api_salida_dos_veces_devuelve_409(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "a.jpg").write_bytes(b"img")
    inst = Instancia.crear(orig, tmp_path / "inst")
    fid = crear_foto_id("a.jpg")
    inst.almacen.guardar_foto(FotoRegistro(fid, "a.jpg", "sin_rostro", None, []))
    inst.establecer_estado("comparada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion(
        por_persona={},
        grupos_sin_coincidencia=[],
        sin_rostro=[fid],
        revisar=[],
        errores=[],
    )
    cliente = app.test_client()

    resp1 = cliente.post("/api/salida")
    assert resp1.status_code == 200

    resp2 = cliente.post("/api/salida")
    assert resp2.status_code == 409
