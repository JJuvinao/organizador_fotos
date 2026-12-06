import json
import numpy as np
from PIL import Image

from herramientas.diagnostico import (
    barrido_umbrales,
    calcular_distribuciones_y_auc,
    evaluar_criterio_grupos,
    generar_plantilla,
)
from organizador.almacen import crear_foto_id
from organizador.comparacion.individuales import Persona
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


def test_barrido_de_umbrales_cuenta_repartidas_y_mezcladas():
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(0.7),
        ("b1", 0): _vec(1.5),
    }
    etiquetas = {
        ("a1", 0): "Ana",
        ("a2", 0): "Ana",
        ("b1", 0): "Luis",
    }
    filas = barrido_umbrales(huellas, etiquetas, umbrales=[0.5, 0.8, 2.0], metodos=("average",))
    por_u = {round(f["umbral"], 2): f for f in filas}

    # A 0.5: Ana queda en 2 clusters (1 repartida), 0 mezcladas
    assert por_u[0.5]["repartidas"] == 1
    assert por_u[0.5]["mezcladas"] == 0
    # A 0.8: Ana en 1 cluster, Luis aparte -> 0 repartidas, 0 mezcladas
    assert por_u[0.8]["repartidas"] == 0
    assert por_u[0.8]["mezcladas"] == 0
    # A 2.0: todos juntos -> 0 repartidas, 1 mezclada
    assert por_u[2.0]["repartidas"] == 0
    assert por_u[2.0]["mezcladas"] == 1


def test_criterio_promedio_vs_mas_cercano():
    # Persona 1 (Ana) tiene dos fotos muy distintas (0.0 y 2.0); grupo tiene un rostro en 0.1
    # Promedio = (0.1 + 1.9)/2 = 1.0 (falla umbral 0.8); más cercano = 0.1 (acierta)
    ana = Persona(id=1, rostros=[("a1", 0), ("a2", 0)], fotos=["a1", "a2"])
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(2.0),
        ("g1", 0): _vec(0.1),
        ("g1", 1): _vec(9.0),
    }
    etiquetas = {
        ("a1", 0): "Ana",
        ("a2", 0): "Ana",
        ("g1", 0): "Ana",
        ("g1", 1): "Luis",
    }
    grupo = FotoRegistro(
        foto_id="g1",
        ruta_relativa="g1.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
            RostroRegistro(1, (90, 0, 80, 80), [(2.0, 2.0)], "mapeado", None),
        ],
    )
    res = evaluar_criterio_grupos([ana], [grupo], huellas, etiquetas, umbral=0.8)
    assert res["promedio"]["aciertos"] == 0
    assert res["mas_cercano"]["aciertos"] == 1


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
