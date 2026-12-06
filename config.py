"""Configuración centralizada del organizador de fotos."""

DETECCION_CONFIANZA = 0.15
DETECCION_IOU_DUPLICADOS = 0.35
DETECCION_MARGEN = 0.25

ROSTRO_TAMANO_MIN = 64
BRILLO_MIN = 20
BRILLO_MAX = 235
NITIDEZ_MIN = 50.0  # Varianza del Laplaciano mínima medida sobre NITIDEZ_LADO x NITIDEZ_LADO; pendiente recalibrar con fotos reales del usuario
NITIDEZ_LADO = 160

UMBRAL_PERSONA = 1.05  # provisional; medido con 10 fotos de una persona: estable entre 1.05 y 1.30; calibrar en T29

EXTENSIONES_VALIDAS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
    ".tiff", ".tif", ".avif", ".heic", ".heif",
    ".jfif", ".pjpeg", ".pjp",
}

PUERTO = 5000
