# Herramienta de diagnóstico de comparación

Esta herramienta es **de solo lectura**: analiza una instancia existente sin modificar ni borrar nada, para medir por qué una persona termina en varias carpetas.

> **Importante:** **NO pulses "Terminar instancia"** antes de usar esta herramienta, ya que necesita la carpeta `_datos/` con las huellas y miniaturas.

## 1. Generar plantilla y hoja visual

```bash
python herramientas/diagnostico.py plantilla /ruta/a/tu/instancia --salida ./diagnostico_salida
```

Esto crea en `./diagnostico_salida/`:
- `hoja.html`: vista con todas las miniaturas agrupadas por `persona_N` y su identificador `ruta_relativa/indice`.
- `etiquetas_plantilla.json`: archivo con `"ruta_relativa/indice": null`. Rellena el nombre real de cada persona (dejando `null` si no aplica) y guárdalo como `etiquetas.json`.

*(Los archivos generados son locales y están ignorados en `.gitignore`; no los subas al repositorio).*

## 2. Medir distancias, umbrales y criterio de grupos

```bash
python herramientas/diagnostico.py distancias /ruta/a/tu/instancia ./diagnostico_salida/etiquetas.json
```

Muestra:
- Distribución de distancias (mínimo, percentiles 5/50/95, máximo) entre rostros de la misma persona y de personas distintas, más el **AUC**.
- Barrido de umbrales de `0.50` a `1.30` (pasos de `0.05`) para `average`, `complete` y `single`, indicando personas obtenidas, **repartidas** y **mezcladas**.
- Acierto en fotos grupales comparando el criterio **promedio** vs **más cercano**.

## 3. Medir efecto del margen de recorte

```bash
python herramientas/diagnostico.py margen /ruta/a/tu/instancia ./diagnostico_salida/etiquetas.json
```

Recalcula las huellas desde los originales con márgenes `0`, `0.1` y `0.25` y muestra el AUC y las personas repartidas/mezcladas para cada margen.
