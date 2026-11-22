# Registro del bucle de mejora

Protocolo: `../../LOOP.md`. Medición: `herramientas/evaluar_a_ciegas.py` sobre el stem de n8n de Odisseo,
con `--excluir Odisseo` (ver `CLAUDE.md`).

| iter | fecha | modo de fallo | notas | coinciden | otra octava | otra nota | faltan | sobran | resultado |
|---|---|---|---|---|---|---|---|---|---|
| 000 | 2026-11-21 | línea base | 936 | 481 | 97 | 217 | 101 | 122 | base |
| 001 | 2026-11-21 | constantes fijas para todas las canciones | 912 | 481 | 96 | 214 | 105 | 105 | conservado |
| 002 | 2026-11-21 | rejilla corrida (tempo 0.9 % alto) | 852 | 463 | 91 | 202 | 140 | 79 | descartado |
| 003 | 2026-11-21 | medio tempo pierde notas | 921 | 461 | 115 | 220 | 100 | 108 | descartado |

## Línea base (000)

- Salida: `../ciegas/odisseo_stem_historial.json`. La corrida es determinista: repetida, da la misma tab.
- Incluye el arreglo de `prior_params` (un voto por canción). Partida: `clean` agresiva, `min_len` 0.06.
  La auto-mejora eligió `clean` suave, `min_len` 0.08 (puntaje 0.8149).
- `sobran` 122: fuera de la rejilla 61, ataque doble 46, ligadura otra altura 12, silencio 2,
  nota partida 1.
- `faltan` 101: corchea 64, semicorchea 37.
- 24 tests pasan.

## Iteraciones

### 001: la auto-mejora busca también constantes del consenso y de voces (2026-11-21)

- Hipótesis: `CONSENSUS_TOL`, `CONSENSUS_MIN_VOTES`, `SIMUL_MIN_REL` y `merge_window` están fijas para
  todas las canciones. Si la auto-mejora las elige por canción con su puntaje (sin tab de referencia),
  la tab debería acercarse más al audio. `legato_ratio` sale de la búsqueda: solo cambia la cuerda y
  el traste, nunca la altura ni el tiempo, y el puntaje no lo ve.
- Valores de búsqueda: los actuales y uno a cada lado. No salen de los datos de Odisseo.
- Criterio de refactor: con la auto-mejora apagada, la tab es idéntica a la de antes del cambio.
- Criterio de éxito (fijado antes de medir): `coinciden` >= 481 y `faltan + sobran` <= 223.
- Refactor: con la auto-mejora apagada, la tab es idéntica a la de antes del cambio (comprobado).
- Resultado: `coinciden` 481, `faltan + sobran` 210 (105 + 105). Cumple: conservado. Salida `001.json`.
  - La auto-mejora eligió `consensus_tol` 0.05 y `merge_window` 0.06; dejó `consensus_votes` 2 y
    `simul_min_rel` 0.5. Puntaje 0.8149 -> 0.8224: el puntaje y la referencia vuelven a coincidir.
  - Bajan los `sobran` por ataque doble (46 -> 32) y fuera de la rejilla (61 -> 60). Suben un poco
    los `faltan` (101 -> 105).
  - La alineación del evaluador se movió: compás 1 en 0.315 -> 0.360 s. Cada tab se mide en su mejor
    alineación; parte de la diferencia puede venir de ahí.
  - La app tarda 174 s en vez de 126 s (máximo 18 intentos en vez de 14).
- 25 tests pasan.

### 002: tempo de la rejilla afinado con las notas (2026-11-21)

- Nueva métrica del evaluador, `rejilla` (`desfase_rejilla`): hueco de la tab menos hueco de la
  referencia, en semicorcheas, para cada nota que coincide en tiempo real. En 001: `deriva` 17
  (por tramo 3, 6, 9, 12, 16, 20) y `misma_posicion_pct` 7.2. La app estimó 161.5 bpm; la referencia
  encaja en 160.05. La rejilla tiene paso fijo, así que el 0.9 % de error se acumula.
- Hipótesis: `beat_track` da un tempo aproximado. Si se elige, entre los tempos a ±3 % del estimado,
  el que deja los ataques más pegados a la rejilla de semicorcheas (solo con las notas detectadas, sin
  referencia), la deriva desaparece. Con BPM manual no se toca nada.
- Criterio (fijado antes de medir): `deriva` entre -2 y 2, `misma_posicion_pct` >= 50,
  `coinciden` >= 481 y `faltan + sobran` <= 210.
- Resultado (`002.json`): NO cumple. `deriva` 0 y `misma_posicion_pct` 94.6 (cumplen), pero
  `coinciden` 463 y `faltan + sobran` 219 (140 + 79) no cumplen.
  - El afinado da 160.00 bpm, como la referencia. Pero con la rejilla exacta la auto-mejora elige
    medio tempo (80 bpm): las semicorcheas caen en el mismo hueco que su vecina y se pierden
    (`faltan` 101 -> 140). El puntaje sube igual (0.8224 -> 0.8285): el puntaje premia perder notas.
  - Sin auto-mejora (parámetros por defecto): afina a 159.7, `deriva` -4, `misma_posicion_pct` 23.6.
    El afinado reduce la deriva (17 -> -4), pero con más notas falsas es menos preciso.
  - Corrección de la métrica durante la iteración: a medio tempo los huecos se escalan por 2. Un
    primer intento escalaba por el cociente exacto de pasos y daba deriva 0 a 001, lo cual era falso.
- Estado: el código de 002 sigue en el árbol de trabajo, sin commit, pendiente de decisión.
  Decisión: se mantiene y se sigue en 003.

### 003: el tempo ×½ / ×2 no puede perder notas por choque de huecos (2026-11-21)

- Hipótesis: el puntaje premia el medio tempo porque, al caer dos notas en el mismo hueco, se pierde
  una y eso no lo castiga. Regla: un candidato de tempo solo se acepta si no pierde más notas por choque
  de huecos que el tempo base de la misma canción. Compara la canción consigo misma: no hay umbral nuevo.
- Criterio (el de 002, fijado antes de medir): `deriva` entre -2 y 2, `misma_posicion_pct` >= 50,
  `coinciden` >= 481 y `faltan + sobran` <= 210.
- Resultado (`003.json`): NO cumple por `coinciden`. `deriva` 0, `misma_posicion_pct` 87.6 y
  `faltan + sobran` 208 (100 + 108) cumplen; `coinciden` 461 no (otra octava 96 -> 115).
  - La regla funciona: el medio tempo se descartó y la tab queda a 160 bpm (19 notas perdidas por
    choque de huecos, las del tempo base).
  - La auto-mejora eligió `clean` normal y `merge_window` 0.04 (en 001: suave y 0.06), con puntaje
    0.8140 (en 001: 0.8224). La bajada de `coinciden` es de altura (octavas), no de ritmo: viene de
    otro camino de la búsqueda, no de la rejilla. La altura de esta referencia no es del todo fiable
    (ver `CLAUDE.md`), pero el criterio se fijó antes y no se cambia.
- 30 tests pasan. Estado: sin commit, pendiente de decisión.
- Decisión: 002 y 003 descartados, se vuelve a 001. Se deshicieron `refine_tempo`, `grid_losses`,
  `perdidas_rejilla`, la regla del tempo en `selfimprove.py` y `tests/test_tempo.py`. Comprobado: la
  evaluación a ciegas da una tab idéntica a `001.json` y pasan 25 tests. Se conserva la métrica
  `rejilla` del evaluador.
- Queda abierto: la rejilla de 001 se corre (`deriva` 17). Si se retoma, partir de 003: la regla
  funciona; falta entender por qué la búsqueda pasa a `clean` normal y pierde 20 `coinciden` de octava.
