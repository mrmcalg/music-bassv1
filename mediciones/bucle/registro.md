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

Descartado (2026-11-24, confirmado por el usuario): que el audio de YouTube y la tab de UG de The
Strokes estén a destiempo. Lo medido lo respalda: desfase mediano -34/-35/-38 ms y sin deriva entre
c.17 y c.104 (`mediciones/otras_notas_The Strokes/informe.md`, sección 1). Las `faltan` de The
Strokes no vienen de un desfase de la referencia.

## Evaluador: faltan donde el stem calla (2026-11-24)

- Nueva métrica `faltan_stem_mudo` en `herramientas/evaluar_a_ciegas.py`: `faltan` cuyo nivel en el
  stem (RMS máximo en los 0.15 s tras el ataque esperado, relativo al p95 del stem) queda < -20 dB.
  `faltan` no cambia (sigue comparable con corridas anteriores). Solo sin `--mezcla`.
- Umbral fijado en The Strokes y validado sin reajustar en Odisseo. The Strokes: las `faltan` antes de
  263 s están a -6 dB o más (p10); después de 263 s, 81 de 83 quedan < -20 dB. Odisseo: 0 de 105.
- Sobre las corridas guardadas: `strokes_stem.json` 192 faltan = 81 stem mudo + 111 con sonido;
  `odisseo_stem.json` 105 = 0 + 105; `004.json` 99 = 0 + 99.
- `tests/test_stem_mudo.py` (3 tests, audio sintético). 62 tests pasan.

## Notas repetidas fundidas: dónde se pierden (2026-11-24, solo medición, sin cambios de código)

Se reprodujo `build_result` etapa por etapa con los parámetros que eligió la auto-mejora (la tab sale
idéntica a la corrida a ciegas en las dos canciones). Repetición fundida = `faltan` con sonido que cae
dentro de una nota de la tab de la misma altura. Nota buscada en cada etapa con ataque a <= 0.07 s.

| causa | The Strokes (70) | Odisseo (39) |
|---|---|---|
| la ve solo 1 de 3 corridas (el consenso pide 2) | 31 | 15 |
| ninguna corrida de Basic Pitch la ve | 29 | 8 |
| auditoría | 5 | 6 |
| `min_len` | 1 | 5 |
| consenso con 2 corridas (agrupada con otra) | 4 | 1 |
| llega a la rejilla | 0 | 4 |

- `quantize` no pierde ninguna: las 24 del diagnóstico del 2026-11-22 eran un error del script viejo
  (tolerancia de 0.11 s, tomaba la nota vecina). Corregido aquí.
- La causa es la detección: Basic Pitch no separa la repetición, o solo la separa una corrida.
- Dos reglas probadas para recuperarlas (sin cambiar `pipeline.py`), ninguna separa:
  - Rescatar las de 1 voto dentro de una nota de la misma altura con `attack_ratio >= LEGATO_RATIO`
    (umbral ya existente): The Strokes 3 reales / 6 falsas; Odisseo 11 / 3, pero solo 14 de 257
    candidatas pasan. Las reales y las falsas tienen el mismo `attack_ratio` (mediana ~1.0 en las dos).
  - Valle y subida de la envolvente RMS dentro de las notas largas: ~10 falsas por cada real con
    cualquier umbral (The Strokes, subida >= 2: 38 reales / 371 falsas; Odisseo: 67 / 324).
- Umbrales de Basic Pitch (solo medición): el modelo corre una vez por velocidad y los umbrales se
  aplican sobre esa salida; consenso y `build_result` con los parámetros fijos de la corrida a ciegas
  (sin nueva búsqueda). Con 0.5/0.3 (los de fábrica) reproduce la línea base exacta. `faltan` y
  `faltan + sobran` sin las del stem mudo:

| onset / frame | Strokes coinciden | faltan | sobran | f + s | Odisseo coinciden | faltan | sobran | f + s |
|---|---|---|---|---|---|---|---|---|
| 0.5 / 0.3 (base) | 884 | 111 | 160 | 271 | 484 | 99 | 98 | 197 |
| 0.45 / 0.3 | 901 | 88 | 297 | 385 | 479 | 109 | 184 | 293 |
| 0.4 / 0.3 | 884 | 97 | 453 | 550 | 461 | 136 | 282 | 418 |
| 0.3 / 0.3 | 834 | 143 | 658 | 801 | 440 | 172 | 417 | 589 |
| 0.5 / 0.25 | 883 | 103 | 173 | 276 | 487 | 78 | 108 | 186 |
| 0.4 / 0.25 | 887 | 95 | 481 | 576 | 462 | 118 | 311 | 429 |

  - Bajar `onset_thresh` recupera pocas repeticiones y mete muchas notas falsas: peor en las dos.
  - `frame_thresh` 0.25: Odisseo mejora (`f + s` 197 -> 186, `coinciden` +3); The Strokes empeora un
    poco (271 -> 276, `coinciden` -1). No cumple "no empeora ninguna": no se cambia.
- Sin hipótesis viable, la iteración 005 no se hizo.

## Duraciones: sesgo de -1 semicorchea (2026-11-25)

Medición (scripts en el scratchpad de la sesión): duración de cada nota como la escribe `build_rhythm`
frente a la tab oficial, en semicorcheas, en las notas que coinciden en tiempo y altura (The Strokes
hasta 263 s). Oficial = hasta el siguiente ataque o silencio de la referencia.
- La mediana del residuo (oficial - real) es 0: no es un corrimiento parejo. Gran parte de los errores
  vienen de ataques: si la app pierde o añade el ataque siguiente, la duración sale mal sin importar el
  fin. En las notas cuyo ataque siguiente también coincide (Strokes 675, Odisseo 321) el sesgo es claro:
  -1 en 86 contra +1 en 10 (Strokes) y 66 contra 12 (Odisseo).
- Hipótesis: Basic Pitch cierra la nota un poco antes de que el bajista la suelte (la activación baja
  del umbral antes del ataque siguiente). Correr el fin una fracción de semicorchea antes de redondear
  (`fin = round((end - t0)/step + d)`) quita parte del sesgo.
- `d` fijado en The Strokes: 0.25 (0: 620/903, 0.25: 625, 0.5: 614, 0.75: 605). Odisseo, sin reajustar:
  0 -> 0.25 da 285 -> 293 de 488 (58.4 -> 60.0 %); en las notas limpias, 238 -> 252 de 321 (74.1 -> 78.5 %).
  En Odisseo 0.5 daría algo más (257), pero no se elige mirando Odisseo.
- Criterio (fijado antes de cambiar el código): con el código nuevo, `build_rhythm` sobre las tabs de
  `strokes_stem.json` y `004.json` da >= 625/903 y >= 293/488 exactas, y los tests pasan. Solo cambia el
  ritmo dibujado (PDF y web): `measures` y `times` no cambian, así que no hace falta la evaluación a ciegas.
- Resultado: cumple. `pipeline.FIN_ADELANTO = 0.25` en `build_rhythm` y el mismo valor en
  `static/tabcore.js`. Con `rhythm_from_tab` sobre las tabs guardadas: The Strokes 625/903 (69.2 %),
  Odisseo 293/488 (60.0 %). Conservado, sin commit. 63 tests pasan (1 nuevo en `tests/test_ritmo.py`;
  el de redondeo pasó de 2.4 a 2.2 semicorcheas, porque 2.4 + 0.25 ya redondea a 3).
- Lo que queda de error de duración viene sobre todo de ataques perdidos o añadidos (el ataque siguiente
  manda el corte), no del fin de la nota.

## Tercera canción: Metric - Black Sheep (2026-11-25)

- Datos: `projects/Metric - Black Sheep (bass tab) (Bajo)/` (stem de n8n y PDF oficial de UG, ♩ = 127,
  140 compases, 30 slides (12 ligados con arco), sin hammer-on ni pull-off, casi todo corcheas; Intro 2 y Bridge alternan nota y silencio de corchea).
- Referencia: `../Metric_Black Sheep/referencia_lector.json` (salida de `leer_tab_ug.py`) corregida a mano
  con `../Metric_Black Sheep/corregir_referencia.py` -> `referencia.json` (640 ataques, 2 X). Se quita el
  Intro 1 (nota ligada 15 compases que el lector no lee bien), se ponen 2 ataques que el lector perdió y
  se pasan a ligadura 2 "(3)". Detalle en el docstring del script y en `../../MEJORAS_FUTURAS.md`.
- Línea base (código actual, `../ciegas/metric_stem.json`, `--excluir Metric`):

| canción | notas | coinciden | otra octava | otra nota | faltan | sobran | deriva | misma posición |
|---|---|---|---|---|---|---|---|---|
| Metric | 779 | 431 | 61 | 36 | 110 | 249 | 0 | 95.6 % |

  - La altura del audio coincide con la tab (431 de 528 emparejadas en la misma nota). Alineación a
    124.0 bpm aunque la tab dice 127; la rejilla no se corre (deriva 0).
  - `faltan_stem_mudo` 1: el stem suena entero, como en Odisseo. El umbral de -20 dB se sostiene.
  - `sobran` 249: fuera de la rejilla 137, nota partida 45, ligadura otra altura 24, ataque doble 19,
    silencio 17, fuera de la tab 7 (el Intro 1 quitado).
- Las `sobran` fuera de la rejilla caen a media corchea, entre dos corcheas de la tab (parte fraccional
  0.3-0.7). 73 de 119 tienen la misma altura que la nota anterior y casi todas llegan ~0.12-0.17 s después
  de ella: un segundo ataque de la misma nota (familia de las notas partidas), no notas a contratiempo.
  21 son octavas. Sin escuchar no se puede descartar que haya notas fantasma reales no escritas.
- Silencios de corchea (40 compases con >= 3): la app encuentra los ataques (163 notas en ataques de la
  tab, 160 ataques) y pone 17 notas en silencios y 24 fuera de la rejilla.
- Duraciones: 179/433 exactas (41.3 %), mucho menos que en las otras dos. `FIN_ADELANTO` (fijado en
  The Strokes) validado en una tercera canción: 179 -> 181; en las notas cuyo ataque siguiente coincide,
  72.6 -> 78.3 %. Pero en las notas seguidas de silencio empeora: las 110 son corcheas en la tab; la app
  acierta 42 sin corrimiento y 36 con 0.25 (-1: 34 y +1/+2: 34 sin corrimiento). El fin real de una nota
  staccato no está cerca de la corchea escrita: el bajista la apaga antes o después. El corrimiento ayuda
  a las notas ligadas y perjudica a las staccato; en total suma poco en las tres canciones.
- Idea sin probar (anotada en `../../MEJORAS_FUTURAS.md`): en las notas que no llegan al ataque siguiente,
  escribir la figura más probable (corchea) en vez del fin real redondeado. Es una regla nueva: elegirla
  con dos canciones y validarla en la tercera.

## Slides: detector validado en Metric (2026-11-25)

Detector reconstruido (el script del 2026-11-23 no quedó guardado): f0 con `librosa.pyin` (fmin 30,
fmax 400, frame 4096, hop 256) sobre el stem. Un primer intento con "tramo = cuadros seguidos con paso
<= 0.5 st" no sirve: pyin suaviza los cambios de nota normales y los tramos duran segundos (mediana 4.8 s
en The Strokes). Definición que sí sirve: corrida MONÓTONA, todos los pasos del mismo signo y entre 0.02 y
0.5 semitonos por cuadro; recorrido = |f0 final - f0 inicial|. Estos tramos duran 0.12-0.37 s, como un
slide. Acierto: la nota de llegada de un slide de la tab cae en [inicio - 0.1 s, fin + 0.15 s].

Elegido con dos canciones (The Strokes hasta 263 s, 49 slides; Odisseo, sin slides):

| recorrido mínimo | Strokes tramos | con slide | slides hallados | Odisseo falsas |
|---|---|---|---|---|
| 2.0 | 53 | 34 | 31/49 | 35 |
| 2.3 | 42 | 28 | 27/49 | 9 |
| 2.6 | 36 | 23 | 23/49 | 2 |
| 3.0 | 28 | 17 | 17/49 | 1 |
| 3.5 | 11 | 11 | 11/49 | 0 |

- Mínimo elegido: 2.6 semitonos (mejor precisión juntando las dos canciones con una parte razonable de
  slides hallados; coincide con el ~2.6 del 2026-11-23).
- Criterio para Metric (18 slides en la tab), fijado ANTES de medirla: con 2.6, precisión >= 50 %
  (tramos que caen en un slide / tramos detectados, contando como falsos los que caen en un hammer-on de
  la tab) y slides hallados >= 6/18 (un tercio).
- Resultado: NO cumple. Metric: 0/18 slides hallados con cualquier mínimo (2.0 a 3.5); con 2.6, 1 tramo
  detectado y es falso. No se integra.
  - Corrección posterior de la referencia: los 12 "hammer-on" que leyó el lector en Metric eran slides
    ligados (arco + raya "5/7"; la tab no tiene h/p, confirmado por el usuario). Con 30 slides sigue
    0/30.
  - Por qué: en Metric casi todos los slides son muy rápidos. La f0 salta de 35 a 40 de un cuadro al
    siguiente (a veces con un cuadro sin voz en medio): pyin los ve como un cambio de nota normal. Solo 2
    de 18 muestran deslizamiento (c.48 y c.124); el de c.124 es lento pero con mesetas, y la corrida
    monótona se corta en ellas. En c.108-120 aparece un E1 (28) entre el 35 y el 31 que la tab no tiene.
  - Los slides de The Strokes son lentos (0.1-0.3 s): un detector de deslizamiento de f0 solo ve esos.
- Otra señal probada: las marcas de ligado de la app (`arts` 'h'/'p', de `legato_flags`, sin golpe nuevo
  en la llegada). No separan: la mayoría de los slides llegan con golpe (The Strokes 34 de 47 slides
  emparejados; Metric 13 de 16).
- Hallazgo: las 'h'/'p' que dibuja la app son casi todas falsas. Notas de la app marcadas como ligado
  donde la tab no tiene ninguna técnica: Odisseo 155 (su tab no tiene ningún h/p), Metric 123,
  The Strokes 42. Salen en el PDF y en el texto.

Siguiente, en este orden (acordado con el usuario):
1. Hecho (2026-11-24): `faltan_stem_mudo` en el evaluador (sección de arriba).
2. Iteración 005: notas repetidas que la app junta en una sola. Diagnóstico hecho (2026-11-24, sección
   de arriba): se pierden en la detección, no en `quantize`. Probados `attack_ratio`, envolvente y
   umbrales de Basic Pitch: ninguno mejora las dos canciones. En pausa.
3. Slides: detector de f0 validado en Metric el 2026-11-25 y NO generaliza (Metric tiene slides
   rápidos que la f0 ve como salto). Hace falta otra señal. Ver "Slides: detector validado en Metric".
3b. Hecho (2026-11-25, decisión del usuario): las 'h'/'p' ya no se generan ni se dibujan
   (`pipeline.MARCAR_LIGADOS = False`, mismo interruptor en `static/tabcore.js`). Tampoco las de
   proyectos guardados: el PDF, el texto y la web ignoran `arts`; la leyenda ya no las nombra.
   `legato_flags` sigue eligiendo cuerda/traste (un ligado obliga a la misma cuerda), también con esas
   banderas poco fiables. 64 tests pasan (`tests/test_texto.py`: 1 nuevo, 1 adaptado).
4. Después: sesgo de -1 semicorchea en las duraciones (hecho 2026-11-25, `FIN_ADELANTO`), notas
   partidas (65 `sobran` en The Strokes; revisado 2026-11-25: es el mismo dilema que las repeticiones
   fundidas en sentido contrario. Unir por ataque débil ya falló en Odisseo el 2026-11-16, pierde 5.1 %
   de repeticiones reales, y hoy `attack_ratio` tampoco separó reales de falsas. Bloqueado como los
   slides: hace falta una señal de ataque mejor y una tercera canción para validarla),
   segunda voz y digitación en el evaluador. ("h"/"p" que toca la barra en el PDF: ya no aplica, las h/p
   están apagadas.)
