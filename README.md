# Organizador de Fotos

Organiza fotos por persona en dos etapas separadas (mapeo y comparación), mostrando qué rostros se mapearon y cuáles fallaron, sin modificar ni duplicar las fotos originales.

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

Este archivo `.task` no se incluye en el repositorio; sin él, el mapeo se detendrá indicando que falta el modelo. Los puntos faciales son únicamente visuales (se dibujan en las miniaturas de revisión): si un rostro válido no obtiene puntos, igualmente se calcula su huella y participa en la comparación.

### Pesos de FaceNet

La primera vez que se ejecuta el mapeo, `facenet-pytorch` descarga automáticamente los pesos preentrenados (`vggface2`) desde internet y los guarda en caché local. Si no hay conexión en esa primera ejecución, el sistema avisará antes de iniciar el mapeo.

## Cómo ejecutar

```bash
source .venv/bin/activate
python run.py
```

Luego abre `http://127.0.0.1:5000` en tu navegador. El servidor escucha únicamente en local (`127.0.0.1`).

## Qué es una instancia

Una **instancia** es un trabajo de organización definido por dos rutas:

1. La carpeta con tus **fotos originales** (nunca se modifican ni se borran).
2. La carpeta de la **instancia**, donde se crean:
   - `fotos/`: las copias organizadas en carpetas.
   - `_datos/`: archivos temporales del análisis (JSON, vectores `.npy` y miniaturas).

Al pulsar **Terminar instancia** (con confirmación), se borra **únicamente** `_datos/`, conservando intactas todas las fotos organizadas en `fotos/` y tus originales.

## Carpetas de salida (`fotos/`)

Cada foto de entrada termina en **exactamente una** carpeta:

- `persona_1`, `persona_2`, …: fotos de cada persona identificada (ordenadas de más a menos fotos). Todos los rostros válidos (individuales y grupales) se agrupan juntos con la regla **"misma foto, personas distintas"** (dos rostros de la misma foto nunca se fusionan). **Si una foto grupal contiene varias personas, se asigna a la persona que aparece en más fotos**; no se duplica.
- `grupos_sin_coincidencia`: fotos grupales donde ninguna de sus personas aparece en otras fotos.
- `sin_rostro`: fotos donde no se detectó ningún rostro.
- `revisar`: fotos individuales cuyo rostro falló el control de calidad/puntos/huella, o fotos grupales sin ningún rostro comparable que haya coincidido.
- `errores`: archivos que no pudieron abrirse o estaban dañados.

## Revisar y corregir

Tras organizar, puedes pulsar **Revisar** en la pantalla final para abrir `/correccion` y corregir errores sin abrir el explorador de archivos:

- **Mezclas:** muestra las carpetas ordenando primero los rostros menos parecidos al resto (`Muy parecido`, `Parecido`, `Poco parecido`). Puedes seleccionar fotos mal ubicadas y moverlas a `por_organizar`, y luego reubicarlas con sugerencias de hasta 5 candidatas (o crear una `persona_N` nueva).
- **Misma persona en dos carpetas:** sugiere pares de carpetas que podrían ser la misma persona (o permite juntar dos carpetas a mano).
- **Deshacer:** revierte la última operación realizada en la revisión.

Valores provisionales de corrección en `config.py` (calibrables):
- `UMBRAL_SEGURA = 0.90`
- `MARGEN_SEGURA = 0.10`
- `UMBRAL_UNION = 1.25`
- `UMBRAL_POCO_PARECIDO = 1.10`
- `MAX_CANDIDATAS = 5`

## Pruebas

```bash
.venv/bin/pytest -v
```
