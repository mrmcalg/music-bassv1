# Registro del bucle de mejora

Protocolo: `../../LOOP.md`. Medición: `herramientas/evaluar_a_ciegas.py` sobre el stem de n8n de Odisseo,
con `--excluir Odisseo` (ver `CLAUDE.md`).

| iter | fecha | modo de fallo | notas | coinciden | otra octava | otra nota | faltan | sobran | resultado |
|---|---|---|---|---|---|---|---|---|---|
| 000 | 2026-11-21 | línea base | 936 | 481 | 97 | 217 | 101 | 122 | base |
| 001 | 2026-11-21 | constantes fijas para todas las canciones | 912 | 481 | 96 | 214 | 105 | 105 | conservado |
| 002 | 2026-11-21 | rejilla corrida (tempo 0.9 % alto) | 852 | 463 | 91 | 202 | 140 | 79 | descartado |
| 003 | 2026-11-21 | medio tempo pierde notas | 921 | 461 | 115 | 220 | 100 | 108 | descartado |
| 004 | 2026-11-21 | tempo recalculado en cada intento | 913 | 484 | 96 | 217 | 99 | 98 | conservado |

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

### Investigación de 003 (2026-11-21)

- Causa: el afinado del tempo se recalculaba en cada intento con las notas de ese intento, y Odisseo
  encaja casi igual en dos tempos (160.0 y ~160.65; el evaluador ve el mismo segundo pico en todas las
  corridas). En 16 de 17 intentos salió 160.0; solo con `clean` suave salió 160.7 (`deriva` 7). Con esa
  rejilla `onset_f1` bajó (0.8186 -> 0.8029), suave puntuó 0.8121 < normal 0.8137 y ganó normal, que
  corrige más octavas en la auditoría (26 vs 11): `otra_octava` 99 -> 119.
- Prueba: con el tempo fijado a 160.0, suave puntúa 0.8155 > normal 0.8137 (`coinciden` 493). Con 160.0
  los dos puntúan más que con 160.7: el puntaje sí distingue el tempo bueno.
- Scripts de diagnóstico fuera del repo (scratchpad de la sesión).

### 004: un tempo por canción, elegido por el puntaje entre los dos mejores picos (2026-11-21)

- Hipótesis: si la rejilla se calcula una vez por canción (no por intento) y el puntaje elige entre los
  dos mejores picos de tempo, el tempo deja de saltar con los parámetros y la búsqueda elige `clean`
  por su mérito. Se mantiene la regla de 003 contra el medio tempo.
- Criterio (el de 003, fijado antes de medir): `deriva` entre -2 y 2, `misma_posicion_pct` >= 50,
  `coinciden` >= 481 y `faltan + sobran` <= 210.
- Resultado (`004.json`): cumple. `deriva` 0, `misma_posicion_pct` 87.6, `coinciden` 484,
  `faltan + sobran` 197 (99 + 98). Conservado.
  - Tempos candidatos de la rejilla: 160.0 y 160.68; el puntaje se quedó con 160.0. El medio tempo se
    descartó por la regla de 003. 3 notas perdidas por choque de huecos.
  - La búsqueda volvió a elegir `clean` suave, `merge_window` 0.06 y `consensus_tol` 0.05 (como 001),
    ahora con `simul_min_rel` 0.7. `otra_octava` 96, igual que 001.
  - App: 107 s.
- 32 tests pasan.

## Segunda canción: The Strokes (2026-11-21)

- Referencia nueva: `../otras_notas_The Strokes/referencia.json`, leída del PDF oficial con
  `herramientas/leer_tab_ug.py` (197 compases, 1106 ataques, 25 posiciones con dobles cuerdas, 40 slides).
  El silencio de 2 compases del inicio cuenta como 1: la numeración queda corrida en 1 (la alineación lo
  absorbe). Comprobado contra el informe: intro en la cuerda D (F2 G2 A#2 C3), verso en la A (F2 D2 E2).
- El lector, con el PDF de Odisseo, da los mismos 1024 ataques que la referencia revisada a ojo
  (`tests/test_leer_tab_ug.py`).
- Línea base de The Strokes con el código de 004 (`../ciegas/strokes_stem.json`, `--excluir Strokes`):

| canción | notas | coinciden | otra octava | otra nota | faltan | sobran | deriva | misma posición |
|---|---|---|---|---|---|---|---|---|
| The Strokes | 1074 | 884 | 0 | 30 | 192 | 160 | 0 | 90.8 % |

  - `sobran` 160: nota partida en una ligadura 65, fuera de la rejilla 45, ligadura otra altura 23,
    ataque doble 23, silencio 4. `faltan` 192, todas corcheas.
  - Las iteraciones siguientes deben medir las dos canciones.

---

# Estado al cierre de la sesión (2026-11-21) (superado: ver el último al final del archivo)

Hecho (todo con criterio fijado antes de medir y evaluación a ciegas):
- Evaluación a ciegas (`herramientas/evaluar_a_ciegas.py`): la app corre de cero, sin la canción en
  `learned_params`, y solo después se mide contra la tab oficial. Métrica `rejilla` (deriva y % de notas
  en su hueco del compás).
- 001: la auto-mejora busca también `consensus_tol`, `consensus_votes`, `merge_window`, `simul_min_rel`;
  `legato_ratio` sale (el puntaje no lo ve). `prior_params`: un voto por canción.
- 002 y 003 (afinado del tempo) descartados; la investigación de 003 mostró que el tempo se recalculaba
  en cada intento. 004 conservado: un tempo por canción, el puntaje elige entre los dos mejores picos,
  regla contra el medio tempo. Odisseo: deriva 17 -> 0, `coinciden` 481 -> 484, `faltan + sobran` 210 -> 197.
- Lector de tabs oficiales de Ultimate Guitar (`herramientas/leer_tab_ug.py`), sin nada a mano. Odisseo:
  1024/1024 ataques iguales a la referencia revisada. The Strokes: referencia completa nueva (segunda
  canción del evaluador).
- Aviso en el formulario de n8n (solo probado en grabaciones de estudio en 4/4 y tempo estable; hay que
  reimportar el JSON en n8n para verlo). Pendientes largos en `../../MEJORAS_FUTURAS.md`.

Líneas base actuales (código de 004, stem de n8n, `--excluir` la canción):

| canción | coinciden | otra octava | otra nota | faltan | sobran | deriva | misma posición |
|---|---|---|---|---|---|---|---|
| Odisseo (`004.json`) | 484 | 96 | 217 | 99 | 98 | 0 | 87.6 % |
| The Strokes (`../ciegas/strokes_stem.json`) | 884 | 0 | 30 | 192 | 160 | 0 | 90.8 % |

Donde quedamos / siguiente paso:
1. Toda iteración nueva se mide en las dos canciones; se conserva solo si no empeora ninguna.
2. Candidato con más peso en The Strokes: 65 `sobran` son notas partidas dentro de una ligadura (la
   negra partida ya conocida; la regla del umbral de ataque no generalizó a Odisseo).
3. Evaluador: comparar también la segunda voz (dobles cuerdas, The Strokes c.172-198) y la digitación
   (cuerda/traste; las dos referencias la traen).
4. Hammer-on / pull-off: el lector ya los lee. Corrección (2026-11-22): la tab de The Strokes sí trae
   3 hammer-on y 1 pull-off (y 40 slides); Odisseo, ninguno. Son pocos para medir. El usuario decidió
   no darles prioridad (se usan poco en bajo).

# Sesión 2026-11-22

## Diagnóstico de `faltan` en The Strokes (sin cambios de código)

Clasificación de las 192 `faltan` de `../ciegas/strokes_stem.json` (scripts en el scratchpad de la sesión):
- 83 en el final (c.181-197, desde ~263 s): el stem de bajo casi no suena ahí (graves 49 dB por debajo
  del resto, en todos los stems). La tab oficial sigue; el audio no. No es un error de la app: conviene
  que el evaluador las separe o corte la referencia donde el stem calla.
- 74 repeticiones de la misma nota fundidas en una nota larga (en Odisseo, 38: también la primera causa).
  De esas 74: 21 no las ve ninguna corrida de Basic Pitch, 26 solo una (el consenso pide 2) y 27 dos o
  más. Con el consenso que eligió la auto-mejora (`consensus_tol` 0.11) llegan 33 y se pierden después:
  4 por `min_len` (duran 0.058-0.075 s), 5 en la auditoría (2 por la regla de duplicadas) y 24 al
  ajustar a la rejilla (`quantize`). Esto último está sin confirmar: el script buscaba el ataque con
  tolerancia de 0.11 s, que puede tomar la nota vecina. Siguiente paso posible para el bucle.
- 23 sin nada sonando en la app, 7 dentro de una nota larga de otra altura, 5 segunda voz de doble cuerda.

## Ritmo de la tab, parte 1: duraciones y silencios (2026-11-22)

Para dibujar figuras y silencios como Ultimate Guitar (partes siguientes: PDF con plicas, barras,
silencios y tempo; línea de ritmo en el texto; slides cuando se detecten).
- `pipeline.build_rhythm` / `rhythm_from_tab`: por compás, [inicio, duración, nota|liga|silencio] en
  semicorcheas. El fin real de cada nota se redondea al hueco más cercano y se corta en el ataque
  siguiente. Sin umbrales nuevos. Una nota editada en la web (sin tiempo real) dura hasta la siguiente.
- `pipeline.split_figures`: escribe una duración en figuras habituales de 4/4, ligadas si hace falta.
- Medido contra las tabs oficiales (notas que coinciden en tiempo y altura):

| canción | fin real redondeado | hasta la nota siguiente |
|---|---|---|
| The Strokes (`strokes_stem.json`, hasta 263 s) | 624/893 (69.9 %) | 594/893 (66.5 %) |
| Odisseo (`004.json`, referencia releída con `leer_tab_ug.py`) | 276/425 (64.9 %) | 246/425 (57.9 %) |

  - Casi todos los errores son de ±1 semicorchea. La app tiende a quedarse corta en 1 (The Strokes: 127
    de -1 contra 20 de +1; Odisseo: 59 contra 36). Corregir ese sesgo sería un umbral nuevo: fijarlo en
    una canción y validarlo en la otra.
- 46 tests pasan (`tests/test_ritmo.py`, 13 nuevos).

## Ritmo de la tab, parte 2: PDF (2026-11-22)

- `render_pdf` dibuja debajo de la tab el ritmo de cada nota: plicas (corta para la blanca, ninguna para
  la redonda), barras que unen corcheas y semicorcheas del mismo tiempo, banderas y puntillos. Dentro
  de la tab: silencios, ligaduras sobre la cuerda y ♩ = tempo sobre el primer compás. Trazos propios,
  sin fuente musical (Bravura es `.otf` con contornos CFF y reportlab no la carga).
- Espaciado nuevo (`layout_rows`): cada hueco mide lo que necesita su cifra y la fila se estira al
  ancho. Ya no se encima "10" con la cifra de al lado; el número de compases por fila varía.
- Las duraciones salen de `times`/`t0`/`step`. `app.py` los pasa en las tres llamadas, y la web los
  manda a `/api/pdf`. Sin ellos (tab vieja), cada nota dura hasta la siguiente.
- Revisado a ojo con las tabs de `strokes_stem.json` y `004.json`. En Odisseo salen muchos silencios
  de semicorchea: la app corta las notas antes de tiempo (ver el sesgo de -1 de la parte 1).
- 55 tests pasan (`tests/test_pdf_ritmo.py`, 9 nuevos).

## Ritmo de la tab, parte 3: texto (2026-11-22), deshecha

- Se probó una línea de ritmo con letras en español (r b n c s) bajo la tab de texto. El usuario la
  descartó: Ultimate Guitar no usa esas letras, y sus tabs de texto no traen ritmo. Decisión: la tab
  de texto queda como en UG (solo cifras); el ritmo va solo en el PDF. Código y tests quitados.
- Siguiente en esta línea de trabajo: slides (40 en la tab de The Strokes; la app aún no los detecta).

## Slides (2026-11-23): lector corregido, detector sin validar

Lector de tabs (`herramientas/leer_tab_ug.py`, solo mide):
- Perdía slides. (1) El cruce de la raya con la línea caía sobre una barra de compás tapada: límite 12
  -> 16 columnas. (2) Las rayas largas tienen más columnas por fila: el ancho admitido crece con la
  distancia entre notas (`max(9, 3 + distancia/8)`). (3) Una raya recta manda sobre un arco leído
  como h/p. (4) Nuevo `_raya_al_final`: un slide que cruza el salto de renglón ("10\" ... "\3")
  marca la primera nota de esa cuerda en el renglón siguiente.
- The Strokes: 40 -> 54 slides. Los 2 "hammer-on" corregidos eran slides; quedan 1 hammer-on y 1
  pull-off en las dobles cuerdas del final (c.172+), probablemente también slides mal leídos. La tab
  de The Strokes no tiene h/p de verdad (corrige la nota del 2026-11-21). `referencia.json`
  regenerada: solo cambia `tecnica`.
- Odisseo: 0 slides y 1024 ataques, como antes; `tests/test_leer_tab_ug.py` pasa.

Cómo suena un slide (The Strokes): la f0 se desliza 0.1-0.3 s antes de la nota de llegada, pasando
por los semitonos intermedios. La app ahí mete notas intermedias falsas (43 -> 45 -> 48).

Detectores probados (scripts en el scratchpad de la sesión), contra los 49 slides antes de 263 s:
- Tramas de f0 entre las dos notas de la app: no separa (umbral 5: 29/46 slides, 26/57 falsos;
  los falsos son sobre todo las notas intermedias falsas dentro del mismo slide).
- Tramos de f0 continuos (pasos <= 0.5 semitono por trama, >= 2 semitonos): 37 tramos, 26 con
  slide (70 %), 26/49 slides hallados. Se escapan los rápidos (41 -> 38 en 2-3 tramas).
- Odisseo (tab sin slides): 37 tramos, todos falsas alarmas tal cual. Casi todos miden 2.0-2.6
  semitonos; los slides de The Strokes, casi todos más. Un mínimo de ~2.6 dejaría ~7 en Odisseo,
  PERO ese valor ya se vio con los datos de Odisseo: Odisseo no sirve para validarlo. Hace falta
  una tercera canción con tab oficial de UG (mejor si tiene slides) y su stem.
- Sin cambios en `pipeline.py` por los slides.

# Estado al cierre de la sesión (2026-11-23)

Hecho en 2026-11-22/23 (detalle en las secciones de arriba):
- PDF con ritmo como las tabs oficiales de UG: plicas, barras, banderas, puntillos, silencios,
  ligaduras y ♩ = tempo, con espaciado sin cifras encimadas. La tab de texto queda sin ritmo, como UG.
- Lector de tabs: slides corregidos (The Strokes 40 -> 54). La tab de The Strokes no tiene h/p reales.
- Diagnóstico de `faltan` en The Strokes y de cómo suena un slide. Sin cambios en `pipeline.py` por
  ninguno de los dos.

Líneas base sin cambios (la transcripción no se tocó): las de la tabla del cierre del 2026-11-21.

Siguiente, en este orden (acordado con el usuario):
1. Evaluador: separar las `faltan` donde el stem calla (final de The Strokes, desde ~263 s: 83 de 192).
   Solo medición.
2. Iteración 005: notas repetidas que la app junta en una sola (primera causa real de `faltan`: 74 en
   The Strokes, 38 en Odisseo). Primero confirmar dónde se pierden las 24 que caen en `quantize`.
3. Slides: bloqueado hasta tener una tercera canción con tab oficial de UG (PDF) y stem.
4. Después: sesgo de -1 semicorchea en las duraciones, notas partidas (65 `sobran` en The Strokes),
   segunda voz y digitación en el evaluador, "h"/"p" que toca la barra en el PDF.
