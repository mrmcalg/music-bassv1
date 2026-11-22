# Bass Tab Local

App que transcribe el bajo de una canción a tablatura. Código principal: `pipeline.py` (transcripción),
`selfimprove.py` (auto-mejora por síntesis), `app.py` (FastAPI). Detalle en `README.md`.

## Comandos

- Tests (unos 5 s, 25 tests): `.venv/Scripts/python.exe -m pytest tests -q`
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
    cae en su hueco del compás: `deriva` y `misma_posicion_pct`).
- `herramientas/medir_tab_referencia.py` reutiliza `corridas.json` y los parámetros de `project.json`
  guardados: no sirve para evaluar cambios, solo para el informe que lo generó.

## Gotchas

- El puntaje de `selfimprove.py` no es verdad de terreno. Sirve para comparar intentos de la misma
  canción, no para decir que la tab es correcta.
- El puntaje solo ve altura y tiempo de cada nota. No ve cuerda ni traste (por eso `legato_ratio` no se
  busca), ni si la rejilla se corre, ni las notas que se pierden al compartir hueco (premia el medio
  tempo si la rejilla es exacta: ver 002 y 003 en `mediciones/bucle/registro.md`).
- Problema abierto: el tempo de `beat_track` tiene un error de ~1 % y la rejilla es de paso fijo, así
  que la tab se corre a lo largo de la canción (Odisseo: `deriva` 17 semicorcheas). Intentos y
  aprendizajes en `mediciones/bucle/registro.md` (002, 003).
- La altura de la tab de Odisseo no es fiable en varios tramos (ver `mediciones/validacion_Odisseo/informe.md`).
  Las métricas fiables son las de ritmo: `faltan` y `sobran`.
- Nada específico de una canción en el código: ni constantes elegidas mirando una tab, ni casos
  especiales por título, tempo o compás. La tab de referencia solo mide; nunca decide un valor.
- Umbrales nuevos se fijan en una canción y se validan en otra sin volver a ajustarlos. No ajustar un
  umbral mirando los datos de Odisseo y validarlo en Odisseo.
- `projects/`, `*.wav` y `learned_params.json` son datos locales (gitignored). No editarlos.
- Las herramientas de `herramientas/` solo miden. Los cambios de comportamiento van en `pipeline.py`.

## Bucle de mejora

Protocolo en `LOOP.md`. Estado y resultados en `mediciones/bucle/registro.md`.
