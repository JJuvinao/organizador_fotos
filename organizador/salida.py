"""Copia de fotos organizadas a carpetas de salida y verificación de totales."""

from dataclasses import dataclass
from pathlib import Path
import shutil

from organizador.comparacion.grupos import ResultadoComparacion
from organizador.instancia import Instancia


@dataclass
class Informe:
    total_entrada: int
    total_salida: int
    por_carpeta: dict[str, int]


def _ruta_sin_colision(carpeta: Path, nombre_archivo: str) -> Path:
    destino = carpeta / nombre_archivo
    if not destino.exists():
        return destino
    stem = Path(nombre_archivo).stem
    suffix = Path(nombre_archivo).suffix
    n = 2
    while True:
        candidato = carpeta / f"{stem}_{n}{suffix}"
        if not candidato.exists():
            return candidato
        n += 1


def organizar_salida(instancia: Instancia, resultado: ResultadoComparacion) -> Informe:
    """Copia cada foto a su única carpeta destino sin sobrescribir y verifica totales."""
    registros = instancia.almacen.listar_fotos()
    mapa_registros = {r.foto_id: r for r in registros}
    total_entrada = len(registros)

    asignaciones: list[tuple[str, list[str]]] = [
        (f"persona_{pid}", fids)
        for pid, fids in sorted(resultado.por_persona.items())
    ]
    asignaciones.extend([
        ("grupos_sin_coincidencia", resultado.grupos_sin_coincidencia),
        ("sin_rostro", resultado.sin_rostro),
        ("revisar", resultado.revisar),
        ("errores", resultado.errores),
    ])

    total_asignadas = sum(len(fids) for _, fids in asignaciones)
    if total_asignadas != total_entrada:
        raise ValueError(
            f"Totales de comparación no cuadran: entrada={total_entrada}, asignadas={total_asignadas}"
        )

    por_carpeta: dict[str, int] = {}
    total_salida = 0

    for nombre_carpeta, foto_ids in asignaciones:
        if not foto_ids:
            continue
        dest_dir = instancia.fotos_dir / nombre_carpeta
        dest_dir.mkdir(parents=True, exist_ok=True)
        copiadas = 0
        for fid in foto_ids:
            reg = mapa_registros.get(fid)
            if reg is None:
                raise ValueError(f"Registro no encontrado para foto_id={fid}")
            origen = instancia.originales / reg.ruta_relativa
            destino = _ruta_sin_colision(dest_dir, origen.name)
            shutil.copy2(origen, destino)
            copiadas += 1
            total_salida += 1
        por_carpeta[nombre_carpeta] = copiadas

    if total_entrada != total_salida:
        raise RuntimeError(
            f"Totales no cuadran tras copiar: entrada={total_entrada}, salida={total_salida}"
        )

    instancia.establecer_estado("organizada")
    return Informe(
        total_entrada=total_entrada,
        total_salida=total_salida,
        por_carpeta=por_carpeta,
    )
