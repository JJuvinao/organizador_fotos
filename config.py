"""Configuración centralizada del organizador de fotos."""

DETECCION_CONFIANZA = 0.15
DETECCION_IOU_DUPLICADOS = 0.35
DETECCION_MARGEN = 0.25
MARGEN_HUELLA = 0.0  # FaceNet rinde mejor sin margen extra (AUC 0.918 vs 0.791 con 0.25)

ROSTRO_TAMANO_MIN = 64
BRILLO_MIN = 20
BRILLO_MAX = 235
NITIDEZ_MIN = 50.0  # Varianza del Laplaciano mínima medida sobre NITIDEZ_LADO x NITIDEZ_LADO; pendiente recalibrar con fotos reales del usuario
NITIDEZ_LADO = 160

UMBRAL_PERSONA = 1.18  # Centro de la zona estable [1.10, 1.25] con MARGEN_HUELLA=0.0 (3 personas, 0 repartidas, 0 mezcladas, AUC=0.9183 en prueba2)

EXTENSIONES_VALIDAS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
    ".tiff", ".tif", ".avif", ".heic", ".heif",
    ".jfif", ".pjpeg", ".pjp",
}

PUERTO = 5000
