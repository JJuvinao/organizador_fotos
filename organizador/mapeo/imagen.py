"""Utilidades de apertura, listado y recorte de imágenes."""

from pathlib import Path
from PIL import Image, ImageOps
import pillow_heif

import config

pillow_heif.register_heif_opener()


def abrir_imagen(ruta: Path) -> Image.Image:
    """Abre una imagen, corrige su orientación EXIF y la convierte a RGB."""
    with Image.open(ruta) as img:
        corregida = ImageOps.exif_transpose(img)
        return corregida.convert("RGB")


def listar_fotos(carpeta: Path) -> list[Path]:
    """Lista recursivamente las fotos válidas en una carpeta, ordenadas."""
    if not carpeta.exists():
        raise FileNotFoundError(f"La carpeta {carpeta} no existe.")
    fotos = [
        p for p in carpeta.rglob("*")
        if p.is_file() and p.suffix.lower() in config.EXTENSIONES_VALIDAS
    ]
    return sorted(fotos)


def recortar_rostro(imagen: Image.Image, caja: tuple[int, int, int, int]) -> Image.Image:
    """Devuelve una copia del recorte de rostro dado por (x, y, ancho, alto)."""
    x, y, ancho, alto = caja
    return imagen.crop((x, y, x + ancho, y + alto)).copy()
