"""Carga centralizada y errores de modelos de visión."""


class ErrorModelo(Exception):
    """Error al cargar o inicializar un modelo requerido (MediaPipe o FaceNet)."""


def precargar_modelos() -> None:
    """Carga detector, puntos faciales y FaceNet; lanza ErrorModelo si alguno falla."""
    from organizador.mapeo import detector, huellas, puntos

    try:
        if getattr(detector, "_detector", None) is None:
            raise ErrorModelo("El detector de rostros no está inicializado.")
    except ErrorModelo:
        raise
    except Exception as exc:
        raise ErrorModelo(f"No se pudo cargar el detector de rostros: {exc}") from exc

    puntos._obtener_landmarker()
    huellas.get_model()
