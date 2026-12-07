import json
import numpy as np
from PIL import Image

from herramientas.diagnostico import (
    alinear_recorte_por_ojos,
    barrido_con_y_sin_regla,
    barrido_variante,
    calcular_distribuciones_y_auc,
    filtrar_duplicados_misma_foto,
    generar_plantilla,
    huella_con_volteo,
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


def test_auc_separa_personas():
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(0.1),
        ("b1", 0): _vec(3.0),
        ("b2", 0): _vec(3.1),
    }
    etiquetas = {("a1", 0): "Ana", ("a2", 0): "Ana", ("b1", 0): "Luis", ("b2", 0): "Luis"}
    assert calcular_distribuciones_y_auc(huellas, etiquetas)["auc"] == 1.0


def test_rostros_sin_etiqueta_se_ignoran():
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(0.1),
        ("b1", 0): _vec(3.0),
        ("x1", 0): _vec(0.05),  # sin etiqueta
    }
    etiquetas = {("a1", 0): "Ana", ("a2", 0): "Ana", ("b1", 0): "Luis"}
    res = calcular_distribuciones_y_auc(huellas, etiquetas)
    assert res["mismo"]["count"] == 1
    assert res["distinto"]["count"] == 2
    assert res["auc"] == 1.0


def test_regla_duplicados_quita_el_menor():
    reg = FotoRegistro(
        foto_id="f1",
        ruta_relativa="f1.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(0, (10, 10, 100, 100), None, "mapeado", None),  # área 10000
            RostroRegistro(1, (20, 20, 50, 50), None, "mapeado", None),    # área 2500, IoMin=1.0
            RostroRegistro(2, (300, 300, 80, 80), None, "mapeado", None),  # lejos
        ],
    )
    huellas = {
        ("f1", 0): _vec(0.0),
        ("f1", 1): _vec(0.2),   # dist 0.2 < 1.0
        ("f1", 2): _vec(5.0),
    }
    conservados = filtrar_duplicados_misma_foto([reg], huellas)
    assert ("f1", 0) in conservados
    assert ("f1", 1) not in conservados
    assert ("f1", 2) in conservados


def test_volteo_promedia_y_normaliza(monkeypatch):
    def fake_huella(rec):
        # Si el pixel [0,0,0] es 10 -> [3, 0, ...]; si es 20 (espejado) -> [0, 4, ...]
        v = np.zeros((512,), dtype=np.float32)
        if rec[0, 0, 0] == 10:
            v[0] = 3.0
        else:
            v[1] = 4.0
        return v

    img = np.zeros((16, 16, 3), dtype=np.uint8)
    img[:, 0, 0] = 10
    img[:, -1, 0] = 20

    res = huella_con_volteo(img, fn_huella=fake_huella)
    assert np.isclose(np.linalg.norm(res), 1.0)
    # Promedio de [3,0] y [0,4] es [1.5, 2.0], norma 2.5 -> [0.6, 0.8]
    assert np.isclose(res[0], 0.6)
    assert np.isclose(res[1], 0.8)


def test_alineacion_nivela_los_ojos():
    # Imagen con dos ojos inclinados: izquierdo en (40, 40), derecho en (120, 80) -> dy=40, dx=80
    img = Image.new("RGB", (200, 200), color=(0, 0, 0))
    # Dibujar una línea blanca conectando ambos ojos
    arr = np.zeros((200, 200, 3), dtype=np.uint8)
    for t in np.linspace(0, 1, 200):
        x = int(round(40 + t * 80))
        y = int(round(40 + t * 40))
        arr[y - 2 : y + 3, x - 2 : x + 3] = 255
    img = Image.fromarray(arr)

    puntos = [(0.0, 0.0)] * 264
    # En coordenadas de caja_ampliada = (0, 0, 200, 200)
    puntos[33] = (40.0, 40.0)
    puntos[263] = (120.0, 80.0)

    recorte = alinear_recorte_por_ojos(
        img,
        caja=(30, 10, 100, 100),
        caja_ampliada=(0, 0, 200, 200),
        puntos=puntos,
    )
    rec_arr = np.asarray(recorte)
    # Tras alinear, los píxeles blancos deben estar cerca del centro vertical (y ~ 50) con poca variación vertical
    ys, xs = np.where(rec_arr[:, :, 0] > 128)
    assert len(ys) > 10
    assert np.std(ys) < 3.0


def test_barrido_cuenta_recall_y_uniones_erroneas():
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(0.5),
        ("b1", 0): _vec(2.0),
        ("b2", 0): _vec(2.5),
    }
    etiquetas = {("a1", 0): "Ana", ("a2", 0): "Ana", ("b1", 0): "Luis", ("b2", 0): "Luis"}
    filas = barrido_variante(huellas, etiquetas, umbrales=[0.4, 1.0, 3.0], con_regla_misma_foto=True)
    por_u = {round(f["umbral"], 2): f for f in filas}

    assert por_u[0.4]["recall"] == 0.0
    assert por_u[0.4]["uniones_erroneas"] == 0
    assert por_u[1.0]["recall"] == 1.0
    assert por_u[1.0]["uniones_erroneas"] == 0
    assert por_u[3.0]["recall"] == 1.0
    assert por_u[3.0]["uniones_erroneas"] == 4
