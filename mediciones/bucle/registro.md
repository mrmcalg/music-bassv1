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
| 005 | 2026-11-28 | sobran que la regla de votos deja pasar (filtro aprendido) | 843 | 464 | 75 | 207 | 150 | 82 | descartado |
| 006 | 2026-11-28 | filtro aprendido, umbral por exhaustividad y amplitud relativa | 899 | 483 | 93 | 207 | 113 | 100 | descartado |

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

## Conjunto de datos de entrenamiento: piloto con las tres canciones (2026-11-25)

Pedido del usuario: una fila por nota detectada con sus rasgos y su etiqueta según la tab oficial, para
entrenar después un filtro. Herramienta `herramientas/construir_dataset.py` (solo mide). Detalle,
columnas y umbrales en `../dataset/informe.md`; separación de prueba en `../dataset/separacion.md`.

- Las corridas a 1.0x/0.8x/0.5x desde `stems/bass.mp3` son deterministas: The Strokes da las mismas
  1365/1522/1960 notas y 1509 aceptadas que el `corridas.json` antiguo.
- Unidad: grupo del consenso con 1-3 votos (no la tab final). Muchas más `sobra` que en el evaluador.
- Alineación: el tempo del histograma (`validar_umbral_ataque.ajustar`, paso 0.05 bpm) deja deriva en
  The Strokes (11.7 ms/min, de -15 a +41 ms). Una recta por mínimos cuadrados sobre las coincidencias la
  quita (0.5 ms/min). Metric y Odisseo no derivan: saltan +-15 a 37 ms entre bloques de 8 compases; un
  desfase local por sección (10-60 ms) los corrige.
- Umbrales del control de calidad propuestos (stem mudo <= 5 %, emparejadas >= 70 %, MAD <= 35 ms,
  otra nota <= 15 % para la altura). Entran 22/25, 16/16 y 17/18 secciones; altura fiable en Odisseo
  solo 3/18.
- Fallo propio corregido: en dobles cuerdas, una duplicada con la altura de la otra voz salía como
  `otra_nota`; ahora es `sobra`. El final de The Strokes (dobles cuerdas en trastes 14-20 y fade out)
  está bien leído (mirado a ojo en el PDF).
- Bloqueo: solo hay 3 canciones con tab, ya usadas para ajustar la app. Hace falta tab oficial de
  canciones nuevas; 3 de ellas se sortean como prueba final antes de procesarlas (`separacion.md`).
  El usuario está consiguiendo los PDF.

## Conjunto de datos: 10 canciones nuevas, sorteo de prueba y alineación por secciones (2026-11-25)

Detalle en `../dataset/informe.md` y `../dataset/separacion.md`.

- 10 tabs nuevas en `tabs oficiales/` (PDF de Ultimate Guitar; en `.gitignore`) con su proyecto en
  `projects/`. Sorteo con `random.Random(20261125)` ANTES de leerlas. Ilegibles: Sparks (6/8), Give It
  Away (108 glifos desconocidos, 18 % de compases fiables), Master of Puppets (reserva; cambia a 11/16).
  Prueba final definitiva, siguiendo el orden del sorteo: No Surprises, Yellow, Scar Tissue.
  Entrenamiento: The Strokes, Metric, Odisseo, I Am the Highway, Creep, Dark Necessities, Hotel California.
- `leer_tab_ug.py`: silencios de semicorchea y con puntillo, barras cortas de semicorchea y puntillo en
  grupos con barra. Las tres tabs anteriores salen idénticas. Compases que no suman 8: Hotel 83 -> 5,
  Dark Necessities 44 -> 12, Scar Tissue 59 -> 15. Hallazgo: el lector antiguo leía mal 85 compases
  de I Am the Highway que sumaban 8 por casualidad (corchea con puntillo + semicorchea como dos
  corcheas). La suma de 8 no garantiza una lectura correcta.
- `preparar_referencia.py`: marca `compas_fiable` con los avisos del lector y corrige silencios de varios
  compases a mitad de canción (Dark Necessities c.66 = 4, leído en el PDF).
- Alineación por secciones con continuidad (`colocar_secciones`): necesaria en Hotel California (tempo
  73-74 que cambia por secciones; con tempo constante las secciones quedaban una semicorchea corridas y
  salían como `otra_nota` +5/+7). En las tres de desarrollo da lo mismo que el tempo constante.
  Fallido: buscar una sección que no encaja en toda la canción; con estribillos repetidos se va a otra
  repetición (Hotel a 52 s, Dark Necessities a 31 s). Se limita a +-8 compases.
- Dark Necessities: alineación buena, altura no (la tab simplifica el riff: c.23 comprobado en el PDF).
  Creep: desde c.41 la tab y la grabación no tienen la misma estructura.
- Resultado: 13176 filas que entran (90 de 117 secciones), 68 secciones con altura fiable.

# Estado al cierre de la sesión (2026-11-25, conjunto de datos)

- Hecho: conjunto de entrenamiento con 7 canciones (`mediciones/dataset/<clave>/notas.csv`), separación
  de prueba fijada (`mediciones/dataset/separacion.md`). Las 3 de prueba solo están leídas.
- Siguiente (pendiente de decisión del usuario): modelo simple (regresión logística o árbol) que decida
  si una nota del consenso es real, validado dejando una canción fuera cada vez; después, evaluación
  única en las 3 de prueba. No tocar `pipeline.py` hasta entonces.

## Compases: lector de indicaciones de compás y primera medida de las barras de la app (2026-11-25)

- `leer_tab_ug.py` lee la indicación de compás (cifras grandes; banco `herramientas/ug_compases.npz`,
  hecho a ojo: 1, 2, 4, 6, 8; sin 3, 5, 7, 9) y usa compases de largo real (`pos` acumulada,
  `largo_compas` fuera de 4/4). Ignora las plicas de notas de adorno (raya diagonal). Las 11 tabs en 4/4
  salen idénticas (Odisseo 1024/1024 ataques), salvo Metric c.11: el `(0)` de la Intro se leía con las
  letras de la canción como plicas; ahora es una redonda (bien).
- Sparks (6/8): 4 de 82 compases mal (antes 81). Master of Puppets: lee 2/4, 11/16 y 4/4; 167 de 543
  compases no fiables (silencios de blanca/redonda y acentos sin leer). Silencios largos leídos en el PDF.
- `construir_dataset.py` y `preparar_referencia.py` con compases de largo variable (clase `Rejilla`):
  las 7 canciones de entrenamiento dan el mismo `notas.csv`. `calidad.json` guarda el instante alineado
  de cada barra de la tab ("compases").
- Sparks y Master of Puppets no alinean (no es el compás): Sparks tiene 32 de 120 notas un semitono
  arriba (grabación desafinada respecto a La 440: afinación, aplazado); en Master of Puppets la app oye
  sobre todo +12 y +19 semitonos (armónicos/guitarra en el stem).
- `herramientas/medir_compases.py` (nuevo): barras de la app frente a las de la tab alineada.

| | app actual | bpm app / tab | compases exactos | barras de la tab con barra de la app |
|---|---|---|---|---|
| The Strokes | ciegas | 165.0 / 165.0 | 99.4 % | 99.4 % |
| Metric | ciegas | 124.0 / 123.9 | 97.6 % | 97.6 % |
| Odisseo | ciegas | 161.5 / 160.0 | 9.6 % | 11.0 % (tempo 0.9 % corto: las barras se corren) |
| I Am the Highway | project.json | 175.0 / 87.5 | 0 % | 99.1 % (doble tempo: cada compás de la tab son dos) |
| Creep | project.json | 202.2 / 91.8 | 0 % | 15.0 % |
| Dark Necessities | project.json | 120.7 / 92.0 | 0 % | 10.6 % (4:3) |
| Hotel California | project.json | 147.1 / 73.7 | 0 % | 0 % (doble tempo y fase) |

- Problemas de la app con el compás, medidos: tempo al doble (Highway, Hotel), tempo en otra relación
  (Creep x2.2, Dark Necessities 4:3), tempo 1 % corto (Odisseo) y fase del primer tiempo (Hotel).
  Un solo tempo por canción no sirve para Hotel ni Creep (sus tabs se alinean con tempo por sección).

## Compases: pulso y primer tiempo (2026-11-25)

Cambio en `pipeline.py` (primer cambio de comportamiento de este trabajo) y en `selfimprove.py`:

- Tempo: `pulse_tempo` busca en 40-260 bpm la rejilla de corcheas que mejor encaja con los ataques
  (coherencia de fase por tramos de 20 s, promediada) y `grid_candidates` la afina con `tempo_peaks`
  sobre corcheas. Ya no se usa `beat_track` (solo con menos de 32 notas). Antes: `beat_track` + afinado
  de +-3 % sobre semicorcheas.
- Primer tiempo: `downbeat_offset`. El bajo cambia de nota sobre todo en la barra. Explorado con las 7
  canciones: el máximo de cambios por corchea del compás de la tab cae en la corchea 1 en las 7. El
  compás 1 empieza en el último primer tiempo antes de la primera nota (antes: en la primera nota).
- Auto-mejora: sin pruebas de doble y medio tempo. Su puntaje llevaba Creep de 92.6 a 185 bpm; en las
  otras 6 no actuaba.

Exploración (scripts en el scratchpad, solo miden):
- Repetición del patrón de notas (autocorrelación de alturas): no sirve para el largo del compás. Los
  picos más altos están en 1 negra (notas repetidas) o en 4 compases, y la deriva de tempo hunde los
  retardos largos (Hotel).
- Pulso en rango amplio: el máximo es el tempo de la tab (5 de 7) o su doble (Dark Necessities, Hotel:
  canciones de semicorcheas). Afinar sobre semicorcheas saltaba a 93.5 en Creep; sobre corcheas, no.
- Octava sin resolver: los cambios de nota no la deciden (Strokes y Odisseo cambian de acorde cada 2
  compases y se ven igual que Dark Necessities y Hotel a medio tempo). Bombo/caja del stem de batería
  (`drums.mp3` de n8n) con la tab alineada: acierta 5 de 7 y falla en Metric (caja en todos los tiempos)
  y Dark Necessities (funk). No se usa.
- Largo del compás con los mismos cambios de nota (6 u 8 corcheas): Sparks (6/8, fuera del
  entrenamiento) da 2.41 para 6 frente a 1.42 para 8, y su pulso sale a 68.7 (tab: 69). Las 7 en 4/4
  dan más para 8. Master of Puppets no da señal (la app oye armónicos). No implementado: la app tiene
  16 huecos por compás fijos (`SLOTS`, también en `static/tabcore.js`).

A ciegas, mismo stem (`herramientas/evaluar_a_ciegas.py` + `herramientas/medir_compases.py`). Línea
base con el código anterior: `mediciones/compases/linea_base/`; nuevo: `mediciones/compases/pulso_v2/`
(`pulso_v1/`: con la prueba de doble tempo todavía).

| | bpm app antes / ahora / tab | compases exactos | barras de la tab con barra de la app | coinciden | sobran |
|---|---|---|---|---|---|
| The Strokes | 165.0 / 165.0 / 165.0 | 99.4 / 99.4 | 99.4 / 99.4 | 884 / 887 | 159 / 154 |
| Metric | 124.0 / 124.0 / 123.9 | 97.6 / 99.2 | 97.6 / 99.2 | 431 / 431 | 249 / 241 |
| I Am the Highway | 174.9 / 87.5 / 87.5 | 0 / 100 | 99.1 / 99.1 | 382 / 382 | 322 / 307 |
| Creep | 202.2 / 92.6 / 91.8 | 0 / 0 | 15.0 / 0 | 84 / 84 | 318 / 291 |
| Odisseo | 160.0 / 160.0 / 160.0 | 94.7 / 94.7 | 95.8 / 95.8 | 484 / 484 | 98 / 98 |
| Dark Necessities | 120.7 / 184.0 / 92.0 | 0 / 0 | 10.6 / 100 | 400 / 406 | 379 / 402 |
| Hotel California | 147.1 / 147.2 / 73.7 | 0 / 0 | 0 / 100 | 212 / 211 | 481 / 456 |

- Dark Necessities y Hotel: pulso y primer tiempo bien; la octava, no (cada compás de la tab son 2 de
  la app). `misma_posicion_pct` pasa de 0.6 y 61.6 a 100.
- Creep: tempo en su familia, pero un solo tempo no le sirve (la tab va a 91.8 y baja a 90.7 al final;
  la app elige 92.6). Necesita tempo por tramos.
- Odisseo ya iba bien con el código anterior en el stem (la tabla de "Compases" usaba la corrida a
  ciegas del 2026-11-21, más vieja).
- Notas: `coinciden` igual (+-6); `sobran` baja en 6 de 7 y sube en Dark Necessities (+23).
- Validación: el pulso y el primer tiempo se exploraron con las 7 canciones de entrenamiento a la vez;
  no hay canción reservada dentro del entrenamiento para validar estas reglas. Las de prueba final no
  se tocaron. Sparks (fuera) solo se usó para el largo del compás, que no está en la app.
- Siguiente (pendiente de decisión del usuario): tempo por tramos (Creep), compases de otro largo en la
  app (6/8 detectado en Sparks), octava. Afinación, aplazada por el usuario.

## Compases: tempo por tramos (2026-11-25)

Cambio en `pipeline.py`, `selfimprove.py`, `app.py`, `static/tabcore.js` y `static/index.html`:

- `tempo_map`: desfase de la rejilla de corcheas respecto a la de paso fijo, por ventanas de 16 s (paso
  1 s), desenrollado. Con el stem de batería de n8n (`drum_hits`: picos de `onset_strength`) se ancla
  después a las notas del bajo; sin batería (YouTube, `evaluar_a_ciegas` sin `--bateria`) sale de las
  notas del bajo. `quantize` cuantiza en el tiempo de la rejilla (`warp`) y el resultado lleva `barras`
  (instante real de cada barra). `grid_pos` / `grid_time` (y `gridPos` / `gridTime` en JS) pasan de
  instante a hueco con esas barras: duraciones del ritmo, síntesis del puntaje, PDF, cursor y botones
  de correr la rejilla. Sin `barras` (proyectos viejos, bpm manual) todo sigue con t0 + h*step.
- Primer tiempo con batería: solo las corcheas de la paridad (pares o impares) con más fuerza de
  batería. Medido en las 7 con la fase real: la batería marca la paridad buena en todas (1.8 a 8 veces
  más fuerza). Sin batería, igual que antes.
- Auto-mejora: con mapa no prueba el segundo pico de tempo (el mapa ya sigue el tempo).

Exploración (scratchpad):
- Creep: las notas del bajo encajan poco en cualquier rejilla (coherencia 0.2-0.5, la app da ~4 notas
  por nota de la tab); la batería, 0.8. La batería confirma la alineación de la tab (fase estable frente
  a la rejilla de la tab) y un tempo de 95.8 a 90.8 bpm según el tramo.
- Ventana de 8 s: más ruido (Dark Necessities 83 % de barras, primer tiempo de Creep en otra corchea).
- Exigir una coherencia mínima por ventana (3 veces la del azar) empeoraba Creep (59 a 8 %): quitado.
- Pesar por amplitud: igual.
- Primer tiempo por "par de corcheas" (cambios en la corchea y en la anterior): arregla Odisseo y rompe
  Dark Necessities; no se usa.

A ciegas (`mediciones/compases/tramos_bajo_v2/` y `tramos_bateria_v2/`; `tramos_bajo/` y
`tramos_bateria/`: sin la paridad de batería ni el cambio del segundo pico):

| | compases exactos: un tempo (`pulso_v2`) / tramos con bajo / tramos con batería |
|---|---|
| The Strokes | 99.4 / 99.4 / 99.4 |
| Metric | 99.2 / 99.2 / 97.6 |
| I Am the Highway | 100 / 100 / 100 |
| Creep | 0 / 56.4 / 82.1 |
| Odisseo | 94.7 / 94.7 / 95.6 |
| Dark Necessities, Hotel | 0 / 0 / 0 (barras de la tab con barra de la app: 100 en las tres; octava) |

- Primera versión: Odisseo con batería 0 % (primer tiempo una corchea tarde: el bajo adelanta el
  cambio, 59 frente a 60) y con bajo 22.8 % (la auto-mejora eligió el segundo pico y el mapa se
  resbaló 2 corcheas); Creep con bajo 94.9 % (con el segundo pico: suerte, con el primero 56.4 %).
- Notas (suma de las 7, batería frente a `pulso_v2`): coinciden 2885 a 2853, sobran 1949 a 1936,
  faltan 1598 a 1609. La auto-mejora elige otros parámetros (diferencias de puntaje de 0.002, el ruido
  conocido): Strokes +15 coinciden y +67 sobran; Metric -32 y -73.
- Validación: las reglas se exploraron con las 7 de entrenamiento a la vez (sin canción reservada).
  Las de prueba final no se tocaron. La página web solo se comprobó con `node --check` y los tests de
  ritmo JS frente a Python; no se abrió en el navegador.
- Siguiente: octava (Dark Necessities, Hotel), compases de otro largo (6/8), afinación (aplazada).

## Rendimiento: perfil y decisión sobre Rust (2026-11-28)

Pregunta: ¿vale la pena llevar a Rust alguna parte? Medido con `herramientas/perfilar.py` (flujo n8n:
stem de bajo + batería, consenso, auto-mejora; `--excluir Strokes`). Windows, 16 núcleos, Python 3.11.9,
numpy 1.26.4. Cifras sin cProfile (cProfile encarece el Python puro); medias de 2 corridas.

| The Strokes (stem) | antes | A: `attack_ratio` | A + B: `audit_notes` |
|---|---|---|---|
| total `transcribe` | 137.2 s | 80.3 s | 74.0 s |
| `attack_ratio` (1973 llamadas) | 56.8 s (41 %) | 0.03 s | 0.03 s |
| `audit_notes` (16-17 llamadas) | 10.9 s (8 %) | 11.0 s | 6.7 s |
| pico de memoria (working set / privada) | 972 / 1873 MB | igual | igual |

- Odisseo (stem): 165.7 s antes, 60.4 s con A + B.
- Salidas idénticas byte a byte (tab, puntajes y bloque `selfimprove`), con `PYTHONHASHSEED` 0 y 1 en
  The Strokes y con 0 en Odisseo. Pruebas aisladas: `attack_ratio` sin diferencias en 1369 ataques
  (con los bordes de la canción); `audit_notes` sin diferencias en 51 llamadas (suave/normal/agresiva).
- A: `attack_ratio` hacía `np.diff` de la canción entera (6.85 M muestras) en cada nota para leer
  60 ms. No era Python lento: era trabajo de numpy repetido. Ahora diferencia solo el trozo.
- B: las fases de armónico y duplicadas recorrían todos los pares (1.9 M por llamada). Ahora el
  solape se precalcula con numpy y el bucle sigue en el mismo orden: era la única función de Python
  puro sobre el 3 % (unos 4 s de 137 s).
- Después de A + B no queda Python puro de la app sobre el 3 %. La mayor es `selfimprove._onset_f1`
  (1.3 s de 74 s, 1.8 %). Lo que queda es de librerías compiladas: Basic Pitch (TensorFlow) unos
  30 s (3 corridas) y el puntaje de la auto-mejora (librosa: CQT, chroma, `estimate_tuning`) unos 33 s.
- Demucs (modo mezcla; en el flujo n8n separa M02): 134.6 s y 2055 / 2985 MB de pico en su propio
  proceso (mezcla de los 4 stems de The Strokes).
- Decisión: Rust no. Numba tampoco hizo falta (ya está instalado, por librosa).
- Hallazgo: la app no es determinista entre procesos aunque se use el stem. `selfimprove.prior_params`
  saca la moda de `clean` con `max(set(vals), key=vals.count)`. Con empate, gana el primero del `set`,
  y ese orden depende del hash aleatorio de cada proceso. Con el `learned_params.json` actual (sin
  Strokes): `PYTHONHASHSEED=0` da `suave` y 1-5 dan `agresiva`. Cambia el puntaje inicial y los
  intentos (17 frente a 16). En The Strokes no cambió la tab final, pero podría. Ver `MEJORAS_FUTURAS.md`.

### 005: filtro de notas aprendido con las tabs frente a la regla de votos (2026-11-28)

Fijado ANTES de medir (no se cambia después). Excepción de `CLAUDE.md` para modelos entrenados con tabs.

- Hipótesis: la regla de la app (un grupo del consenso se queda si lo ven >= 2 corridas) separa mal las
  notas reales de las sobrantes. Con los rasgos que la app ya tiene de cada grupo (duración, amplitudes,
  votos y presencia por corrida, ataque, nivel), un clasificador aprendido en otras canciones separa
  mejor, porque usa a la vez señales que la regla ignora (p. ej. un grupo de 1 voto fuerte y con ataque).
- Datos: `datos/dataset/<clave>/notas.csv` de las 7 de entrenamiento (strokes, metric, odisseo, highway,
  creep, darknec, hotel). Solo filas `fila` = detectada con `entra` = 1 y `seccion_dobles` = 0. Las
  `faltante` se cuentan aparte (un filtro no las recupera). Prueba final y `fuera/`: no se tocan.
- Dos vistas:
  - A, ritmo (7 canciones): positivo = emparejada con la tab (coincide, octava, otra_nota, muerta);
    negativo = sobra.
  - B, altura (6, sin Odisseo): además `altura_fiable` = 1; positivo = coincide; negativo = sobra.
    `octava` y `otra_nota` quedan fuera de B y se cuentan aparte.
- Métricas por canción y total (todas las filas juntas), sobre la clase positiva ("se queda"): precisión,
  exhaustividad, F1. Línea base: se queda si `votos` >= 2 (`CONSENSUS_MIN_VOTES`).
- Rasgos (solo lo que la app tiene sin la tab): `duracion`, `amp_media`, `amp_max`, `votos`, `en_x10`,
  `en_x08`, `en_x05`, `dur_x10`, `dur_x08`, `dur_x05`, `amp_x10`, `amp_x08`, `amp_x05` (vacío = 0; la
  presencia ya va en `en_*`), `ataque`, `nivel_db`. Fuera: `tab_*`, `etiqueta`, `sobra_tipo`, `dt_ms`,
  `pos_rejilla`, `seccion*`, `compas_fiable`, `entra`, `altura_fiable`, `cancion`, `inicio`, `fin`
  (posición en la canción), `midi` (dudoso: marca la tonalidad de cada canción) y `en_consenso` (es la
  regla base).
- Modelos (parámetros fijados ahora, sin búsqueda): regresión logística (rasgos estandarizados, C = 1,
  `max_iter` 1000) y árbol de decisión (`max_depth` 4, `min_samples_leaf` 50, `random_state` 0), de
  scikit-learn 1.9.1. Un modelo por vista.
- Evaluación: dejando una canción fuera, rotando. Umbral de probabilidad: el que maximiza F1 sobre las
  predicciones fuera de muestra de un dejando-una-fuera interno con las canciones de entrenamiento de ese
  pliegue. Nunca se mira la canción evaluada.
- Criterio de éxito del paso 4 (por vista y por modelo): gana en una canción si su F1 supera al de la
  regla en >= 0.01. Gana el modelo si gana en la mayoría (A: >= 4 de 7; B: >= 4 de 6) y su F1 total es
  mayor que el de la regla. Si ganan los dos, va al paso 5 el que gane en más canciones de la vista A
  (empate: la logística, más simple).
- Paso 5, solo si gana en la vista A (la que decide si una nota existe): en una copia del repo, sin tocar
  el repo, el modelo sustituye a la regla de votos; `evaluar_a_ciegas.py --bateria` sobre Odisseo, The
  Strokes y Metric, con `--excluir` y el modelo entrenado sin la canción evaluada (las otras 6), con
  `learned_params.json` congelado y `PYTHONHASHSEED` = 0. Antes = el código actual en las mismas
  condiciones.
  - Regresión (`LOOP.md`), en cada una de las 3: `coinciden` no baja y `faltan + sobran` no sube.
  - Éxito: sin regresión en ninguna de las 3 y `faltan + sobran` baja en al menos 2 de 3.

Resultado (medido después; el criterio de arriba no se tocó):

- Paso 2-4 (`herramientas/entrenar_filtro.py evaluar`, `mediciones/filtro/005_evaluacion.json`; mismo
  resultado en 3 corridas). La regla base la calculé aparte con un script propio y coincide.

| vista | regla votos >= 2: P / R / F1 total | logística | árbol | gana en (log / árbol) |
|---|---|---|---|---|
| A, ritmo (7) | 0.484 / 0.894 / 0.628 | 0.725 / 0.720 / 0.723 | 0.746 / 0.715 / 0.730 | 6 de 7 / 6 de 7 (no en Dark Necessities) |
| B, altura (6) | 0.435 / 0.912 / 0.589 | 0.702 / 0.756 / 0.728 | 0.751 / 0.742 / 0.746 | 6 de 6 / 6 de 6 |

  - Rasgos que más pesan: `amp_x10` (árbol 0.73 de importancia), y en la logística `amp_media` (-1.9)
    frente a `amp_x10`, `amp_x08`, `amp_x05`, `amp_max` (+1.0 a +1.6): pesa que la nota sea fuerte en
    cada corrida, no la media. Luego `votos`. `ataque`, `nivel_db` y las duraciones casi no pesan.
  - Faltantes (aparte, ningún filtro las recupera): 323 en la vista A, 139 en la B.
- Paso 5 (logística, vista A; copia `../bass-tab-005`, cada canción con el modelo entrenado sin ella;
  `--bateria`, `learned_params` congelado, `PYTHONHASHSEED` 0). Control: la copia sin filtro da la misma
  tab y métricas que el código actual.

| | coinciden | faltan | sobran | faltan + sobran | grupos aceptados |
|---|---|---|---|---|---|
| Odisseo antes / después | 484 / 464 | 99 / 150 | 99 / 82 | 198 / 232 | 1477 / 885 |
| The Strokes antes / después | 902 / 883 | 163 / 190 | 221 / 138 | 384 / 328 | 1509 / 1108 |
| Metric antes / después | 399 / 371 | 139 / 226 | 168 / 121 | 307 / 347 | 1373 / 608 |

  - Regresión en las 3 (`coinciden` baja 19-28). Descartado. El repo no se tocó.
  - Aprendido: ganar en F1 sobre los grupos del consenso no basta. El umbral maximiza F1 y quita
    demasiadas notas reales (acepta un 25-55 % menos de grupos); el criterio de la app castiga más perder
    `coinciden` que dejar `sobran`. Además el modelo se evalúa sobre filas que entran y con tolerancia
    0.08, y la app lo aplica a toda la canción y a las tolerancias que prueba la auto-mejora.
  - Si se retoma, fijarlo antes: un umbral elegido para no perder exhaustividad frente a la regla (p. ej.
    R >= la de votos >= 2) en vez de F1.

### 006: filtro aprendido, segundo y último intento (2026-11-28)

Fijado ANTES de medir (no se cambia después). Si falla, el filtro aprendido se abandona.

- Hipótesis: en 005 el modelo separaba mejor, pero su umbral (máximo F1) quitaba notas reales y bajaba
  `coinciden`. Perdiendo las mismas notas reales que la regla de votos >= 2, el modelo deja menos
  sobrantes. Las amplitudes relativas a cada canción quitan la diferencia de volumen entre grabaciones.
- Todo igual que en 005 (datos, filas, vistas A y B, métricas, regla base, rasgos, modelos y sus
  parámetros, dejando una canción fuera, regla de victoria por canción y por vista, elección del modelo
  para el paso 5, paso 5 y sus criterios de regresión y de éxito) salvo dos cambios:
  1. Umbral: en cada rotación, con las canciones de entrenamiento de esa rotación, la regla de votos >= 2
     da una exhaustividad R_base (todas sus filas juntas). Con las probabilidades fuera de muestra del
     dejando-una-fuera interno (como en 005), el umbral es el mayor t con exhaustividad >= R_base.
  2. Amplitudes relativas: `amp_media`, `amp_max`, `amp_x10`, `amp_x08` y `amp_x05` se dividen por la
     mediana de esa misma amplitud en todas las notas detectadas de la misma canción (todos los grupos
     del consenso, de 1 a 3 votos, entren o no; en `amp_x*`, solo los grupos donde esa corrida está).
     Ausente sigue valiendo 0. Sustituyen a las absolutas. En la app (paso 5), la mediana se calcula
     sobre todos los grupos de cada llamada al consenso, antes de filtrar.
- Además se informa, por canción, la exhaustividad y los sobrantes que deja pasar cada método (es la
  pregunta de la hipótesis), sin que cambie la regla de victoria.

Resultado (medido después; el criterio no se tocó):

- Pasos 2-4 (`entrenar_filtro.py evaluar --umbral exhaustividad --amplitud relativa`,
  `mediciones/filtro/006_evaluacion.json`; idéntico en 2 corridas; las medianas por canción coinciden con
  un cálculo aparte):

| vista | regla: P / R / F1 total | logística | árbol | gana en (log / árbol) | sobrantes que pasan (regla / log / árbol) |
|---|---|---|---|---|---|
| A, ritmo (7) | 0.484 / 0.894 / 0.628 | 0.488 / 0.898 / 0.633 | 0.526 / 0.883 / 0.660 | 3 de 7 / 7 de 7 | 3748 / 3706 / 3131 |
| B, altura (6) | 0.435 / 0.912 / 0.589 | 0.449 / 0.920 / 0.604 | 0.409 / 0.915 / 0.565 | 3 de 6 / 3 de 6 | 2739 / 2603 / 3055 |

  - Con la misma exhaustividad, el árbol deja pasar 617 sobrantes menos (-16 %) en la vista A; la
    logística, 42. En la vista B no gana ninguno. Va al paso 5 el árbol.
- Paso 5 (árbol, vista A, copia `../bass-tab-006`; mismas condiciones que 005; control sin filtro igual
  que el código actual; umbrales de los 3 modelos iguales a los de sus pliegues; paridad de rasgos 0.0):

| | coinciden | faltan | sobran | faltan + sobran | grupos aceptados |
|---|---|---|---|---|---|
| Odisseo antes / después | 484 / 483 | 99 / 113 | 99 / 100 | 198 / 213 | 1477 / 1344 |
| The Strokes antes / después | 902 / 873 | 163 / 192 | 221 / 164 | 384 / 356 | 1509 / 1326 |
| Metric antes / después | 399 / 457 | 139 / 111 | 168 / 208 | 307 / 319 | 1373 / 1266 |

  - Regresión en las 3 (Odisseo y The Strokes bajan `coinciden`; Odisseo y Metric suben `faltan +
    sobran`). Descartado. Con 005, dos intentos fallidos: el filtro aprendido se abandona.
  - Aprendido: la ganancia por grupo (-16 % de sobrantes con la misma exhaustividad) no llega a la tab
    final. Después del consenso, la auditoría, las voces y la rejilla vuelven a filtrar, y la auto-mejora
    elige otros parámetros con otras notas de partida. Medido sobre grupos, el problema no es el que la
    app tiene al final. En Metric sube `coinciden` (+58) pero también `sobran` (+40).

## Dónde se pierde cada `faltan` (2026-11-28, solo medición, sin cambios en la app)

`herramientas/rastrear_faltan.py` corre la app a ciegas como `evaluar_a_ciegas.py` (stem, `--bateria`,
`--excluir`, `learned_params` congelado, `PYTHONHASHSEED` 0) envolviendo las etapas, sin cambiarlas: la tab
final sale idéntica a la de `evaluar_a_ciegas.py` en las 3. Copia de `audit_notes` con la regla de cada
nota, comprobada contra la real en las 48 llamadas. Cada `faltan` se busca etapa por etapa (ataque a
<= 0.07 s, misma altura u octava) con los parámetros de partida de la auto-mejora; cuenta en la primera
etapa donde ya no está. Agregados en `mediciones/faltan/`; detalle por nota en `datos/faltan/`.

| etapa | Odisseo (99) | The Strokes (163) | Metric (139) | total (401) |
|---|---|---|---|---|
| el stem calla | 0 | 81 | 1 | 82 (20.4 %) |
| ninguna corrida de Basic Pitch | 27 | 37 | 56 | 120 (29.9 %) |
| una sola corrida (el consenso pide 2) | 21 | 33 | 29 | 83 (20.7 %) |
| 2+ corridas pero el consenso no la deja | 6 | 3 | 4 | 13 (3.2 %) |
| `min_len` | 16 | 0 | 5 | 21 (5.2 %) |
| auditoría: duplicada / armónico / floja | 4 / 0 / 1 | 9 / 0 / 0 | 4 / 6 / 1 | 17 / 6 / 2 (6.2 %) |
| voces (mismo instante) | 2 | 0 | 1 | 3 (0.7 %) |
| cuantización | 0 | 0 | 0 | 0 |
| parámetros que eligió la auto-mejora | 7 | 0 | 32 | 39 (9.7 %) |
| otra: la app pone 1 nota para 2 ataques de la tab a < 70 ms | 15 | 0 | 0 | 15 (3.7 %) |

- De las 203 que Basic Pitch no ve o solo ve en una corrida, 148 caen dentro de una nota larga de la
  misma altura (repetición fundida: Odisseo 28, The Strokes 55, Metric 65) y 51 junto a una nota de
  otra altura. (Detalle con `datos/dataset/<clave>/corridas.json`, que es el mismo stem.)
- The Strokes: las 81 del stem mudo y 14 más caen en el final con dobles cuerdas (168-197, sin validar).
- Auto-mejora: Metric pasa a `min_len` 0.12, `consensus_tol` 0.05 y `merge_window` 0.03 y pierde 32
  notas; Odisseo, 7. Sin medir qué parámetro de los tres las quita.
- Cuantización: 0 en las 3, como en la medición del 2026-11-24.

## Determinismo de `prior_params` (2026-11-28)

- Fuentes buscadas en `pipeline.py`, `selfimprove.py` y `app.py` (sets iterados, desempates por orden,
  azar, listados de carpeta, hilos). Solo una depende del hash: `max(set(vals), key=vals.count)` para
  `clean`. `consensus_votes` son enteros: su orden en un `set` no cambia con el hash.
- Antes del arreglo, The Strokes con `PYTHONHASHSEED` 0-5 (procesos separados): la tab sale igual en
  los 6. Solo cambia el bloque `selfimprove`: con 0, partida `suave` (puntaje inicial 0.8516,
  16 intentos); con 1-5, `agresiva` (0.8415, 17 intentos). Hay empate solo al excluir Strokes
  (8 `suave`, 8 `agresiva`) o Metric. Con el historial entero, `suave` 9 y `agresiva` 7.
- Regla nueva (`selfimprove._moda`): gana la moda. En un empate, la limpieza menos destructiva
  (`ninguna`, `suave`, `normal`, `agresiva`); en `consensus_votes`, el menor (lo que ya pasaba).
  Ninguna medición registrada compara niveles de `clean` contra una tab oficial. Lo único medido
  (Odisseo, "Investigación de 003") favorece `suave` por puntaje.
- Efecto (`evaluar_a_ciegas.py --bateria`, semillas 0 y 1, antes y después):

| | antes, semilla 0 | antes, semilla 1 | después, 0 y 1 |
|---|---|---|---|
| The Strokes: coinciden / sobran / faltan | 902 / 221 / 163 | 902 / 221 / 163 | 902 / 221 / 163 |
| The Strokes: puntaje inicial / final | 0.8516 / 0.853 | 0.8415 / 0.853 | 0.8516 / 0.853 |
| Odisseo: puntaje inicial / final | 0.8114 / 0.8179 | igual | igual |
| La Pesca: puntaje inicial / final | 0.6787 / 0.6896 | igual | igual |

  - Tiempo total: The Strokes unos 53 s, Odisseo unos 40 s, La Pesca unos 37 s. Antes y después
    difieren menos que el ruido (±2 s).
  - Odisseo y La Pesca no tienen empate al excluirlas: antes y después son idénticos byte a byte.
  - En The Strokes, después del arreglo las dos semillas dan lo mismo que antes daba la semilla 0.
- Prueba nueva, `tests/test_determinismo.py` (unos 30 s): `transcribe` sobre un bajo sintético de
  12 s en dos procesos (semillas 0 y 1) con un historial empatado, y `prior_params` con semillas 0-5.
  Con el código anterior fallan las dos.
- Sigue sin ser determinista entre corridas: `learned_params.json`, que cada corrida amplía (es el
  aprendizaje, no un fallo), y el modo mezcla (Demucs).

## Conjunto de datos: dobles cuerdas y verificación compás a compás (2026-11-28)

- Qué cubren 902 / 221 / 163 de The Strokes (`evaluar_a_ciegas.py --bateria`): la referencia entera,
  compases 1-197, sin recorte. Por tramos (numeración de la referencia, 1 menos que la del informe):

| tramo | ataques de la tab | coinciden | otra nota | faltan | sobran |
|---|---|---|---|---|---|
| cuerda A, fragmentos validados (16-27, 72-87, 92-103) | 320 | 315 | 0 | 5 | 22 |
| cuerda A, resto (tempo extrapolado) | 166 | 154 | 0 | 12 | 22 |
| cuerda D: intro, estribillos, outro (tempo extrapolado) | 504 | 415 | 38 | 51 | 148 |
| final 168-197, dobles cuerdas (sin validar) | 116 | 18 | 3 | 95 | 29 |

  - El final no validado da 95 de las 163 `faltan` (fundido: el stem calla).
- El conjunto de datos de `mediciones/dataset/` ya cumplía casi todo lo pedido: tabs solo en PDF (no hay
  Guitar Pro ni MusicXML), alineación por secciones, control de calidad, rasgos por corrida y prueba
  final apartada. No usa la auto-mejora ni `learned_params.json`. Para comparaciones, copia fija en
  `..\learned_params_congelado_2026-11-28.json` (26 entradas, sha256 `c62608394e01…`).
- Nuevo: columna `seccion_dobles` y `verificar_lectura.py` (ver `mediciones/dataset/informe.md`).
  Reconstruidas The Strokes, Metric y Odisseo: todas las columnas y filas anteriores son idénticas. Solo
  The Strokes tiene dobles cuerdas (c169-200; entra c169-176).
- Pendiente: las otras 4 canciones de entrenamiento (Highway, Creep, Dark Necessities, Hotel), mirar
  en el PDF los compases dudosos de Odisseo.

## Datos fuera del repositorio y las 4 canciones de entrenamiento (2026-11-28)

- 125 archivos con notas (de la tab oficial o de la app sobre audio comercial) pasan de `mediciones/` a
  `datos/` (gitignored, misma estructura): referencias, `lectura.txt`, `notas.csv`, `corridas.json`,
  `crudas.json`, salidas de `evaluar_a_ciegas.py` (`compases/`, `bucle/*.json`, `ciegas/`: llevan
  `faltan_lista` y la tab de la app), etiquetas a mano de Odisseo (`lectura_pdf/`), `corregir_referencia.py`
  de Metric y `regla_La Pesca (Bajo)/`. La transcripción a mano de The Strokes que estaba en
  `medir_otras_notas.py` y `medir_estribillos.py` pasa a `datos/otras_notas_The Strokes/tab_a_mano.json`
  (mismos valores: comparado el repr antes y después). Comprobado: sha256 de cada archivo movido; The
  Strokes reconstruida con la disposición nueva sale igual byte a byte. Siguen en el historial de git.
- Las 4 canciones con `seccion_dobles` y verificación por compás (umbrales sin reajustar):

| | compases | dudosos | dudosos en secciones que entran | notas que entran (ritmo) | con altura fiable | sin secciones con dobles |
|---|---|---|---|---|---|---|
| I Am the Highway | 112 | 0 | 0 | 2965 | 2551 | 2965 |
| Creep | 87 | 3 | 0 | 888 | 707 | 888 |
| Dark Necessities | 108 | 54 | 24 | 1345 | 226 | 1128 |
| Hotel California | 120 | 19 | 9 | 1628 | 1325 | 1158 |

  - Los umbrales aguantan: ninguna nota de un compás dudoso entra con altura fiable. Las filas de todas las
    columnas anteriores son idénticas a las del 2026-11-25.
  - Dobles cuerdas: Dark Necessities 3 secciones, Hotel 4, Highway y Creep ninguna.

# Estado al cierre de la sesión (2026-11-28)

- Hecho: rendimiento (137 s -> 74 s en The Strokes, salida idéntica; Rust no), determinismo de
  `prior_params`, datos con notas fuera del repo (`datos/`, sin copia de seguridad: no borrar),
  conjunto de datos con `seccion_dobles` y verificación por compás (7 canciones), filtro aprendido
  (005 y 006, descartado y abandonado), dónde se pierde cada `faltan` (3 canciones).
- Siguiente paso propuesto: medir si los picos de ataque de Basic Pitch dentro de las notas largas
  separan las repeticiones fundidas (ver `MEJORAS_FUTURAS.md`, "Notas que faltan"), como iteración 007
  con el criterio fijado antes.
- Pendiente de decisión del usuario: limpiar el historial de git (plan en
  `..\plan_limpiar_historial_2026-11-28.md`, sin ejecutar); los compases +5 de Odisseo; las menciones
  sueltas de alturas en algunos `.md`.
- Pendiente de antes: octava (Dark Necessities, Hotel), compases de otro largo (6/8), batería con el
  Demucs propio de la app, afinación (aplazada).

# Estado al cierre de la sesión (2026-11-25, compases)

- Hecho: pulso amplio, primer tiempo por cambios de nota (con paridad de batería), sin pruebas de
  doble/medio tempo en la auto-mejora, tempo por tramos (`barras` en el resultado, página y PDF).
  Mediciones a ciegas en `mediciones/compases/` (tablas arriba).
- Pendiente, por orden propuesto: octava (Dark Necessities, Hotel salen al doble), compases de otro largo
  (6/8 detectado en Sparks, falta que la app acepte compases que no sean de 16 huecos), batería con el
  Demucs propio de la app (flujo de YouTube), afinación (aplazada por el usuario), modelo de filtro de
  notas con el conjunto de datos y evaluación única en las 3 de prueba.
- Sin comprobar: la página web abierta en el navegador con un proyecto con `barras`.
