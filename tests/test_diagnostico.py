import json
import numpy as np
from PIL import Image

from herramientas.diagnostico import (
    barrido_con_y_sin_regla,
    calcular_distribuciones_y_auc,
    generar_plantilla,
)
from organizador.almacen import crear_foto_id
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _vec(val: float) -> np.ndarray:
    v = np.zeros((512,), dtype=np.float32)
    v[0] = val
    return v


def test_distancias_mismo_vs_distinto():
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(0.2),
        ("b1", 0): _vec(5.0),
        ("b2", 0): _vec(5.3),
    }
    etiquetas = {
        ("a1", 0): "Ana",
        ("a2", 0): "Ana",
        ("b1", 0): "Luis",
        ("b2", 0): "Luis",
    }
    res = calcular_distribuciones_y_auc(huellas, etiquetas)
    assert res["mismo"]["max"] < res["distinto"]["min"]
    assert res["auc"] == 1.0


def test_barrido_cuenta_repartidas_y_mezcladas():
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(0.9),
        ("b1", 0): _vec(3.0),
    }
    etiquetas = {
        ("a1", 0): "Ana",
        ("a2", 0): "Ana",
        ("b1", 0): "Luis",
    }
    filas = barrido_con_y_sin_regla(huellas, etiquetas, umbrales=[0.8, 1.0, 3.0])
    por_u = {round(f["umbral"], 2): f for f in filas}

    assert por_u[0.8]["con_regla"]["repartidas"] == 1
    assert por_u[0.8]["con_regla"]["mezcladas"] == 0
    assert por_u[1.0]["con_regla"]["repartidas"] == 0
    assert por_u[1.0]["con_regla"]["mezcladas"] == 0
    assert por_u[3.0]["con_regla"]["repartidas"] == 0
    assert por_u[3.0]["con_regla"]["mezcladas"] == 1


def test_regla_misma_foto_reduce_mezcladas():
    # Dos personas distintas en la misma foto con huellas muy cercanas
    huellas = {
        ("g1", 0): _vec(0.0),
        ("g1", 1): _vec(0.3),
    }
    etiquetas = {
        ("g1", 0): "Ana",
        ("g1", 1): "Luis",
    }
    filas = barrido_con_y_sin_regla(huellas, etiquetas, umbrales=[1.05])
    fila = filas[0]
    assert fila["sin_regla"]["mezcladas"] == 1
    assert fila["con_regla"]["mezcladas"] == 0


def test_plantilla_incluye_todos_los_rostros(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")

    fid1 = crear_foto_id("a.jpg")
    inst.almacen.guardar_foto(
        FotoRegistro(
            fid1,
            "a.jpg",
            "mapeada",
            None,
            [RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None)],
        )
    )
    inst.almacen.guardar_huella((fid1, 0), _vec(0.0))
    inst.almacen.guardar_miniatura((fid1, 0), Image.new("RGB", (64, 64)))

    fid2 = crear_foto_id("g.jpg")
    inst.almacen.guardar_foto(
        FotoRegistro(
            fid2,
            "g.jpg",
            "mapeada",
            None,
            [
                RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
                RostroRegistro(1, (90, 0, 80, 80), [(2.0, 2.0)], "mapeado", None),
            ],
        )
    )
    inst.almacen.guardar_huella((fid2, 0), _vec(0.1))
    inst.almacen.guardar_huella((fid2, 1), _vec(5.0))
    inst.almacen.guardar_miniatura((fid2, 0), Image.new("RGB", (64, 64)))
    inst.almacen.guardar_miniatura((fid2, 1), Image.new("RGB", (64, 64)))

    salida = tmp_path / "diag"
    hoja, plantilla = generar_plantilla(inst, salida)
    assert hoja.exists()
    assert plantilla.exists()
    datos = json.loads(plantilla.read_text(encoding="utf-8"))
    assert set(datos.keys()) == {"a.jpg/0", "g.jpg/0", "g.jpg/1"}
    assert all(v is None for v in datos.values())


def test_hoja_escapa_nombres(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")

    nombre_xss = "<img src=x onerror=alert(1)>.jpg"
    fid = crear_foto_id(nombre_xss)
    inst.almacen.guardar_foto(
        FotoRegistro(
            fid,
            nombre_xss,
            "mapeada",
            None,
            [RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None)],
        )
    )
    inst.almacen.guardar_huella((fid, 0), _vec(0.0))
    inst.almacen.guardar_miniatura((fid, 0), Image.new("RGB", (64, 64)))

    hoja, _ = generar_plantilla(inst, tmp_path / "diag")
    html_text = hoja.read_text(encoding="utf-8")
    assert "<img src=x onerror=alert(1)>" not in html_text
    assert "&lt;img src=x onerror=alert(1)&gt;" in html_text
