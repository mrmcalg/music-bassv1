# Protocolo del bucle de mejora (una iteración por turno)

Cada iteración sigue el ciclo Analizar → Medir → Mejorar. Haz una sola iteración y termina el turno.

## 1. Leer el estado

Lee solo `mediciones/bucle/registro.md`. No releas los informes completos de `mediciones/`: busca en
ellos con grep solo lo que necesites.

Si las últimas 3 iteraciones del registro terminaron en "descartado", no hagas otra. Escribe en el
registro "bucle detenido: 3 descartes seguidos" y para el bucle.

## 2. Analizar

Elige UN modo de fallo de la última medición (por ejemplo: `faltan` en corchea, `sobran` fuera de la
rejilla, ataque doble). Lee solo la función de `pipeline.py` que lo produce.

## 3. Fijar el criterio ANTES de medir

Escribe en el registro, antes de tocar código:
- la hipótesis (qué causa el fallo y por qué el cambio lo arregla);
- el criterio de éxito con números, sobre las métricas de la evaluación a ciegas;
- el criterio de regresión: `coinciden` no baja y `faltan + sobran` no sube.

No cambies el criterio después de ver el resultado.

## 4. Mejorar

Haz el cambio mínimo en `pipeline.py`. Nada de umbrales elegidos mirando los datos de Odisseo
(ver `CLAUDE.md`, Gotchas).

## 5. Medir

1. Tests: `.venv/Scripts/python.exe -m pytest tests -q`. Deben pasar.
2. Evaluación a ciegas: el comando de `CLAUDE.md`, con salida `datos/bucle/<NNN>.json` (lleva notas: no va al repo)
   (número de iteración). Siempre de cero: no reutilices resultados de iteraciones anteriores.

## 6. Decidir y registrar

- Cumple el criterio y no hay regresión: "conservado". Deja el cambio sin commit para revisión humana.
- Si no: "descartado". Deshaz tu propio cambio en `pipeline.py` con Edit.

Añade al registro una fila a la tabla y 1-3 líneas con lo aprendido. Termina el turno con una sola
línea: iteración, modo de fallo, resultado.
