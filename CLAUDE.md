# Bass Tab Local

App que transcribe el bajo de una canción a tablatura. Código principal: `pipeline.py` (transcripción),
`selfimprove.py` (auto-mejora por síntesis), `app.py` (FastAPI). Detalle en `README.md`.

## Comandos

- Tests (unos 20 s, 64 tests): `.venv/Scripts/python.exe -m pytest tests -q`
  - pytest no está en `requirements.txt`: `.venv/Scripts/python.exe -m pip install pytest`
- Evaluar a ciegas contra la tab oficial de Odisseo (unos 3 min, solo mide, no cambia nada):
  ```
  .venv/Scripts/python.exe herramientas/evaluar_a_ciegas.py "projects/Odisseo NO (video con letra) (Bajo)/stems/bass.mp3" mediciones/validacion_Odisseo/referencia.json <salida.json> --excluir Odisseo
  ```
  Corre la app de cero sobre el stem de n8n, como con una canción nueva. La referencia solo se usa
  después, para medir. Detalle en el docstring del script.
  - Usa el stem, no la mezcla (`--mezcla`): el Demucs de la app no es determinista y la misma
    configuración da tabs distintas en cada corrida. El stem sí es determinista.
  - Métricas: `coinciden`, `faltan`, `sobran` (por tiempo real de cada nota) y `rejilla` (si cada nota
    cae en su hueco del compás: `deriva` y `misma_posicion_pct`). `faltan_stem_mudo`: cuántas `faltan`
    caen donde el stem calla (< -20 dB); no son fallos de la app. `faltan` las sigue incluyendo.
  - The Strokes (segunda canción): el mismo comando con
    `"projects/The Strokes - The Adults Are Talking (Official Audio) (Bajo)/stems/bass.mp3"`,
    `"mediciones/otras_notas_The Strokes/referencia.json"` y `--excluir Strokes`.
  - Metric - Black Sheep (tercera canción, muchas notas seguidas de silencio de corchea): el mismo
    comando con `"projects/Metric - Black Sheep (bass tab) (Bajo)/stems/bass.mp3"`,
    `"mediciones/Metric_Black Sheep/referencia.json"` y `--excluir Metric`. Su referencia lleva
    correcciones a mano sobre la lectura del PDF (`mediciones/Metric_Black Sheep/corregir_referencia.py`).
  - Con tres canciones: una regla nueva se elige con dos y se valida en la tercera sin reajustarla.
- Leer una tab oficial de Ultimate Guitar (PDF) a `referencia.json` (unos 10 s, sin nada a mano):
  `.venv/Scripts/python.exe herramientas/leer_tab_ug.py <tab.pdf> <salida.json>`. Lo que no sabe leer
  sale en "avisos". Usa el banco de plantillas `herramientas/ug_plantillas.npz`. Reemplaza a
  `mediciones/validacion_Odisseo/lectura_pdf/` (etiquetas y compases a mano, solo para Odisseo).
- `herramientas/medir_tab_referencia.py` reutiliza `corridas.json` y los parámetros de `project.json`
  guardados: no sirve para evaluar cambios, solo para el informe que lo generó.

## Gotchas

- El puntaje de `selfimprove.py` no es verdad de terreno. Sirve para comparar intentos de la misma
  canción, no para decir que la tab es correcta.
- El puntaje solo ve altura y tiempo de cada nota. No ve cuerda ni traste (por eso `legato_ratio` no se
  busca), ni si la rejilla se corre, ni las notas que se pierden al compartir hueco (premia el medio
  tempo si la rejilla es exacta: ver 002 y 003 en `mediciones/bucle/registro.md`).
- El tempo de la rejilla se fija una vez por canción (`pipeline.tempo_peaks` sobre los ataques) y no
  en cada intento: recalcularlo por intento hacía saltar el tempo con los parámetros (una canción
  puede encajar casi igual en dos tempos cercanos). Historia en `mediciones/bucle/registro.md` (002-004).
- La altura de la tab de Odisseo no es fiable en varios tramos (ver `mediciones/validacion_Odisseo/informe.md`).
  Las métricas fiables son las de ritmo: `faltan` y `sobran`.
- Nada específico de una canción en el código: ni constantes elegidas mirando una tab, ni casos
  especiales por título, tempo o compás. La tab de referencia solo mide; nunca decide un valor.
- Umbrales nuevos se fijan en una canción y se validan en otra sin volver a ajustarlos. No ajustar un
  umbral mirando los datos de Odisseo y validarlo en Odisseo.
- `projects/`, `*.wav` y `learned_params.json` son datos locales (gitignored). No editarlos.
- Las herramientas de `herramientas/` solo miden. Los cambios de comportamiento van en `pipeline.py`.
- Formato de las tabs (PDF y texto): copiar a Ultimate Guitar, no inventar notación. El PDF lleva el
  ritmo como las tabs oficiales (Guitar Pro); el texto, solo cifras, como las tabs de texto de UG.
- Odisseo ya no sirve para validar un umbral de slides (sus tramos de f0 se miraron el 2026-11-23).
- Hammer-on / pull-off apagados (`pipeline.MARCAR_LIGADOS = False`, y el mismo interruptor en
  `static/tabcore.js`): las h/p estimadas eran casi todas falsas. No volver a encenderlos sin un
  detector validado en las tres canciones.

## Bucle de mejora

Protocolo en `LOOP.md`. Estado y resultados en `mediciones/bucle/registro.md`; dónde quedamos y el
siguiente paso, al final de ese archivo ("Estado al cierre de la sesión"). Pendientes largos en
`MEJORAS_FUTURAS.md`.
