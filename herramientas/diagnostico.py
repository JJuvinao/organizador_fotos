"""Herramienta de diagnóstico de solo lectura para validar y calibrar la comparación."""

import argparse
import base64
from html import escape
import json
import math
from pathlib import Path
import sys

if __name__ == "__main__" and str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from PIL import Image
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


def _io_min(caja_a: tuple[int, int, int, int], caja_b: tuple[int, int, int, int]) -> float:
    x1, y1, w1, h1 = caja_a
    x2, y2, w2, h2 = caja_b
    xi = max(x1, x2)
    yi = max(y1, y2)
    wi = min(x1 + w1, x2 + w2) - xi
    hi = min(y1 + h1, y2 + h2) - yi
    if wi <= 0 or hi <= 0:
        return 0.0
    inter = wi * hi
    area_min = min(w1 * h1, w2 * h2)
    return inter / area_min if area_min > 0 else 0.0


def filtrar_duplicados_misma_foto(
    registros: list[FotoRegistro],
    huellas: dict[RostroId, np.ndarray],
    iou_min: float = 0.35,
    dist_max: float = 1.0,
) -> dict[RostroId, np.ndarray]:
    """Quita el rostro de menor área cuando dos rostros de la misma foto tienen IoMin >= 0.35 y dist < 1.0."""
    eliminados: set[RostroId] = set()
    for reg in registros:
        rostros = [r for r in reg.rostros if (reg.foto_id, r.indice) in huellas]
        for i in range(len(rostros)):
            ra = rostros[i]
            rid_a = (reg.foto_id, ra.indice)
            if rid_a in eliminados:
                continue
            for j in range(i + 1, len(rostros)):
                rb = rostros[j]
                rid_b = (reg.foto_id, rb.indice)
                if rid_b in eliminados:
                    continue
                if _io_min(ra.caja, rb.caja) >= iou_min:
                    d = float(np.linalg.norm(huellas[rid_a] - huellas[rid_b]))
                    if d < dist_max:
                        area_a = ra.caja[2] * ra.caja[3]
                        area_b = rb.caja[2] * rb.caja[3]
                        if area_a < area_b:
                            eliminados.add(rid_a)
                            break
                        else:
                            eliminados.add(rid_b)

    return {rid: vec for rid, vec in huellas.items() if rid not in eliminados}


def huella_con_volteo(recorte: np.ndarray, fn_huella=calcular_huella) -> np.ndarray:
    """Calcula el promedio normalizado L2 de la huella del recorte y su espejo horizontal."""
    v1 = np.asarray(fn_huella(recorte), dtype=np.float32)
    v2 = np.asarray(fn_huella(recorte[:, ::-1, :]), dtype=np.float32)
    prom = (v1 + v2) / 2.0
    norma = float(np.linalg.norm(prom))
    return (prom / norma).astype(np.float32) if norma > 0 else prom.astype(np.float32)


def alinear_recorte_por_ojos(
    imagen: Image.Image,
    caja: tuple[int, int, int, int],
    caja_ampliada: tuple[int, int, int, int],
    puntos: list[tuple[float, float]] | None,
) -> Image.Image:
    """Gira el recorte para nivelar los ojos (índices 33 y 263) en horizontal."""
    if puntos is None or len(puntos) <= 263:
        return recortar_rostro(imagen, caja)

    ax, ay, _, _ = caja_ampliada
    p_izq = (ax + puntos[33][0], ay + puntos[33][1])
    p_der = (ax + puntos[263][0], ay + puntos[263][1])
    if p_izq[0] > p_der[0]:
        p_izq, p_der = p_der, p_izq

    dx = p_der[0] - p_izq[0]
    dy = p_der[1] - p_izq[1]
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return recortar_rostro(imagen, caja)

    angulo = math.degrees(math.atan2(dy, dx))
    x, y, w, h = caja
    cx = x + w / 2.0
    cy = y + h / 2.0
    rotada = imagen.rotate(angulo, resample=Image.BILINEAR, center=(cx, cy))
    return rotada.crop((x, y, x + w, y + h)).copy()


def barrido_variante(
    huellas: dict[RostroId, np.ndarray],
    etiquetas: dict[RostroId, str],
    umbrales: list[float] | None = None,
    con_regla_misma_foto: bool = True,
) -> list[dict]:
    """Calcula recall de pares de la misma persona y uniones erróneas de personas distintas."""
    if umbrales is None:
        umbrales = [round(0.90 + 0.05 * i, 2) for i in range(9)]

    huellas_etq = {rid: vec for rid, vec in huellas.items() if rid in etiquetas}
    ids = sorted(huellas_etq.keys())
    if len(ids) < 2:
        return []

    total_mismo = 0
    total_distinto = 0
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            if etiquetas[ids[i]] == etiquetas[ids[j]]:
                total_mismo += 1
            else:
                total_distinto += 1

    enlace_sin = None
    if not con_regla_misma_foto:
        vectores = np.stack([np.asarray(huellas_etq[rid], dtype=np.float32) for rid in ids])
        enlace_sin = linkage(pdist(vectores, metric="euclidean"), method="average")

    filas: list[dict] = []
    for u in umbrales:
        if con_regla_misma_foto:
            grupos_rostros = [p.rostros for p in agrupar_rostros(huellas_etq, umbral=u)]
        else:
            etq_sin = fcluster(enlace_sin, t=u, criterion="distance")
            gmap: dict[int, list[RostroId]] = {}
            for rid, cid in zip(ids, etq_sin):
                gmap.setdefault(int(cid), []).append(rid)
            grupos_rostros = list(gmap.values())

        cluster_de: dict[RostroId, int] = {}
        for cid, rostros in enumerate(grupos_rostros):
            for rid in rostros:
                cluster_de[rid] = cid

        mismo_unidos = 0
        distinto_unidos = 0
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                if cluster_de[ids[i]] == cluster_de[ids[j]]:
                    if etiquetas[ids[i]] == etiquetas[ids[j]]:
                        mismo_unidos += 1
                    else:
                        distinto_unidos += 1

        ev = _evaluar_clusters(grupos_rostros, etiquetas)
        recall = (mismo_unidos / total_mismo) if total_mismo > 0 else 1.0
        filas.append({
            "umbral": float(u),
            "personas_obtenidas": ev["personas_obtenidas"],
            "repartidas": ev["repartidas"],
            "mezcladas": ev["mezcladas"],
            "recall": float(recall),
            "uniones_erroneas": distinto_unidos,
        })
    return filas


def _calcular_huellas_variantes(
    instancia: Instancia,
    registros: list[FotoRegistro],
    etiquetas: dict[RostroId, str],
) -> dict[str, dict[RostroId, np.ndarray]]:
    """Recalcula las 7 variantes de huella desde los originales para fotos con rostros etiquetados."""
    import torch
    from facenet_pytorch import InceptionResnetV1, MTCNN

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    mtcnn = MTCNN(keep_all=True, image_size=160, margin=0, device=device)
    modelo_vgg = InceptionResnetV1(pretrained="vggface2").eval().to(device)
    modelo_casia = InceptionResnetV1(pretrained="casia-webface").eval().to(device)

    def _huella_con_modelo(recorte: np.ndarray, modelo) -> np.ndarray:
        pil_img = Image.fromarray(np.asarray(recorte, dtype=np.uint8)).convert("RGB")
        pil_img = pil_img.resize((160, 160), Image.LANCZOS)
        tensor = torch.tensor(np.asarray(pil_img), dtype=torch.float32)
        tensor = (tensor.permute(2, 0, 1).unsqueeze(0) - 127.5) / 128.0
        with torch.no_grad():
            vec = modelo(tensor.to(device))
        return vec.squeeze(0).cpu().numpy().astype(np.float32)

    variantes: dict[str, dict[RostroId, np.ndarray]] = {
        "margen_0.0": {},
        "margen_0.05": {},
        "margen_0.10": {},
        "volteo": {},
        "alineacion_ojos": {},
        "mtcnn": {},
        "casia_webface": {},
    }

    fotos_con_etiquetas = {rid[0] for rid in etiquetas}
    for reg in registros:
        mapeados = [r for r in reg.rostros if r.estado == "mapeado"]
        if not mapeados or reg.foto_id not in fotos_con_etiquetas:
            continue

        img = abrir_imagen(instancia.originales / reg.ruta_relativa)
        try:
            # MTCNN sobre la foto completa una sola vez
            cajas_mtcnn, _ = mtcnn.detect(img)
            tensores_mtcnn = None
            if cajas_mtcnn is not None and len(cajas_mtcnn) > 0:
                tensores_mtcnn = mtcnn.extract(img, cajas_mtcnn, save_path=None)

            for r in mapeados:
                rid = (reg.foto_id, r.indice)
                # 1-2. Márgenes 0.0, 0.05, 0.10
                for m, clave in ((0.0, "margen_0.0"), (0.05, "margen_0.05"), (0.10, "margen_0.10")):
                    cm = ampliar_caja(r.caja, img.size, margen=m)
                    recm = np.asarray(recortar_rostro(img, cm))
                    variantes[clave][rid] = calcular_huella(recm)

                # 3. Volteo horizontal sobre margen 0.0
                c0 = ampliar_caja(r.caja, img.size, margen=0.0)
                rec0 = np.asarray(recortar_rostro(img, c0))
                variantes["volteo"][rid] = huella_con_volteo(rec0)

                # 4. Alineación por ojos
                caja_amp = ampliar_caja(r.caja, img.size, margen=config.DETECCION_MARGEN)
                rec_al = alinear_recorte_por_ojos(img, r.caja, caja_amp, r.puntos)
                variantes["alineacion_ojos"][rid] = calcular_huella(np.asarray(rec_al))

                # 5. MTCNN emparejado por mayor IoU con r.caja
                vec_mtcnn = None
                if cajas_mtcnn is not None and tensores_mtcnn is not None:
                    rx, ry, rw, rh = r.caja
                    mejor_iou = 0.0
                    mejor_idx = -1
                    for k, box in enumerate(cajas_mtcnn):
                        bx1, by1, bx2, by2 = [float(v) for v in box]
                        xi = max(rx, bx1)
                        yi = max(ry, by1)
                        wi = min(rx + rw, bx2) - xi
                        hi = min(ry + rh, by2) - yi
                        if wi > 0 and hi > 0:
                            inter = wi * hi
                            union = rw * rh + (bx2 - bx1) * (by2 - by1) - inter
                            iou = inter / union if union > 0 else 0.0
                            if iou > mejor_iou:
                                mejor_iou = iou
                                mejor_idx = k
                    if mejor_idx >= 0 and mejor_iou > 0.1:
                        t = tensores_mtcnn[mejor_idx].unsqueeze(0).to(device)
                        with torch.no_grad():
                            vec_mtcnn = modelo_vgg(t).squeeze(0).cpu().numpy().astype(np.float32)
                variantes["mtcnn"][rid] = vec_mtcnn if vec_mtcnn is not None else variantes["margen_0.0"][rid]

                # 6. casia-webface
                variantes["casia_webface"][rid] = _huella_con_modelo(rec0, modelo_casia)
        finally:
            img.close()

    return variantes


def ejecutar_variantes(
    instancia: Instancia,
    etiquetas: dict[RostroId, str],
    registros: list[FotoRegistro],
) -> dict:
    """Evalúa todas las combinaciones de huella y reglas y devuelve las tablas ordenadas."""
    variantes_huella = _calcular_huellas_variantes(instancia, registros, etiquetas)
    resumen_auc: list[dict] = []
    mejores_recall: list[dict] = []

    for nombre_h, huellas_base in variantes_huella.items():
        for dup in ("ninguno", "quitar_menor"):
            huellas = (
                filtrar_duplicados_misma_foto(registros, huellas_base)
                if dup == "quitar_menor"
                else huellas_base
            )
            auc = calcular_distribuciones_y_auc(huellas, etiquetas)["auc"]
            for con_regla in (True, False):
                filas = barrido_variante(
                    huellas, etiquetas, con_regla_misma_foto=con_regla
                )
                if not filas:
                    continue
                mejor = max(filas, key=lambda f: (-f["uniones_erroneas"], f["recall"]))
                mejores_recall.append({
                    "huella": nombre_h,
                    "duplicados": dup,
                    "regla_misma_foto": con_regla,
                    "auc": auc,
                    **mejor,
                })
            resumen_auc.append({
                "huella": nombre_h,
                "duplicados": dup,
                "auc": auc,
            })

    resumen_auc.sort(key=lambda x: -x["auc"])
    mejores_recall.sort(key=lambda x: (x["uniones_erroneas"], -x["recall"], -x["auc"]))
    return {
        "por_auc": resumen_auc,
        "por_recall_y_errores": mejores_recall,
    }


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

    p_var = sub.add_parser("variantes", help="Compara variantes de huella y reglas")
    p_var.add_argument("ruta_instancia")
    p_var.add_argument("etiquetas")
    p_var.add_argument("--salida", default=None)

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
    elif args.comando == "variantes":
        registros, _ = _cargar_datos_instancia(inst)
        etiquetas = _cargar_etiquetas(registros, Path(args.etiquetas))
        res = ejecutar_variantes(inst, etiquetas, registros)
        lineas = ["=== ORDENADO POR AUC ==="]
        for f in res["por_auc"]:
            lineas.append(f"  {f['huella']:16s} dup={f['duplicados']:12s} AUC={f['auc']:.4f}")
        lineas.append("\n=== ORDENADO POR MENOS UNIONES ERRÓNEAS Y MAYOR RECALL ===")
        for f in res["por_recall_y_errores"]:
            lineas.append(
                f"  {f['huella']:16s} dup={f['duplicados']:12s} misma_foto={str(f['regla_misma_foto']):5s} "
                f"u={f['umbral']:.2f} err={f['uniones_erroneas']:2d} recall={f['recall']:.3f} "
                f"personas={f['personas_obtenidas']:2d} rep={f['repartidas']} mez={f['mezcladas']} AUC={f['auc']:.4f}"
            )
        lineas.append("\n=== TOP 3 ===")
        for f in res["por_recall_y_errores"][:3]:
            lineas.append(f"  {json.dumps(f, ensure_ascii=False)}")
        texto = "\n".join(lineas)
        print(texto)
        out_path = Path(args.salida) if args.salida else Path("diagnostico_salida") / f"informe_variantes_{inst.ruta.name}.txt"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(texto, encoding="utf-8")
        print(f"\nInforme guardado en: {out_path}")


if __name__ == "__main__":
    main()
