"""Configuración centralizada del organizador de fotos."""

DETECCION_CONFIANZA = 0.15
DETECCION_IOU_DUPLICADOS = 0.35
DETECCION_MARGEN = 0.25

ROSTRO_TAMANO_MIN = 64
BRILLO_MIN = 20
BRILLO_MAX = 235
NITIDEZ_MIN = 50.0  # Varianza del Laplaciano mínima medida sobre NITIDEZ_LADO x NITIDEZ_LADO; pendiente recalibrar con fotos reales del usuario
NITIDEZ_LADO = 160

UMBRAL_PERSONA = 0.8  # Provisional; se calibra en T12
UMBRAL_GRUPO = 0.8  # Provisional; se calibra en T13

EXTENSIONES_VALIDAS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
    ".tiff", ".tif", ".avif", ".heic", ".heif",
    ".jfif", ".pjpeg", ".pjp",
}

PUERTO = 5000
