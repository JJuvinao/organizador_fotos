import numpy as np

from organizador.comparacion.individuales import (
    agrupar_individuales,
    separar_individuales_y_grupos,
)
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _vec(val: float) -> np.ndarray:
    v = np.zeros((512,), dtype=np.float32)
    v[0] = val
    return v


def test_fusion_en_cadena_queda_en_una_persona():
    huellas = {
        ("f1", 0): _vec(0.0),
        ("f2", 0): _vec(0.5),
        ("f3", 0): _vec(1.0),
    }
    personas = agrupar_individuales(huellas, umbral=0.8)
    assert len(personas) == 1
    assert set(personas[0].fotos) == {"f1", "f2", "f3"}


def test_rostros_lejanos_son_personas_distintas():
    huellas = {
        ("f1", 0): _vec(0.0),
        ("f2", 0): _vec(0.1),
        ("f3", 0): _vec(3.0),
    }
    personas = agrupar_individuales(huellas, umbral=0.8)
    assert len(personas) == 2
    assert personas[0].id == 1
    assert len(personas[0].fotos) == 2
    assert len(personas[1].fotos) == 1


def test_separar_usa_rostros_detectados():
    ind_fallida = FotoRegistro(
        foto_id="f1",
        ruta_relativa="a.jpg",
        estado="con_fallos",
        motivo=None,
        rostros=[RostroRegistro(0, (0, 0, 40, 40), None, "fallido", "muy_pequeno")],
    )
    grupal = FotoRegistro(
        foto_id="f2",
        ruta_relativa="b.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
            RostroRegistro(1, (90, 0, 80, 80), [(2.0, 2.0)], "mapeado", None),
        ],
    )
    sin_rostro = FotoRegistro(
        foto_id="f3",
        ruta_relativa="c.jpg",
        estado="sin_rostro",
        motivo=None,
        rostros=[],
    )

    inds, grps = separar_individuales_y_grupos([ind_fallida, grupal, sin_rostro])
    assert [r.foto_id for r in inds] == ["f1"]
    assert [r.foto_id for r in grps] == ["f2"]


def test_sin_individuales_devuelve_lista_vacia():
    assert agrupar_individuales({}, umbral=0.8) == []
