# Herramienta de diagnóstico de comparación

Esta herramienta es **de solo lectura**: analiza una instancia existente sin modificar ni borrar nada, para validar y calibrar `UMBRAL_PERSONA` y el margen de recorte.

> **Importante:** **NO pulses "Terminar instancia"** antes de usar esta herramienta, ya que necesita la carpeta `_datos/` con las huellas y miniaturas.

## 1. Generar plantilla y hoja visual

```bash
python herramientas/diagnostico.py plantilla /ruta/a/tu/instancia ./diagnostico_salida
```

Esto crea en `./diagnostico_salida/`:
- `hoja.html`: vista con todas las miniaturas agrupadas por `persona_N` y su identificador `ruta_relativa/indice`.
- `etiquetas_plantilla.json`: archivo con `"ruta_relativa/indice": null`. Rellena el nombre real de cada persona (dejando `null` si no aplica) y guárdalo como `etiquetas.json`.

*(Los archivos generados son locales y están ignorados en `.gitignore`; no los subas al repositorio).*

## 2. Medir distancias y barrido de umbrales

```bash
python herramientas/diagnostico.py distancias /ruta/a/tu/instancia ./diagnostico_salida/etiquetas.json
```

Muestra:
- Distribución de distancias (mínimo, percentiles 5/50/95, máximo) entre rostros de la misma persona y de personas distintas, más el **AUC**.
- Barrido de umbrales de `0.80` a `1.40` (pasos de `0.05`) **con y sin** la regla de la misma foto, indicando personas obtenidas, **repartidas** y **mezcladas**.

## 3. Medir efecto del margen de recorte

```bash
python herramientas/diagnostico.py margen /ruta/a/tu/instancia ./diagnostico_salida/etiquetas.json
```

Recalcula las huellas desde los originales con márgenes `0`, `0.1` y `0.25` y muestra el AUC y las personas repartidas/mezcladas para cada margen.

## 4. Comparar variantes de huella y reglas

```bash
python herramientas/diagnostico.py variantes /ruta/a/tu/instancia ./diagnostico_salida/etiquetas.json
```

Evalúa 7 variantes de huella (`margen_0.0`, `margen_0.05`, `margen_0.10`, `volteo`, `alineacion_ojos`, `mtcnn`, `casia_webface`) combinadas con la regla de la misma foto y el filtro de duplicados (`IoMin >= 0.35`, `dist < 1.0`), guardando el informe en `diagnostico_salida/`.
