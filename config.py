"""Configuración centralizada del organizador de fotos."""

DETECCION_CONFIANZA = 0.15
DETECCION_IOU_DUPLICADOS = 0.35
DUPLICADO_IOU_MIN = 0.35
DUPLICADO_DIST_MAX = 1.0
DETECCION_MARGEN = 0.25
MARGEN_HUELLA = 0.0  # FaceNet rinde mejor sin margen extra (AUC 0.918 vs 0.791 con 0.25)

ROSTRO_TAMANO_MIN = 64
BRILLO_MIN = 20
BRILLO_MAX = 235
NITIDEZ_MIN = 50.0  # Varianza del Laplaciano mínima medida sobre NITIDEZ_LADO x NITIDEZ_LADO; pendiente recalibrar con fotos reales del usuario
NITIDEZ_LADO = 160

UMBRAL_PERSONA = 1.10  # Calibrado en T31 con MARGEN_HUELLA=0.0 y duplicados (prueba2: 0 rep, 0 mez, recall=1.0; 50fotos: 0 err, 0 mez, recall=0.990)

# Corrección manual (valores provisionales hasta calibrar)
UMBRAL_SEGURA = 0.90
MARGEN_SEGURA = 0.10
UMBRAL_UNION = 1.25
UMBRAL_POCO_PARECIDO = 1.10
MAX_CANDIDATAS = 5

EXTENSIONES_VALIDAS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
    ".tiff", ".tif", ".avif", ".heic", ".heif",
    ".jfif", ".pjpeg", ".pjp",
}

PUERTO = 5000
