from pathlib import Path

from organizador.almacen import crear_foto_id
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro
from web.rutas import crear_app


def test_servidor_escucha_solo_en_local():
    contenido = Path("run.py").read_text(encoding="utf-8")
    assert 'host="127.0.0.1"' in contenido or "host='127.0.0.1'" in contenido
    assert "0.0.0.0" not in contenido


def test_no_hay_debug():
    contenido = Path("run.py").read_text(encoding="utf-8")
    assert "debug=False" in contenido
    assert "debug=True" not in contenido


def test_no_se_sirven_archivos_fuera_de_la_instancia(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    secreto = tmp_path / "secreto.jpg"
    secreto.write_bytes(b"secreto")

    inst = Instancia.crear(orig, tmp_path / "inst")
    fid_malicioso = crear_foto_id("../secreto.jpg")
    inst.almacen.guardar_foto(
        FotoRegistro(fid_malicioso, "../secreto.jpg", "mapeada", None, [])
    )

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    assert cliente.get(f"/api/foto/{fid_malicioso}").status_code == 404
    assert cliente.get("/api/foto/../../secreto.jpg").status_code == 404
    assert cliente.get("/api/miniatura/../../secreto/0").status_code == 404


def test_js_no_usa_innerHTML_con_datos():
    js_files = list(Path("web/static/js").glob("*.js"))
    assert len(js_files) > 0
    for js in js_files:
        contenido = js.read_text(encoding="utf-8")
        assert "innerHTML" not in contenido, f"{js} usa innerHTML"
