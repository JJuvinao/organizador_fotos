"""Herramienta de diagnóstico de solo lectura para calibrar la comparación."""

import argparse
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
from organizador.comparacion.grupos import comparar
from organizador.comparacion.individuales import (
    Persona,
    agrupar_individuales,
    separar_individuales_y_grupos,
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
    individuales, grupos = separar_individuales_y_grupos(registros)
    huellas_ind = {
        (reg.foto_id, reg.rostros[0].indice): huellas[(reg.foto_id, reg.rostros[0].indice)]
        for reg in individuales
        if reg.rostros[0].estado == "mapeado"
    }
    personas = agrupar_individuales(huellas_ind)
    resultado = comparar(personas, grupos, huellas)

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
                src_min = escape(str(ruta_min.resolve()), quote=True)
                ident_esc = escape(ident, quote=True)
                tarjetas.append(
                    f'<div class="rostro"><img src="file://{src_min}" alt="{ident_esc}">'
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


def barrido_umbrales(
    huellas_ind: dict[RostroId, np.ndarray],
    etiquetas: dict[RostroId, str],
    umbrales: list[float] | None = None,
    metodos: tuple[str, ...] = ("average", "complete", "single"),
) -> list[dict]:
    """Evalúa umbrales y métodos de enlace contando personas repartidas y carpetas mezcladas."""
    if umbrales is None:
        umbrales = [round(0.5 + 0.05 * i, 2) for i in range(17)]

    ids = [rid for rid in huellas_ind if rid in etiquetas]
    if len(ids) < 2:
        return []

    vectores = np.stack([np.asarray(huellas_ind[rid], dtype=np.float32) for rid in ids])
    dists = pdist(vectores, metric="euclidean")

    filas: list[dict] = []
    for metodo in metodos:
        enlace = linkage(dists, method=metodo)
        for u in umbrales:
            clusters_arr = fcluster(enlace, t=u, criterion="distance")
            por_cluster: dict[int, set[str]] = {}
            clusters_por_persona: dict[str, set[int]] = {}
            for rid, cid in zip(ids, clusters_arr):
                nombre = etiquetas[rid]
                cid_int = int(cid)
                por_cluster.setdefault(cid_int, set()).add(nombre)
                clusters_por_persona.setdefault(nombre, set()).add(cid_int)

            repartidas = sum(1 for cids in clusters_por_persona.values() if len(cids) > 1)
            mezcladas = sum(1 for nombres in por_cluster.values() if len(nombres) > 1)
            filas.append({
                "metodo": metodo,
                "umbral": float(u),
                "personas_obtenidas": len(por_cluster),
                "repartidas": repartidas,
                "mezcladas": mezcladas,
            })
    return filas


def evaluar_criterio_grupos(
    personas: list[Persona],
    grupos: list[FotoRegistro],
    huellas: dict[RostroId, np.ndarray],
    etiquetas: dict[RostroId, str],
    umbral: float = config.UMBRAL_GRUPO,
) -> dict[str, dict[str, int]]:
    """Compara criterio promedio vs rostro más cercano en fotos grupales."""
    etq_persona: dict[int, set[str]] = {}
    for p in personas:
        nombres = {etiquetas[rid] for rid in p.rostros if rid in etiquetas}
        etq_persona[p.id] = nombres

    res = {
        "promedio": {"aciertos": 0, "total": 0},
        "mas_cercano": {"aciertos": 0, "total": 0},
    }

    for g in grupos:
        comp = [(g.foto_id, r.indice) for r in g.rostros if r.estado == "mapeado" and (g.foto_id, r.indice) in huellas]
        nombres_grupo = {etiquetas[rid] for rid in comp if rid in etiquetas}
        if not comp or not nombres_grupo:
            continue

        for criterio in ("promedio", "mas_cercano"):
            res[criterio]["total"] += 1
            mejor_p = None
            mejor_d = float("inf")
            for p in personas:
                dists_persona = []
                for rid_g in comp:
                    dists = [
                        float(np.linalg.norm(huellas[rid_g] - huellas[rid_p]))
                        for rid_p in p.rostros
                        if rid_p in huellas
                    ]
                    if dists:
                        val = float(np.mean(dists)) if criterio == "promedio" else float(np.min(dists))
                        dists_persona.append(val)
                if dists_persona:
                    d_foto = min(dists_persona)
                    if d_foto < mejor_d:
                        mejor_d = d_foto
                        mejor_p = p.id
            if mejor_p is not None and mejor_d < umbral and (etq_persona[mejor_p] & nombres_grupo):
                res[criterio]["aciertos"] += 1

    return res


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
        huellas_ind_m: dict[RostroId, np.ndarray] = {}
        for reg in registros:
            etiquetados = [r for r in reg.rostros if r.estado == "mapeado" and (reg.foto_id, r.indice) in etiquetas]
            if not etiquetados:
                continue
            img = abrir_imagen(instancia.originales / reg.ruta_relativa)
            try:
                for r in etiquetados:
                    caja_m = ampliar_caja(r.caja, img.size, margen=m)
                    recorte = np.asarray(recortar_rostro(img, caja_m))
                    vec = calcular_huella(recorte)
                    rid = (reg.foto_id, r.indice)
                    huellas_m[rid] = vec
                    if len(reg.rostros) == 1:
                        huellas_ind_m[rid] = vec
            finally:
                img.close()

        dist_info = calcular_distribuciones_y_auc(huellas_m, etiquetas)
        barrido = barrido_umbrales(
            huellas_ind_m, etiquetas, umbrales=[config.UMBRAL_PERSONA], metodos=("average",)
        )
        repartidas = barrido[0]["repartidas"] if barrido else 0
        mezcladas = barrido[0]["mezcladas"] if barrido else 0
        resultados.append({
            "margen": m,
            "auc": dist_info["auc"],
            "repartidas": repartidas,
            "mezcladas": mezcladas,
        })
    return resultados


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnóstico de comparación de rostros.")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_plan = sub.add_parser("plantilla", help="Genera hoja.html y etiquetas_plantilla.json")
    p_plan.add_argument("ruta_instancia")
    p_plan.add_argument("--salida", default="diagnostico_salida")

    p_dist = sub.add_parser("distancias", help="Calcula distribuciones, AUC, barrido y grupos")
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

        individuales, grupos = separar_individuales_y_grupos(registros)
        huellas_ind = {
            (reg.foto_id, reg.rostros[0].indice): huellas[(reg.foto_id, reg.rostros[0].indice)]
            for reg in individuales
            if reg.rostros[0].estado == "mapeado"
        }
        filas = barrido_umbrales(huellas_ind, etiquetas)
        print("Barrido de umbrales:")
        for f in filas:
            print(f"  {f['metodo']:8s} u={f['umbral']:.2f} -> personas={f['personas_obtenidas']} repartidas={f['repartidas']} mezcladas={f['mezcladas']}")

        personas = agrupar_individuales(huellas_ind)
        crit = evaluar_criterio_grupos(personas, grupos, huellas, etiquetas)
        print("Grupos promedio vs mas_cercano:", json.dumps(crit, indent=2))
    elif args.comando == "margen":
        registros, _ = _cargar_datos_instancia(inst)
        etiquetas = _cargar_etiquetas(registros, Path(args.etiquetas))
        res = recalcular_margen(inst, etiquetas)
        print("Comparación de márgenes:", json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
