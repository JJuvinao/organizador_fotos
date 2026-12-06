# Conjunto de prueba etiquetado

Coloca aquí tus fotos reales (no se suben al repositorio; están ignoradas en `.gitignore`).

## Formato de `etiquetas.json`

Asocia cada `ruta_relativa` (respecto a `tests/datos/`) con la lista de nombres de las personas que aparecen en la foto, una entrada por rostro:

```json
{
  "ana_1.jpg": ["Ana"],
  "subcarpeta/luis_1.jpg": ["Luis"],
  "grupo_1.jpg": ["Ana", "Luis"]
}
```
