import time
import numpy as np
import pytest

import config
from organizador.comparacion.personas import (
    agrupar_rostros,
    asignar_fotos,
    comparar_instancia,
)
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _vec_orto(eje: int, ruido: float = 0.0) -> np.ndarray:
    v = np.zeros((512,), dtype=np.float32)
    v[eje % 512] = 1.0
    v[(eje + 1) % 512] = ruido
    return v


def _reg_mapeada(fid: str, n_rostros: int) -> FotoRegistro:
    return FotoRegistro(
        foto_id=fid,
        ruta_relativa=f"{fid}.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(i, (i * 90, 0, 80, 80), None, "mapeado", None)
            for i in range(n_rostros)
        ],
    )


def test_misma_foto_nunca_misma_persona():
    huellas = {
        ("f1", 0): _vec_orto(0, 0.0),
        ("f1", 1): _vec_orto(0, 0.01),
    }
    personas = agrupar_rostros(huellas, umbral=1.05)
    assert len(personas) == 2
    assert personas[0].fotos != personas[1].fotos or len(personas[0].rostros) == 1


@pytest.mark.parametrize("modo", ["2_solas_8_grupales", "sin_solas_primero", "sin_solas_segundo"])
def test_persona_en_todas_las_fotos_una_sola_carpeta(modo):
    huellas = {}
    registros = []
    for idx in range(10):
        fid = f"f{idx:02d}"
        if modo == "2_solas_8_grupales" and idx < 2:
            huellas[(fid, 0)] = _vec_orto(0, 0.01 * idx)
            registros.append(_reg_mapeada(fid, 1))
        elif modo == "sin_solas_segundo":
            huellas[(fid, 0)] = _vec_orto(10 + idx)  # acompañante distinto en cada foto
            huellas[(fid, 1)] = _vec_orto(0, 0.01 * idx)  # T en segunda posición
            registros.append(_reg_mapeada(fid, 2))
        else:
            huellas[(fid, 0)] = _vec_orto(0, 0.01 * idx)  # T primero
            huellas[(fid, 1)] = _vec_orto(10 + idx)
            registros.append(_reg_mapeada(fid, 2))

    personas = agrupar_rostros(huellas, umbral=1.05)
    res = asignar_fotos(personas, registros)
    assert len(res.por_persona[1]) == 10
    assert res.grupos_sin_coincidencia == []


def test_resultado_no_depende_del_orden_de_los_rostros():
    h1 = {
        ("f1", 0): _vec_orto(0),
        ("f1", 1): _vec_orto(10),
        ("f2", 0): _vec_orto(0, 0.05),
        ("f2", 1): _vec_orto(20),
    }
    h2 = {
        ("f1", 1): _vec_orto(0),
        ("f1", 0): _vec_orto(10),
        ("f2", 1): _vec_orto(0, 0.05),
        ("f2", 0): _vec_orto(20),
    }
    regs = [_reg_mapeada("f1", 2), _reg_mapeada("f2", 2)]
    res1 = asignar_fotos(agrupar_rostros(h1, umbral=1.05), regs)
    res2 = asignar_fotos(agrupar_rostros(h2, umbral=1.05), regs)
    assert res1.por_persona == res2.por_persona


def test_foto_va_a_la_persona_mas_frecuente():
    huellas = {}
    registros = []
    # Persona A en 5 fotos, Persona B en 2 fotos, 1 foto con ambas (total 6 de A o 5+1)
    for i in range(5):
        fid = f"a{i}"
        huellas[(fid, 0)] = _vec_orto(0, 0.01 * i)
        registros.append(_reg_mapeada(fid, 1))
    for i in range(2):
        fid = f"b{i}"
        huellas[(fid, 0)] = _vec_orto(50, 0.01 * i)
        registros.append(_reg_mapeada(fid, 1))

    huellas[("ab", 0)] = _vec_orto(50, 0.05)  # B primero
    huellas[("ab", 1)] = _vec_orto(0, 0.05)   # A segundo
    registros.append(_reg_mapeada("ab", 2))

    personas = agrupar_rostros(huellas, umbral=1.05)
    res = asignar_fotos(personas, registros)
    assert "ab" in res.por_persona[1]
    assert "ab" not in res.por_persona[2]


def test_individual_sin_coincidencia_tiene_su_carpeta():
    huellas = {("s1", 0): _vec_orto(1)}
    regs = [_reg_mapeada("s1", 1)]
    res = asignar_fotos(agrupar_rostros(huellas, umbral=1.05), regs)
    assert res.por_persona == {1: ["s1"]}
    assert res.grupos_sin_coincidencia == []


def test_grupal_sin_coincidencia_va_a_grupos_sin_coincidencia():
    huellas = {("g1", 0): _vec_orto(1), ("g1", 1): _vec_orto(2)}
    regs = [_reg_mapeada("g1", 2)]
    res = asignar_fotos(agrupar_rostros(huellas, umbral=1.05), regs)
    assert res.por_persona == {}
    assert res.grupos_sin_coincidencia == ["g1"]


def test_foto_sin_huellas_va_a_revisar():
    reg = FotoRegistro(
        foto_id="r1",
        ruta_relativa="r1.jpg",
        estado="con_fallos",
        motivo=None,
        rostros=[RostroRegistro(0, (0, 0, 40, 40), None, "fallido", "muy_pequeno")],
    )
    res = asignar_fotos([], [reg])
    assert res.revisar == ["r1"]


def test_sin_rostro_y_errores():
    sr = FotoRegistro("sr", "sr.jpg", "sin_rostro", None, [])
    err = FotoRegistro("err", "err.jpg", "error", "corrupta", [])
    res = asignar_fotos([], [sr, err])
    assert res.sin_rostro == ["sr"]
    assert res.errores == ["err"]


def test_cada_foto_en_una_sola_carpeta():
    huellas = {
        ("a1", 0): _vec_orto(0),
        ("a2", 0): _vec_orto(0, 0.02),
        ("g1", 0): _vec_orto(0, 0.03),
        ("g1", 1): _vec_orto(30),
        ("g2", 0): _vec_orto(40),
        ("g2", 1): _vec_orto(50),
    }
    regs = [
        _reg_mapeada("a1", 1),
        _reg_mapeada("a2", 1),
        _reg_mapeada("g1", 2),
        _reg_mapeada("g2", 2),
        FotoRegistro("sr", "sr.jpg", "sin_rostro", None, []),
        FotoRegistro("rev", "rev.jpg", "con_fallos", None, [RostroRegistro(0, (0, 0, 30, 30), None, "fallido", "muy_pequeno")]),
        FotoRegistro("err", "err.jpg", "error", "mal", []),
    ]
    res = asignar_fotos(agrupar_rostros(huellas, umbral=1.05), regs)
    todas = (
        [f for lista in res.por_persona.values() for f in lista]
        + res.grupos_sin_coincidencia
        + res.sin_rostro
        + res.revisar
        + res.errores
    )
    assert len(todas) == len(set(todas)) == len(regs)


def test_umbral_viene_de_config(monkeypatch):
    huellas = {
        ("f1", 0): np.zeros((512,), dtype=np.float32),
        ("f2", 0): np.concatenate([np.array([0.9], dtype=np.float32), np.zeros((511,), dtype=np.float32)]),
    }
    monkeypatch.setattr(config, "UMBRAL_PERSONA", 0.5)
    assert len(agrupar_rostros(huellas)) == 2
    monkeypatch.setattr(config, "UMBRAL_PERSONA", 1.05)
    assert len(agrupar_rostros(huellas)) == 1


@pytest.mark.slow
def test_rendimiento_2000_rostros():
    rng = np.random.default_rng(42)
    huellas = {
        (f"f{i // 2}", i % 2): rng.normal(size=(512,)).astype(np.float32)
        for i in range(2000)
    }
    t0 = time.perf_counter()
    personas = agrupar_rostros(huellas, umbral=1.05)
    duracion = time.perf_counter() - t0
    assert len(personas) > 0
    assert duracion < 60.0


def test_duplicado_en_misma_foto_no_bloquea_fusion(tmp_path):
    from organizador.instancia import Instancia

    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")

    # Simula IMG-20241016-WA0025: dos cajas solapadas de la misma cara (persona A) + otra foto de A
    reg_grp = FotoRegistro(
        foto_id="wa0025",
        ruta_relativa="IMG-20241016-WA0025.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(0, (100, 100, 100, 100), None, "mapeado", None, aviso=None),
            RostroRegistro(1, (110, 110, 55, 55), None, "mapeado", None, aviso="duplicado"),
        ],
    )
    reg_otra = _reg_mapeada("otra_a", 1)
    inst.almacen.guardar_foto(reg_grp)
    inst.almacen.guardar_foto(reg_otra)
    inst.almacen.guardar_huella(("wa0025", 0), _vec_orto(0, 0.0))
    inst.almacen.guardar_huella(("wa0025", 1), _vec_orto(0, 0.2))
    inst.almacen.guardar_huella(("otra_a", 0), _vec_orto(0, 0.05))

    res = comparar_instancia(inst)
    assert len(res.por_persona) == 1
    assert sorted(res.por_persona[1]) == ["otra_a", "wa0025"]
