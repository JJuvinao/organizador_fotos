"""Herramienta de diagnóstico de solo lectura para validar y calibrar la comparación."""

import argparse
import base64
from html import escape
import json
from pathlib import Path
import sys

if __name__ == "__main__" and str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import pdist

import config
from organizador.comparacion.personas import (
    agrupar_rostros,
    asignar_fotos,
)
from organizador.instancia import Instancia
from organizador.mapeo.huellas import calcular_huella
from organizador.mapeo.imagen import abrir_imagen, ampliar_caja, recortar_rostro
from organizador.modelos_datos import FotoRegistro, RostroId


def _cargar_datos_instancia(
    instancia: Instancia,
) -> tuple[list[FotoRegistro], dict[RostroId, np.ndarray]]:
    if not instancia.datos_disponibles():
        raise RuntimeError(
            "La instancia no tiene datos temporales (_datos/). "
            "No pulses 'Terminar instancia' antes de ejecutar el diagnóstico."
        )
    registros = instancia.almacen.listar_fotos()
    huellas: dict[RostroId, np.ndarray] = {}
    for reg in registros:
        for r in reg.rostros:
            if r.estado == "mapeado":
                rid = (reg.foto_id, r.indice)
                huellas[rid] = instancia.almacen.cargar_huella(rid)
    return registros, huellas


def _cargar_etiquetas(
    registros: list[FotoRegistro],
    ruta_etiquetas: Path,
) -> dict[RostroId, str]:
    bruto = json.loads(Path(ruta_etiquetas).read_text(encoding="utf-8"))
    por_clave: dict[str, RostroId] = {}
    for reg in registros:
        for r in reg.rostros:
            por_clave[f"{reg.ruta_relativa}/{r.indice}"] = (reg.foto_id, r.indice)
            por_clave[f"{reg.foto_id}/{r.indice}"] = (reg.foto_id, r.indice)

    etiquetas: dict[RostroId, str] = {}
    for clave, valor in bruto.items():
        if valor is None:
            continue
        nombre = str(valor).strip()
        if not nombre:
            continue
        if clave in por_clave:
            etiquetas[por_clave[clave]] = nombre
    return etiquetas


def generar_plantilla(
    instancia: Instancia,
    salida_dir: Path,
) -> tuple[Path, Path]:
    """Genera hoja.html y etiquetas_plantilla.json sin modificar la instancia."""
    registros, huellas = _cargar_datos_instancia(instancia)
    personas = agrupar_rostros(huellas)
    resultado = asignar_fotos(personas, registros)

    mapa_reg = {r.foto_id: r for r in registros}
    secciones: list[tuple[str, list[str]]] = [
        (f"persona_{pid}", fids)
        for pid, fids in sorted(resultado.por_persona.items())
    ]
    if resultado.grupos_sin_coincidencia:
        secciones.append(("grupos_sin_coincidencia", resultado.grupos_sin_coincidencia))
    if resultado.revisar:
        secciones.append(("revisar", resultado.revisar))

    plantilla: dict[str, None] = {}
    bloques_html: list[str] = []

    for titulo, fids in secciones:
        tarjetas: list[str] = []
        for fid in fids:
            reg = mapa_reg.get(fid)
            if reg is None:
                continue
            for r in reg.rostros:
                ident = f"{reg.ruta_relativa}/{r.indice}"
                plantilla[ident] = None
                ruta_min = instancia.almacen.ruta_miniatura((reg.foto_id, r.indice))
                if ruta_min.is_file():
                    b64 = base64.b64encode(ruta_min.read_bytes()).decode("ascii")
                    src_min = f"data:image/jpeg;base64,{b64}"
                else:
                    src_min = ""
                ident_esc = escape(ident, quote=True)
                tarjetas.append(
                    f'<div class="rostro"><img src="{src_min}" alt="{ident_esc}">'
                    f'<span>{ident_esc}</span></div>'
                )
        if tarjetas:
            bloques_html.append(
                f"<section><h2>{escape(titulo)}</h2><div class='rejilla'>{''.join(tarjetas)}</div></section>"
            )

    salida_dir.mkdir(parents=True, exist_ok=True)
    hoja_path = salida_dir / "hoja.html"
    plantilla_path = salida_dir / "etiquetas_plantilla.json"

    html_doc = (
        "<!DOCTYPE html><html lang='es'><head><meta charset='UTF-8'>"
        "<title>Hoja de diagnóstico</title>"
        "<style>body{font-family:sans-serif;padding:1rem}.rejilla{display:flex;flex-wrap:wrap;gap:8px}"
        ".rostro{border:1px solid #ccc;padding:4px;text-align:center;font-size:12px}"
        ".rostro img{display:block;width:80px;height:80px;object-fit:cover;margin-bottom:4px}</style>"
        "</head><body><h1>Rostros detectados</h1>"
        + "".join(bloques_html)
        + "</body></html>"
    )
    hoja_path.write_text(html_doc, encoding="utf-8")
    plantilla_path.write_text(
        json.dumps(plantilla, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return hoja_path, plantilla_path


def _resumen_vector(valores: list[float]) -> dict[str, float | int]:
    arr = np.asarray(valores, dtype=np.float64)
    if arr.size == 0:
        return {"count": 0, "min": 0.0, "p5": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0}
    return {
        "count": int(arr.size),
        "min": float(np.min(arr)),
        "p5": float(np.percentile(arr, 5)),
        "p50": float(np.percentile(arr, 50)),
        "p95": float(np.percentile(arr, 95)),
        "max": float(np.max(arr)),
    }


def calcular_distribuciones_y_auc(
    huellas: dict[RostroId, np.ndarray],
    etiquetas: dict[RostroId, str],
) -> dict:
    """Calcula distancias entre rostros de la misma persona y de personas distintas, más AUC."""
    ids = [rid for rid in huellas if rid in etiquetas]
    mismo: list[float] = []
    distinto: list[float] = []

    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            a, b = ids[i], ids[j]
            d = float(np.linalg.norm(huellas[a] - huellas[b]))
            if etiquetas[a] == etiquetas[b]:
                mismo.append(d)
            else:
                distinto.append(d)

    auc = 0.0
    if mismo and distinto:
        m_arr = np.asarray(mismo)[:, None]
        d_arr = np.asarray(distinto)[None, :]
        auc = float((np.sum(m_arr < d_arr) + 0.5 * np.sum(m_arr == d_arr)) / (len(mismo) * len(distinto)))

    return {
        "mismo": _resumen_vector(mismo),
        "distinto": _resumen_vector(distinto),
        "auc": auc,
    }


def _evaluar_clusters(
    grupos_rostros: list[list[RostroId]],
    etiquetas: dict[RostroId, str],
) -> dict[str, int]:
    por_cluster: dict[int, set[str]] = {}
    clusters_por_persona: dict[str, set[int]] = {}
    for cid, rostros in enumerate(grupos_rostros):
        for rid in rostros:
            nombre = etiquetas.get(rid)
            if nombre is None:
                continue
            por_cluster.setdefault(cid, set()).add(nombre)
            clusters_por_persona.setdefault(nombre, set()).add(cid)

    repartidas = sum(1 for cids in clusters_por_persona.values() if len(cids) > 1)
    mezcladas = sum(1 for nombres in por_cluster.values() if len(nombres) > 1)
    return {
        "personas_obtenidas": len(por_cluster),
        "repartidas": repartidas,
        "mezcladas": mezcladas,
    }


def barrido_con_y_sin_regla(
    huellas: dict[RostroId, np.ndarray],
    etiquetas: dict[RostroId, str],
    umbrales: list[float] | None = None,
) -> list[dict]:
    """Evalúa umbrales de 0.8 a 1.4 (pasos de 0.05) con y sin regla de la misma foto."""
    if umbrales is None:
        umbrales = [round(0.8 + 0.05 * i, 2) for i in range(13)]

    huellas_etq = {rid: vec for rid, vec in huellas.items() if rid in etiquetas}
    ids = sorted(huellas_etq.keys())
    if len(ids) < 2:
        return []

    vectores = np.stack([np.asarray(huellas_etq[rid], dtype=np.float32) for rid in ids])
    enlace_sin = linkage(pdist(vectores, metric="euclidean"), method="average")

    filas: list[dict] = []
    for u in umbrales:
        personas_con = agrupar_rostros(huellas_etq, umbral=u)
        grupos_con = [p.rostros for p in personas_con]
        eval_con = _evaluar_clusters(grupos_con, etiquetas)

        etq_sin = fcluster(enlace_sin, t=u, criterion="distance")
        grupos_sin_map: dict[int, list[RostroId]] = {}
        for rid, cid in zip(ids, etq_sin):
            grupos_sin_map.setdefault(int(cid), []).append(rid)
        eval_sin = _evaluar_clusters(list(grupos_sin_map.values()), etiquetas)

        filas.append({
            "umbral": float(u),
            "con_regla": eval_con,
            "sin_regla": eval_sin,
        })
    return filas


def recalcular_margen(
    instancia: Instancia,
    etiquetas: dict[RostroId, str],
    margenes: tuple[float, ...] = (0.0, 0.1, 0.25),
) -> list[dict]:
    """Recalcula huellas con distintos márgenes desde los originales y mide AUC y repartidas."""
    registros, _ = _cargar_datos_instancia(instancia)
    resultados: list[dict] = []

    for m in margenes:
        huellas_m: dict[RostroId, np.ndarray] = {}
        for reg in registros:
            etiquetados = [r for r in reg.rostros if r.estado == "mapeado" and (reg.foto_id, r.indice) in etiquetas]
            if not etiquetados:
                continue
            img = abrir_imagen(instancia.originales / reg.ruta_relativa)
            try:
                for r in etiquetados:
                    caja_m = ampliar_caja(r.caja, img.size, margen=m)
                    recorte = np.asarray(recortar_rostro(img, caja_m))
                    huellas_m[(reg.foto_id, r.indice)] = calcular_huella(recorte)
            finally:
                img.close()

        dist_info = calcular_distribuciones_y_auc(huellas_m, etiquetas)
        barrido = barrido_con_y_sin_regla(
            huellas_m, etiquetas, umbrales=[config.UMBRAL_PERSONA]
        )
        con = barrido[0]["con_regla"] if barrido else {"repartidas": 0, "mezcladas": 0}
        resultados.append({
            "margen": m,
            "auc": dist_info["auc"],
            "repartidas": con["repartidas"],
            "mezcladas": con["mezcladas"],
        })
    return resultados


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnóstico de comparación de rostros.")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_plan = sub.add_parser("plantilla", help="Genera hoja.html y etiquetas_plantilla.json")
    p_plan.add_argument("ruta_instancia")
    p_plan.add_argument("salida", nargs="?", default="diagnostico_salida")

    p_dist = sub.add_parser("distancias", help="Calcula distribuciones, AUC y barrido con/sin regla")
    p_dist.add_argument("ruta_instancia")
    p_dist.add_argument("etiquetas")

    p_marg = sub.add_parser("margen", help="Compara márgenes 0, 0.1 y 0.25 desde originales")
    p_marg.add_argument("ruta_instancia")
    p_marg.add_argument("etiquetas")

    args = parser.parse_args()
    inst = Instancia.abrir(Path(args.ruta_instancia))

    if args.comando == "plantilla":
        hoja, plantilla = generar_plantilla(inst, Path(args.salida))
        print(f"Generado: {hoja}")
        print(f"Plantilla: {plantilla}")
    elif args.comando == "distancias":
        registros, huellas = _cargar_datos_instancia(inst)
        etiquetas = _cargar_etiquetas(registros, Path(args.etiquetas))
        dist = calcular_distribuciones_y_auc(huellas, etiquetas)
        print("Distancias y AUC:", json.dumps(dist, indent=2))

        filas = barrido_con_y_sin_regla(huellas, etiquetas)
        print("Barrido de umbrales (con vs sin regla de la misma foto):")
        for f in filas:
            c = f["con_regla"]
            s = f["sin_regla"]
            print(
                f"  u={f['umbral']:.2f} | "
                f"CON: personas={c['personas_obtenidas']} repartidas={c['repartidas']} mezcladas={c['mezcladas']} | "
                f"SIN: personas={s['personas_obtenidas']} repartidas={s['repartidas']} mezcladas={s['mezcladas']}"
            )
    elif args.comando == "margen":
        registros, _ = _cargar_datos_instancia(inst)
        etiquetas = _cargar_etiquetas(registros, Path(args.etiquetas))
        res = recalcular_margen(inst, etiquetas)
        print("Comparación de márgenes:", json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
