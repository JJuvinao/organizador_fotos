# Organizador de Fotos

Organiza fotos por persona en dos etapas separadas (mapeo y comparación), mostrando qué rostros se mapearon y cuáles fallaron, sin duplicar fotos.

## Instalación

Requiere **Python 3.12** (probado en 3.12.16; `facenet-pytorch==2.6.0` requiere `numpy<2`, `Pillow<10.3` y `torch==2.2.x`, que no tienen ruedas compatibles en Python 3.13+).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Modelo de puntos faciales (MediaPipe)

Descarga `face_landmarker.task` en la carpeta `modelos/`:

```bash
curl -L -o modelos/face_landmarker.task https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task
```
