# Conjunto de datos: notas de la app etiquetadas con la tab oficial (2026-11-25)

Herramientas (solo miden; no tocan detector, auditoría, auto-mejora ni digitación):
`herramientas/leer_tab_ug.py` (lee el PDF), `herramientas/preparar_referencia.py` (marca compases mal
leídos y corrige silencios largos), `herramientas/construir_dataset.py` (corridas, alineación, control
de calidad, CSV). Separación de prueba: `separacion.md`.

```
.venv\Scripts\python.exe herramientas/leer_tab_ug.py "<tabs oficiales/X.pdf>" datos/dataset/<clave>/referencia_lector.json > datos/dataset/<clave>/lectura.txt
.venv\Scripts\python.exe herramientas/preparar_referencia.py datos/dataset/<clave>/referencia_lector.json datos/dataset/<clave>/lectura.txt datos/dataset/<clave>/referencia.json [--silencio COMPAS=N]
.venv\Scripts\python.exe herramientas/construir_dataset.py corridas "projects/<carpeta>/stems/bass.mp3" datos/dataset/<clave>/corridas.json
.venv\Scripts\python.exe herramientas/construir_dataset.py construir "projects/<carpeta>/stems/bass.mp3" datos/dataset/<clave>/corridas.json datos/dataset/<clave>/referencia.json <clave> datos/dataset/<clave> --agregados mediciones/dataset/<clave>
```

Salida por canción: en `datos/dataset/<clave>/` (local, fuera del repo) `corridas.json` (Basic Pitch a
1.0x, 0.8x y 0.5x por separado) y `notas.csv` (una fila por nota); en `mediciones/dataset/<clave>/`
`calidad.json` (alineación y control por sección), `salida.txt` (resumen) y `lectura_por_compas.csv`.

## Canciones

| clave | canción | uso | tab |
|---|---|---|---|
| strokes, metric, odisseo | The Strokes, Metric, Odisseo | entrenamiento (ya usadas para ajustar la app) | referencias de sesiones anteriores |
| highway, creep, darknec, hotel | I Am the Highway, Creep, Dark Necessities, Hotel California | entrenamiento | `tabs oficiales/` |
| prueba/nosurprises, prueba/yellow, prueba/scartissue | No Surprises, Yellow, Scar Tissue | prueba final: solo leídas, sin alinear | `tabs oficiales/` |
| fuera/sparks, fuera/giveaway, fuera/puppets | Sparks, Give It Away, Master of Puppets | fuera: tab ilegible | ver `separacion.md` |

## Qué es una "nota detectada"

Un grupo del consenso: notas de las tres corridas con la misma altura y ataque a <= 80 ms (el agrupado de
`pipeline.consensus_notes`), sin descartar ninguno. `votos` = corridas que lo tienen (1-3);
`en_consenso` = votos >= 2 (lo que la app acepta). No es la tab final: después vienen auditoría,
monofonía, cuantización y auto-mejora. Por eso hay muchas más `sobra` que en `evaluar_a_ciegas.py`.

## Columnas de `notas.csv`

- `fila`: `detectada` o `faltante` (ataque de la tab sin ningún grupo, ni de 1 voto, a +-70 ms).
- Rasgos: `duracion`, `amp_media`, `amp_max`, `votos`, `en_consenso`, por corrida `en_x10/x08/x05`,
  `dur_*`, `amp_*`; `ataque` (`pipeline.attack_ratio`, tope 1000); `nivel_db` (RMS en los 150 ms
  siguientes frente al p95 del stem); `pos_rejilla` (corcheas desde el compás 1 según la alineación).
- `etiqueta`: `coincide`, `octava` (misma nota, otra octava), `otra_nota`, `muerta` (nota X de la tab),
  `sobra`, `faltante`. `sobra_tipo`: dónde cae la sobrante. `dt_ms`: inicio de la app - tab.
- `tab_*`: compás, posición, duración, midi, cuerda (0 = E), traste y técnica de la nota de la tab.
- `seccion_entra` y `altura_fiable` (control por sección), `compas_fiable` (el lector leyó bien el
  compás) y `entra` = `seccion_entra` y `compas_fiable`. Etiquetas de ritmo: usar filas con `entra`;
  etiquetas de altura (`coincide`/`octava`/`otra_nota`): además `altura_fiable`.
- `seccion_dobles` (última columna, 2026-11-28): 1 si la sección tiene alguna posición con 2 o más
  ataques de la tab (dobles cuerdas). No cambia `entra`: la alineación y la etiqueta de la segunda voz no
  están validadas, así que para entrenar sin esas zonas, filtrar también `seccion_dobles` = 0.
  `calidad.json` lleva `dobles` por sección y `dobles_total`.

## Verificación de la lectura compás a compás (2026-11-28, medido)

`herramientas/verificar_lectura.py <carpeta>` lee `notas.csv` y escribe `lectura_por_compas.csv`: por
compás de la tab, cuántas emparejadas dan otra nota y si la diferencia típica es ±5 semitonos (el mismo
traste en la cuerda de al lado: la confusión D/A de la primera lectura de The Strokes). Un compás es
dudoso con 3 o más emparejadas y al menos un 50 % de otra nota. Es una lista para mirar el PDF, no un
veredicto: puede ser un fallo de la app.

| | compases | dudosos | de ellos ±5 | dudosos en secciones con `altura_fiable` |
|---|---|---|---|---|
| The Strokes | 194 | 2 (189, 191; secciones que no entran) | 1 | 0 |
| Metric | 121 | 0 | 0 | 0 |
| Odisseo | 136 | 24 | 12 | 0 |
| I Am the Highway | 112 | 0 | 0 | 0 |
| Creep | 87 | 3 (ninguno en secciones que entran) | 1 | 0 |
| Dark Necessities | 108 | 54 (24 en secciones que entran) | 4 | 4 (99-102: compases que el lector leyó mal) |
| Hotel California | 120 | 19 (9 en secciones que entran) | 1 | 1 (96: compás que el lector leyó mal) |

- Validación en las 4 canciones nuevas (2026-11-28, umbrales sin reajustar): en las 7, ninguna nota de un
  compás dudoso entra con altura fiable. Los 5 compases dudosos de secciones con altura fiable son
  compases mal leídos (`compas_fiable` 0): sus notas no entran. Las de compases dudosos que entran solo
  con ritmo: Dark Necessities 260, Hotel 62, Odisseo 160.

- Los dos criterios (sección con hasta un 15 % de otra nota y compás dudoso) coinciden: ningún compás
  dudoso cae en una sección cuya altura se usa.
- Odisseo: los ±5 vienen en parejas cada 16 compases (9-10, 25-26, 41-42, 73-74, 89-90, 137-138), con
  +5 en el 100 % de las emparejadas. Apunta a una confusión de cuerda repetida en la referencia de
  Odisseo, que se leyó a mano. Sin comprobar en el PDF.
- Umbrales (3 y 50 %) propuestos con estas 3 canciones de desarrollo. No se han validado en otra.

## Lectura de las tabs nuevas (medido)

`leer_tab_ug.py` ampliado (las tres tabs anteriores salen idénticas; 64 tests pasan):
- silencio de semicorchea (dos puntos apilados, a 9-18 px; también si el punto de arriba queda pegado
  al palo y la plantilla ve un r8); un silencio partido en r8 + r16 cuenta como el más corto;
- silencio con puntillo (mancha de 3-6 px a 3-12 px a su derecha);
- barra corta de semicorchea pegada a una plica (tramo seguido de >= 8 px; Scar Tissue);
- puntillo en una nota con barra (mancha por encima de la zona de las barras).

Efecto, en compases que no suman 8 corcheas (lector antiguo -> nuevo): Hotel California 83 -> 5,
Dark Necessities 44 -> 12, Scar Tissue 59 -> 15. Además arregla compases que sumaban 8 por casualidad
con un error: I Am the Highway 85 compases (corchea con puntillo + semicorchea leída como dos corcheas;
mirado a ojo en c.5), Creep 4.

Lo que sigue sin leer: corchea con bandera y puntillo (Scar Tissue c.51), compases distintos de 4/4,
y los glifos de Give It Away. Esos compases quedan `compas_fiable = 0`; no se arreglan a mano.
Silencio de varios compases en mitad de la canción: Dark Necessities c.66 = 4 compases (leído en el PDF),
`--silencio 66=4`. Los de c.1-2 de Yellow, Highway y Scar Tissue van antes de la primera nota y los
absorbe la alineación.

Verificación contra el PDF (a ojo): Hotel California c.18, 23, 24, 81, 98, 112; Scar Tissue c.4, 5,
9, 51; Highway c.5; Dark Necessities c.23 y c.66. En todos el lector lee bien la cuerda y el traste.

## Alineación (medido)

1. Tempo global: histograma (`validar_umbral_ataque.ajustar`) y recta por mínimos cuadrados.
2. Por secciones (bloques de 8 compases): cada sección con su propio inicio y tempo (+-2 % del global),
   puntuando cuántos ataques de la tab tienen una nota del consenso de la misma clase de altura a +-70 ms.
   Se ancla en la sección más clara y se avanza a los dos lados con continuidad (cada sección empieza
   donde acaba la anterior, +-0.5 s). Gana la colocación junto a la predicción (<= 60 ms) salvo que una
   lejana cubra >= 1.15 veces más ataques. Cada colocación se afina con una recta sobre sus parejas.
3. Si una sección no encaja junto a la vecina: búsqueda a +-8 compases, nunca hacia atrás, aceptada solo
   con cobertura >= 60 % y contraste >= 1.3. En toda la canción no: con estribillos repetidos se iba a
   otra repetición (Hotel California c.33-40 a 52 s; Dark Necessities c.89-96 a 31 s).
4. Si nada encaja: `no_fiable` (no se inventa la correspondencia).

Comprobado con las tres de desarrollo (donde el tempo constante ya funcionaba): mismo resultado
(The Strokes 2029 filas que entran, antes 2029; Metric 2320, antes 2319; Odisseo 2001, antes 2317: dos
secciones de Odisseo quedan ahora `no_fiable` porque su altura no deja confirmar la colocación).

| | deriva con el histograma | deriva final | rango final entre secciones |
|---|---|---|---|
| The Strokes | 11.7 ms/min | -0.4 ms/min | 12 ms |
| Metric | 4.3 | 0.3 | 17 |
| Odisseo | -0.6 | -2.7 | 23 |
| I Am the Highway | 10.0 | 0.1 | 13 |
| Creep | -0.6 | -2.6 | 22 |
| Dark Necessities | -2.1 | 0.2 | 26 |
| Hotel California | 11.1 | -1.5 | 27 |

- Hotel California: la tab marca 73-74 bpm por secciones y la grabación no va a tempo fijo. Con tempo
  constante, varias secciones quedaban corridas una semicorchea (salían como `otra_nota` con +5/+7, los
  intervalos del riff). Con secciones: 11 de 16 entran. c.57-64 se recoloca 8 compases antes, en el hueco
  de c.49-56 (la tab tiene 8 compases que la grabación no toca ahí); desde c.65 todo encaja con
  contraste 2.6-8.
- Creep: c.1-40 encajan; desde c.41 nada encaja ni a +-8 compases, y al final la tab sigue con el stem
  en silencio. La tab y la grabación difieren en estructura; esas secciones quedan fuera.
- Dark Necessities: la alineación encaja (ritmo 70-97 %), pero la altura no: en c.23 la tab dice 5-3-5-5
  en G y la grabación toca otras notas (la tab simplifica el riff; lectura comprobada en el PDF). Entra
  para ritmo; altura fiable solo en 2 secciones.

## Control de calidad por sección (umbrales del 2026-11-25, sin reajustar con las canciones nuevas)

| umbral | valor | por qué |
|---|---|---|
| ataques de la tab donde el stem calla | <= 5 % | 0 % en las secciones con sonido de las tres de desarrollo; el fade out de The Strokes da 18-79 % |
| ataques de la tab con algún grupo (1-3 votos, cualquier altura) | >= 70 % | sección más baja que entraba en desarrollo: 75 % |
| MAD del desfase | <= 35 ms | máximo visto 31.8 ms |
| altura fiable: emparejadas con "otra nota" | <= 15 % | The Strokes y Metric 0-13 %; tramos malos de Odisseo 25-52 % |

Miden si la tab y el audio se corresponden, no si la app acierta. Solo cuentan compases fiables.

## Resultado (filas con `entra`)

| | secciones | entran | altura fiable | filas | coincide | octava | otra_nota | muerta | sobra | faltante | con altura fiable: coincide/octava/otra |
|---|---|---|---|---|---|---|---|---|---|---|---|
| The Strokes | 25 | 22 | 22 | 2029 | 951 | 1 | 40 | 0 | 1012 | 25 | 951/1/40 |
| Metric | 16 | 16 | 16 | 2320 | 545 | 18 | 30 | 2 | 1680 | 45 | 545/18/30 |
| Odisseo | 18 | 15 | 3 | 2001 | 516 | 55 | 184 | 47 | 1109 | 90 | 150/17/3 |
| I Am the Highway | 15 | 14 | 12 | 2965 | 499 | 43 | 52 | 0 | 2352 | 19 | 432/32/37 |
| Creep | 12 | 5 | 4 | 888 | 124 | 33 | 22 | 0 | 701 | 8 | 101/26/16 |
| Dark Necessities | 15 | 7 | 2 | 1345 | 305 | 2 | 142 | 100 | 700 | 96 | 121/0/1 |
| Hotel California | 16 | 11 | 9 | 1628 | 332 | 111 | 71 | 0 | 1009 | 105 | 289/106/27 |
| total | 117 | 90 | 68 | 13176 | 3272 | 263 | 541 | 149 | 8563 | 388 | 2589/200/154 |

## Suposiciones y límites

- "Sección" = bloque de 8 compases de la tab, no la sección musical.
- La alineación supone que la tab y la grabación van en el mismo orden; una sección se recoloca como
  mucho 8 compases. Diferencias mayores quedan `no_fiable`.
- Aceptar una sección por continuidad con solo el ritmo (sin la altura) es necesario cuando la altura de
  la tab no vale (Odisseo, Dark Necessities), pero en un riff de notas iguales no distingue una corchea
  de la siguiente: ahí la continuidad es el único dato. Por eso la ventana es de 60 ms (media corchea a
  165 bpm = 91 ms).
- Odisseo y Dark Necessities: sus etiquetas de altura casi no valen (3 y 2 secciones).
- Las `sobra` son sobre todo grupos de 1 voto y duplicadas que la app junta después.
- Scar Tissue (prueba) se usó para mejorar el lector antes del sorteo definitivo: ver `separacion.md`.
- `notas.csv` y `referencia*.json` llevan cuerda, traste y posición de cada nota de la tab (como los
  `referencia.json` que ya estaban en el repositorio). Los PDF (`tabs oficiales/`) y el audio no van.
