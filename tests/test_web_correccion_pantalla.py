from pathlib import Path
from web.rutas import crear_app


def test_correccion_responde_200():
    app = crear_app()
    cliente = app.test_client()
    resp = cliente.get("/correccion")
    assert resp.status_code == 200
    assert b"Mezclas" in resp.data
    assert b"Misma persona en dos carpetas" in resp.data
    assert cliente.get("/static/css/correccion.css").status_code == 200
    assert cliente.get("/static/js/correccion.js").status_code == 200


def test_final_tiene_boton_revisar():
    app = crear_app()
    cliente = app.test_client()
    html = cliente.get("/final").get_data(as_text=True)
    assert 'href="/correccion"' in html
    assert "Revisar" in html


def test_no_hay_porcentajes_de_parecido():
    js = Path("web/static/js/correccion.js").read_text(encoding="utf-8")
    assert "%" not in js
    assert "innerHTML" not in js
    assert ".json()" not in js
