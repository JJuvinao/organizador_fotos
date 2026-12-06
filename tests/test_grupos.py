import numpy as np

from organizador.comparacion.grupos import comparar
from organizador.comparacion.individuales import Persona
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _vec(val: float) -> np.ndarray:
    v = np.zeros((512,), dtype=np.float32)
    v[0] = val
    return v


def test_foto_sale_de_la_lista_al_coincidir():
    ana = Persona(id=1, rostros=[("a1", 0), ("a2", 0)], fotos=["a1", "a2"])
    luis = Persona(id=2, rostros=[("l1", 0)], fotos=["l1"])
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(0.0),
        ("l1", 0): _vec(5.0),
        ("g1", 0): _vec(0.1),  # Ana
        ("g1", 1): _vec(5.1),  # Luis
    }
    grupal = FotoRegistro(
        foto_id="g1",
        ruta_relativa="grupo.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
            RostroRegistro(1, (90, 0, 80, 80), [(2.0, 2.0)], "mapeado", None),
        ],
    )

    res = comparar([ana, luis], [grupal], huellas, umbral=0.8)
    assert "g1" in res.por_persona[1]
    assert "g1" not in res.por_persona[2]


def test_orden_por_cantidad_de_fotos():
    p_chica = Persona(id=2, rostros=[("c1", 0)], fotos=["c1"])
    p_grande = Persona(id=1, rostros=[("g_a", 0), ("g_b", 0)], fotos=["g_a", "g_b"])
    huellas = {
        ("c1", 0): _vec(0.0),
        ("g_a", 0): _vec(5.0),
        ("g_b", 0): _vec(5.0),
        ("grp", 0): _vec(0.1),
        ("grp", 1): _vec(5.1),
    }
    grupal = FotoRegistro(
        foto_id="grp",
        ruta_relativa="grp.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
            RostroRegistro(1, (90, 0, 80, 80), [(2.0, 2.0)], "mapeado", None),
        ],
    )

    res = comparar([p_chica, p_grande], [grupal], huellas, umbral=0.8)
    assert "grp" in res.por_persona[1]
    assert "grp" not in res.por_persona[2]


def test_gana_el_rostro_mas_parecido():
    p1 = Persona(id=1, rostros=[("p1", 0)], fotos=["p1"])
    huellas = {
        ("p1", 0): _vec(0.0),
        ("grp", 0): _vec(3.0),
        ("grp", 1): _vec(0.2),
    }
    grupal = FotoRegistro(
        foto_id="grp",
        ruta_relativa="grp.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
            RostroRegistro(1, (90, 0, 80, 80), [(2.0, 2.0)], "mapeado", None),
        ],
    )

    res = comparar([p1], [grupal], huellas, umbral=0.8)
    assert "grp" in res.por_persona[1]


def test_grupos_sin_individuales_se_comparan_entre_si():
    huellas = {
        ("g1", 0): _vec(0.0),
        ("g1", 1): _vec(4.0),
        ("g2", 0): _vec(0.1),
        ("g2", 1): _vec(8.0),
        ("g3", 0): _vec(12.0),
        ("g3", 1): _vec(16.0),
    }
    grupos = [
        FotoRegistro(
            foto_id=fid,
            ruta_relativa=f"{fid}.jpg",
            estado="mapeada",
            motivo=None,
            rostros=[
                RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
                RostroRegistro(1, (90, 0, 80, 80), [(2.0, 2.0)], "mapeado", None),
            ],
        )
        for fid in ("g1", "g2", "g3")
    ]

    res = comparar([], grupos, huellas, umbral=0.8)
    assert len(res.por_persona) == 1
    nueva_persona = next(iter(res.por_persona.values()))
    assert set(nueva_persona) == {"g1", "g2"}
    assert res.grupos_sin_coincidencia == ["g3"]


def test_foto_en_una_sola_carpeta():
    p1 = Persona(id=1, rostros=[("a1", 0)], fotos=["a1"])
    p2 = Persona(id=2, rostros=[("b1", 0)], fotos=["b1"])
    huellas = {
        ("a1", 0): _vec(0.0),
        ("b1", 0): _vec(5.0),
        ("g1", 0): _vec(0.1),
        ("g1", 1): _vec(5.1),
        ("g2", 0): _vec(20.0),
        ("g2", 1): _vec(25.0),
    }
    grupos = [
        FotoRegistro(
            foto_id=fid,
            ruta_relativa=f"{fid}.jpg",
            estado="mapeada",
            motivo=None,
            rostros=[
                RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
                RostroRegistro(1, (90, 0, 80, 80), [(2.0, 2.0)], "mapeado", None),
            ],
        )
        for fid in ("g1", "g2")
    ]

    res = comparar([p1, p2], grupos, huellas, umbral=0.8)
    todas = (
        [f for lista in res.por_persona.values() for f in lista]
        + res.grupos_sin_coincidencia
        + res.revisar
    )
    assert len(todas) == len(set(todas)) == 4


def test_grupal_con_fallo_y_coincidencia_va_a_persona():
    p1 = Persona(id=1, rostros=[("a1", 0)], fotos=["a1"])
    huellas = {
        ("a1", 0): _vec(0.0),
        ("g_ok", 0): _vec(0.1),
        ("g_rev", 0): _vec(9.0),
    }
    g_ok = FotoRegistro(
        foto_id="g_ok",
        ruta_relativa="g_ok.jpg",
        estado="con_fallos",
        motivo=None,
        rostros=[
            RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
            RostroRegistro(1, (90, 0, 40, 40), None, "fallido", "muy_pequeno"),
        ],
    )
    g_rev = FotoRegistro(
        foto_id="g_rev",
        ruta_relativa="g_rev.jpg",
        estado="con_fallos",
        motivo=None,
        rostros=[
            RostroRegistro(0, (0, 0, 80, 80), [(1.0, 1.0)], "mapeado", None),
            RostroRegistro(1, (90, 0, 40, 40), None, "fallido", "borroso"),
        ],
    )

    res = comparar([p1], [g_ok, g_rev], huellas, umbral=0.8)
    assert "g_ok" in res.por_persona[1]
    assert res.revisar == ["g_rev"]
