# Bass Tab Local

App que transcribe el bajo de una canción a tablatura. Código principal: `pipeline.py` (transcripción),
`selfimprove.py` (auto-mejora por síntesis), `app.py` (FastAPI). Detalle en `README.md`.

## Comandos

- Tests (unos 45 s, 76 tests; `tests/test_determinismo.py` tarda unos 30 s): `.venv/Scripts/python.exe -m pytest tests -q`
  - pytest no está en `requirements.txt`: `.venv/Scripts/python.exe -m pip install pytest`
- Evaluar a ciegas contra la tab oficial de Odisseo (unos 3 min, solo mide, no cambia nada):
  ```
  .venv/Scripts/python.exe herramientas/evaluar_a_ciegas.py "projects/Odisseo NO (video con letra) (Bajo)/stems/bass.mp3" datos/validacion_Odisseo/referencia.json <salida.json> --excluir Odisseo
  ```
  Corre la app de cero sobre el stem de n8n, como con una canción nueva. `--bateria <drums.mp3>` le da
  además el stem de batería, como el flujo n8n (tempo por tramos con sus golpes). La referencia solo se usa
  después, para medir. Detalle en el docstring del script.
  - Usa el stem, no la mezcla (`--mezcla`): el Demucs de la app no es determinista y la misma
    configuración da tabs distintas en cada corrida. El stem es determinista también entre procesos
    con distinta `PYTHONHASHSEED` desde el 2026-11-28 (`selfimprove._moda`; lo vigila
    `tests/test_determinismo.py`), siempre que `learned_params.json` sea el mismo: cada corrida lo amplía.
- Perfilar (tiempo, memoria y salida comparable entre versiones; solo mide):
  `PYTHONHASHSEED=0 .venv/Scripts/python.exe herramientas/perfilar.py <carpeta con pipeline.py> <stem> <salida> --excluir TEXTO --bateria <drums.mp3> --learned learned_params.json [--sin-perfil]`,
  y la tabla con `herramientas/perfil_tabla.py <salida>/perfil.pstats`. Comparar versiones con
  `resultado.json` (byte a byte). Resultados del 2026-11-28 en `mediciones/bucle/registro.md` ("Rendimiento").
  - Métricas: `coinciden`, `faltan`, `sobran` (por tiempo real de cada nota) y `rejilla` (si cada nota
    cae en su hueco del compás: `deriva` y `misma_posicion_pct`). `faltan_stem_mudo`: cuántas `faltan`
    caen donde el stem calla (< -20 dB); no son fallos de la app. `faltan` las sigue incluyendo.
  - The Strokes (segunda canción): el mismo comando con
    `"projects/The Strokes - The Adults Are Talking (Official Audio) (Bajo)/stems/bass.mp3"`,
    `"datos/otras_notas_The Strokes/referencia.json"` y `--excluir Strokes`.
  - Metric - Black Sheep (tercera canción, muchas notas seguidas de silencio de corchea): el mismo
    comando con `"projects/Metric - Black Sheep (bass tab) (Bajo)/stems/bass.mp3"`,
    `"datos/Metric_Black Sheep/referencia.json"` y `--excluir Metric`. Su referencia lleva
    correcciones a mano sobre la lectura del PDF (`datos/Metric_Black Sheep/corregir_referencia.py`).
  - Con tres canciones: una regla nueva se elige con dos y se valida en la tercera sin reajustarla.
- Leer una tab oficial de Ultimate Guitar (PDF) a `referencia.json` (unos 10 s, sin nada a mano):
  `.venv/Scripts/python.exe herramientas/leer_tab_ug.py <tab.pdf> <salida.json>`. Lo que no sabe leer
  sale en "avisos". Usa el banco de plantillas `herramientas/ug_plantillas.npz`. Reemplaza a
  `datos/validacion_Odisseo/lectura_pdf/` (etiquetas y compases a mano, solo para Odisseo).
- Conjunto de datos (notas de la app etiquetadas con la tab oficial; solo mide): leer la tab con
  `leer_tab_ug.py` guardando lo que imprime (`lectura.txt`), `herramientas/preparar_referencia.py`
  (marca compases mal leídos; `--silencio COMPAS=N` para silencios largos a mitad de canción, N leído en
  el PDF), y `herramientas/construir_dataset.py` `corridas` (Basic Pitch 1.0x/0.8x/0.5x, unos 2 min) y
  `construir` (unos 50 s). Comandos, columnas y umbrales en `mediciones/dataset/informe.md`.
  Las tabs nuevas están en `tabs oficiales/` (gitignored). Las canciones de prueba final están en
  `mediciones/dataset/separacion.md` (y su lectura en `datos/dataset/prueba/`): nunca alinearlas,
  entrenar ni ajustar umbrales con ellas hasta la evaluación final.
- Verificar la lectura de una tab compás a compás contra el audio (solo mide, unos segundos):
  `.venv/Scripts/python.exe herramientas/verificar_lectura.py datos/dataset/<clave> --salida mediciones/dataset/<clave>` (lee `notas.csv`,
  escribe `lectura_por_compas.csv`). Nunca sobre las canciones de prueba final antes de la evaluación.
- Dónde se pierde cada `faltan` (solo mide, unos 70 s por canción; la tab final sale igual que con
  `evaluar_a_ciegas.py`): `PYTHONHASHSEED=0 .venv/Scripts/python.exe herramientas/rastrear_faltan.py <stem>
  <referencia.json> --excluir TEXTO --bateria <drums.mp3> --learned ../learned_params_congelado_2026-11-28.json
  --agregado mediciones/faltan/<Cancion>.json --detalle datos/faltan/<Cancion>.json`.
- Filtro de notas aprendido (005 y 006, abandonado; solo para repetir la evaluación):
  `.venv/Scripts/python.exe herramientas/entrenar_filtro.py evaluar [--umbral f1|exhaustividad] [--amplitud absoluta|relativa] --salida mediciones/filtro/<NNN>_evaluacion.json`.
- `learned_params.json` congelado para comparaciones: `../learned_params_congelado_2026-11-28.json`
  (fuera del repo, 26 entradas).
- Barras de compás de la app frente a la tab alineada (solo mide):
  `.venv/Scripts/python.exe herramientas/medir_compases.py <project.json o salida de evaluar_a_ciegas> mediciones/dataset/<clave>/calidad.json`.
  Línea base del 2026-11-25 en `mediciones/bucle/registro.md` ("Compases").
- `herramientas/medir_tab_referencia.py` reutiliza `corridas.json` y los parámetros de `project.json`
  guardados: no sirve para evaluar cambios, solo para el informe que lo generó.

## Gotchas

- El puntaje de `selfimprove.py` no es verdad de terreno. Sirve para comparar intentos de la misma
  canción, no para decir que la tab es correcta.
- El puntaje solo ve altura y tiempo de cada nota. No ve cuerda ni traste (por eso `legato_ratio` no se
  busca), ni si la rejilla se corre, ni las notas que se pierden al compartir hueco (premia el medio
  tempo si la rejilla es exacta: ver 002 y 003 en `mediciones/bucle/registro.md`).
- El tempo de la rejilla se fija una vez por canción (`pipeline.grid_candidates`: pulso en 40-260 bpm
  sobre corcheas, afinado con `tempo_peaks`) y no en cada intento: recalcularlo por intento hacía saltar
  el tempo con los parámetros. Historia en `mediciones/bucle/registro.md` (002-004 y "Compases: pulso y
  primer tiempo"). La auto-mejora ya no prueba doble/medio tempo: su puntaje elegía mal la octava.
- El compás 1 empieza en un primer tiempo estimado (`pipeline.downbeat_offset`, cambios de nota del
  bajo; con batería, solo en la paridad de corcheas que marca la batería), no en la primera nota.
- Tempo por tramos: el resultado puede llevar `barras` (instante real de cada barra). Para pasar de
  instante a hueco usar `pipeline.grid_pos` / `grid_time` (JS: `TabCore.gridPos` / `gridTime`), no
  `t0 + h*step`: con barras, `step` es solo la media.
- La altura de la tab de Odisseo no es fiable en varios tramos (ver `mediciones/validacion_Odisseo/informe.md`).
  Las métricas fiables son las de ritmo: `faltan` y `sobran`.
- Nada específico de una canción en el código: ni constantes elegidas mirando una tab, ni casos
  especiales por título, tempo o compás. La tab de referencia solo mide; nunca decide un valor.
- Excepción aprobada por el usuario (2026-11-28): un modelo entrenado con las etiquetas que salen de las
  tabs (`datos/dataset/*/notas.csv`) puede decidir en la app solo si cumple todas estas condiciones:
  1. Se evalúa dejando una canción fuera: el modelo que se mide en una canción se entrenó sin ninguna nota
     de ella, y cualquier umbral, rasgo o ajuste se eligió sin ella. Las cifras que cuentan son esas.
  2. Nunca usa las canciones de prueba final (`mediciones/dataset/separacion.md`): ni para entrenar, ni
     para elegir rasgos, umbrales o parámetros, ni para mirar resultados antes de la evaluación final.
  3. No contiene nada específico de una canción: ni título, ni tempo, compás o posición en la canción, ni
     nada calculado con la alineación a la tab (`tab_*`, `pos_rejilla`, `dt_ms`, `sobra_tipo`). Solo
     rasgos que la app tiene sin la tab.
  4. Solo aprende de filas que entran; para la altura, solo de filas con altura fiable.
  5. Las cifras dejando una canción fuera validan el procedimiento; el modelo de la app se entrena con
     todas las de entrenamiento siguiendo exactamente ese procedimiento.
  6. Cada vez que cambien los datos, los rasgos o el modelo, se repite la evaluación completa antes de
     usarlo.
  Los pesos del modelo entrenado sí van al repositorio, siempre con un archivo al lado que diga con qué
  canciones se entrenó, el commit del código, la fecha y las cifras de su evaluación dejando una fuera.
  Fuera de esa excepción la regla sigue igual: ninguna constante se fija a mano mirando una tab.
- Umbrales nuevos se fijan en una canción y se validan en otra sin volver a ajustarlos. No ajustar un
  umbral mirando los datos de Odisseo y validarlo en Odisseo.
- `projects/`, `*.wav` y `learned_params.json` son datos locales (gitignored). No editarlos.
- `datos/` (gitignored, 2026-11-28): todo lo que lleva notas de una tab comercial o de la app sobre audio
  comercial (referencias, `lectura.txt`, `notas.csv`, `corridas.json`, salidas de `evaluar_a_ciegas.py`,
  etiquetas a mano). Misma estructura que `mediciones/`. En el repo solo código e informes agregados
  (`calidad.json`, `lectura_por_compas.csv`, `salida.txt`, `.md`). Salidas nuevas con notas, a `datos/`.
- `datos/` NO tiene copia de seguridad: es la única copia de las referencias, `notas.csv`, corridas y
  salidas con notas. Ningún agente puede borrarla, moverla ni renombrarla, ni ejecutar `git clean` con
  `-x` o `-X` (borraría lo ignorado). Si hace falta cambiar algo dentro, se copia y se pregunta antes.
- Las herramientas de `herramientas/` solo miden. Los cambios de comportamiento van en `pipeline.py`.
- Formato de las tabs (PDF y texto): copiar a Ultimate Guitar, no inventar notación. El PDF lleva el
  ritmo como las tabs oficiales (Guitar Pro); el texto, solo cifras, como las tabs de texto de UG.
- Odisseo ya no sirve para validar un umbral de slides (sus tramos de f0 se miraron el 2026-11-23).
- `leer_tab_ug.py`: que un compás sume 8 corcheas no garantiza que esté bien leído (85 compases de I Am
  the Highway sumaban 8 con un error). Al cambiar el lector, comparar compás a compás con la versión
  anterior (no solo los avisos) y mirar a ojo los que cambian.
- Hammer-on / pull-off apagados (`pipeline.MARCAR_LIGADOS = False`, y el mismo interruptor en
  `static/tabcore.js`): las h/p estimadas eran casi todas falsas. No volver a encenderlos sin un
  detector validado en las tres canciones.

## Bucle de mejora

Protocolo en `LOOP.md`. Estado y resultados en `mediciones/bucle/registro.md`; dónde quedamos y el
siguiente paso, al final de ese archivo ("Estado al cierre de la sesión"). Pendientes largos en
`MEJORAS_FUTURAS.md`.
