# Mejoras a futuro

Pendientes detectados y no hechos. Cada uno dice qué pasa hoy, qué haría falta y cómo medirlo.
Historial de lo ya hecho: `mediciones/bucle/registro.md`.

## Ritmo y compás (math rock, grabaciones en vivo)

Medido el 2026-11-25 (`herramientas/medir_compases.py`, ver `mediciones/bucle/registro.md`, "Compases" y
"Compases: pulso y primer tiempo"). Con el pulso amplio y el primer tiempo por cambios de nota: compases
exactos 99-100 % en The Strokes, Metric e I Am the Highway, 95 % en Odisseo. Pendiente:
- Octava: Dark Necessities y Hotel salen al doble de la tab (cada compás de la tab son 2 de la app, con
  las barras en su sitio). Ni los cambios de nota ni bombo/caja la deciden en las 7 canciones; la tab
  elige una convención. Medir con más canciones de semicorcheas antes de tocarlo.
- Tempo por tramos: hecho (`pipeline.tempo_map`). Creep pasa de 0 a 82 % de compases exactos con el
  stem de batería de n8n y a 56 % sin él (notas del bajo, flujo de YouTube). Pendiente: que la app
  separe también la batería con su Demucs (hoy `--two-stems=bass`) para tenerla sin n8n.
- Largo del compás: los cambios de nota distinguen 6 de 8 corcheas (Sparks 6/8 sí; las 7 en 4/4 sí).
  Falta que la app acepte compases de otro largo (`SLOTS = 16` fijo en `pipeline.py` y
  `static/tabcore.js`).

La app solo está probada con grabaciones de estudio en 4/4 y con tempo estable (Odisseo). El formulario
de n8n lo avisa. Lo siguiente sale de cómo está hecho el código, no de haberlo probado con math rock.

| situación | qué pasa hoy |
|---|---|
| Altura y momento de cada nota | Bien: Basic Pitch y los tiempos reales no dependen del compás. |
| Compás impar con tempo fijo (7/8, 5/4) | La rejilla de semicorcheas sirve, pero los compases se parten cada 16 (`SLOTS = 16`, 4/4): las barras quedan mal. |
| Cambios de compás | Igual, peor: las barras se descuadran en cada cambio. |
| Cambios de tempo | Tempo por tramos (`tempo_map`, ventanas de 16 s): sigue derivas lentas (Creep). Un cambio brusco de tempo no está medido. |
| Tresillos y quintillos | No caben en la rejilla de semicorcheas: se redondean o chocan con la vecina. |

Ni el puntaje de la auto-mejora ni las métricas por tiempo real lo ven: cada nota queda a menos de media
semicorchea de su hueco. La métrica `rejilla` del evaluador sí, si hay tab oficial.

Qué haría falta, de menos a más esfuerzo:

1. Rejilla por tramos: seguir los golpes de `beat_track` en vez de un paso fijo, o `tempo_peaks` por
   secciones. Resuelve los cambios de tempo.
2. Detectar el compás (seguimiento de tiempos fuertes; probablemente una dependencia nueva como
   `madmom`). Resuelve compases impares y cambios de compás.
3. Rejilla de tresillos opcional.

Cómo medirlo: una canción de math rock con su tab oficial, pasada a `referencia.json` como la de Odisseo.
Primero se mide cómo sale hoy con `herramientas/evaluar_a_ciegas.py`, después se cambia el código.

## Lector de tabs oficiales (`herramientas/leer_tab_ug.py`)

Probado con dos PDF de Ultimate Guitar (Odisseo y The Strokes). Lo que no cubre:

- Banco de plantillas hecho con esas dos tabs: no tiene la cifra 6. Una tab con un 6 da el aviso
  "glifo no reconocido"; se arregla agregando su plantilla a `herramientas/ug_plantillas.npz`.
- Silencio de varios compases: el número grande de encima no se lee y cuenta como 1 compás (aviso).
- Nota entre paréntesis ligada desde el compás anterior (Metric, 2026-11-25): dentro del compás se lee
  bien como ligadura ("2⌒(2)"), pero un "(3)" justo después de la barra se lee como ataque nuevo. Una
  nota ligada durante muchos compases (Intro 1 de Metric, "(0)" 15 compases) además junta compases: los
  avisos "suma N corcheas en vez de 8" lo delatan. Hoy se corrige a mano
  (`mediciones/Metric_Black Sheep/corregir_referencia.py`).
- Slide ligado (arco encima Y raya corta "5/7" debajo): se lee como hammer-on porque manda el arco
  (Metric: 12 casos, c.45, 49, 50... del PDF; el mismo 3->5 sí sale como slide en c.130 y 134). Hoy se
  corrige a mano en `corregir_referencia.py`. Arreglo: si hay raya bajo el arco, es slide.
- Cifra que toca la raya de un slide que sale hacia el compás siguiente ("10\"): aviso "glifo no
  reconocido '10?'" y la nota queda como ligadura (Metric c.36 y c.40). Si el aviso es "'?'" a secas en
  otra cuerda, suele ser solo la raya y el contenido está bien (Metric c.80, 84, 88).
- Compás fijo en 4/4; sin tresillos ni cambios de compás (avisa si un compás no suma 8 corcheas).
- Hammer-on / pull-off (arco entre trastes distintos de la misma cuerda): sin probar, ninguna de las
  dos tabs los tiene (en The Strokes quedan 1 h y 1 p en las dobles cuerdas del final, probablemente
  slides mal leídos). Prioridad baja: el usuario indica que en bajo se usan poco.
- Slides: corregido el 2026-11-23 (barra en el cruce, rayas largas, salto de renglón). Una raya que
  cruza dos dobles cuerdas a la vez puede quedar como h/p en la segunda voz.
- Dobles cuerdas: se leen (The Strokes c.172-198), pero el evaluador todavía no compara la segunda voz
  ni la cuerda/traste (digitación).

## Slides en la app

La app no detecta slides. Detector de deslizamiento de f0 (corrida monótona de pyin, recorrido >= 2.6
semitonos): elegido con The Strokes y Odisseo, NO generaliza a Metric (0/18; registro, "Slides: detector
validado en Metric", 2026-11-25; 0/30 con la referencia corregida). Los slides de The Strokes son lentos (0.1-0.3 s) y se ven en la f0; los
de Metric son rápidos y la f0 salta como en un cambio de nota normal. Tampoco sirve la falta de golpe en
la nota de llegada: la mayoría de los slides llegan con golpe. Hace falta otra señal (por ejemplo, el
espectro entre las dos notas, o que la nota de partida no se apague antes de la llegada).
Luego: quitar las notas intermedias falsas dentro del slide y dibujar la raya en el PDF (y `/` `\` en el
texto, como UG).

## Hammer-on / pull-off en la app

Las 'h'/'p' que la app dibuja (`legato_flags`: cambio de altura sin golpe nuevo, `attack_ratio < 1.3`)
son casi todas falsas: Odisseo 155 marcas y su tab no tiene ninguna; Metric 123 y The Strokes 42 donde la
tab no marca técnica (2026-11-25). Apagadas el 2026-11-25 (`pipeline.MARCAR_LIGADOS = False` y el mismo
interruptor en `static/tabcore.js`). Para volver a encenderlas hace falta un detector validado en las
tres canciones. Pendiente: `legato_flags` todavía decide cuerda/traste (un ligado fuerza la misma
cuerda) con esas mismas banderas; medir si la digitación mejora sin ellas cuando el evaluador compare
cuerda/traste.

## Notas que faltan (2026-11-28, `mediciones/faltan/`, sección "Dónde se pierde cada `faltan`" del registro)

- Siguiente candidata: repeticiones de la misma nota que Basic Pitch funde en una nota larga (148 de 401
  `faltan` en Odisseo, The Strokes y Metric; ninguna etapa posterior las recupera). Ya probado sin éxito:
  umbrales de Basic Pitch en toda la canción, rescate por `attack_ratio` y por envolvente. Sin probar:
  picos de la activación de ataque de Basic Pitch dentro de cada nota larga. Medir primero si separan
  las repeticiones reales de las falsas, con el criterio fijado antes (iteración de `LOOP.md`).
- Segunda: la auto-mejora pierde 39 notas al cambiar `min_len`, `consensus_tol` y `merge_window` (32 en
  Metric). Sin medir cuál de los tres.

## Duraciones

Sesgo de -1 semicorchea corregido en parte el 2026-11-25 (`pipeline.FIN_ADELANTO`). Duraciones exactas:
The Strokes 69.2 %, Odisseo 60.0 %, Metric 41.8 %. Lo que queda viene sobre todo de ataques perdidos o
añadidos: el ataque siguiente decide dónde se corta la nota. Mejora con la detección de ataques, no con
el fin.

Notas seguidas de silencio (staccato; Metric tiene 110, todas corcheas en la tab): la app acierta solo
36-42. El fin real de una nota apagada no cae cerca de la figura escrita, así que redondearlo no sirve:
sale semicorchea + silencio largo, o corchea con puntillo que se come el silencio. Idea: si la nota no
llega al ataque siguiente, escribir la figura más probable (corchea si cabe) en vez del fin redondeado.
Ojo con las canciones con semicorcheas staccato reales. Elegir la regla con dos canciones y validarla en
la tercera.

Segundos ataques a media corchea (Metric: 73 `sobran` fuera de la rejilla con la misma altura que la nota
anterior, ~0.12-0.17 s después): misma familia que las notas partidas. Ver "Notas partidas" en
`mediciones/bucle/registro.md`.

## Evaluación

- Filtro de notas aprendido con las tabs: abandonado tras dos intentos (005 y 006 en
  `mediciones/bucle/registro.md`). Gana a la regla de votos sobre los grupos del consenso, pero de punta
  a punta empeora la tab. No repetirlo sin medir sobre la tab final en vez de sobre los grupos.

- La mezcla completa no es determinista: el Demucs de la app (`htdemucs`) aplica un desplazamiento al
  azar y la misma configuración da tabs distintas. Fijar la semilla permitiría evaluar también el camino
  de la mezcla (`--mezcla`). Además el flujo n8n separa con `htdemucs_ft` (M02) y la app con `htdemucs`.
- Arreglado el 2026-11-28: `selfimprove.prior_params` desempataba la moda de `clean` por el orden de un
  `set` (cambiaba con el hash de cada proceso). Ahora `_moda`: en un empate, la limpieza menos destructiva.
  Sin medir: si esa regla es la mejor. No hay medición de `clean` por nivel contra una tab oficial.
- Rendimiento (2026-11-28, tras quitar los 2 cuellos de botella, ver "Rendimiento" en el registro): lo
  que queda es de librerías. Posibles ahorros sin cambiar de lenguaje y sin medir aún: guardar los
  espectros de `audit_notes` entre intentos de la auto-mejora (mismas notas y mismo audio; unos 6 s), y
  repartir las 3 corridas de Basic Pitch del consenso en paralelo (unos 30 s, más memoria).
- `herramientas/rastrear_notas.py` y `herramientas/medir_estribillos.py` tienen fijados 165 bpm y el
  compás 17 de The Strokes: solo sirven para esa canción.
- El puntaje casi no ve la octava: `chroma` (0.35), `onset_f1` (0.35) y `envelope` (0.15) no distinguen
  octavas; solo `cqt` (0.15). Los errores de octava dependen de `clean`, que se elige por ritmo.

## Conjunto de datos de entrenamiento (2026-11-25: 7 canciones de entrenamiento y 3 de prueba, `mediciones/dataset/`)

- Lector sin resolver (esos compases quedan fuera, no se arreglan a mano): corchea con bandera y
  puntillo (Scar Tissue c.51), compases distintos de 4/4 (Sparks 6/8, Master of Puppets 11/16), los
  glifos de Give It Away (108 desconocidos), el número de un silencio de varios compases (se pasa a mano
  con `preparar_referencia.py --silencio`).
- Alineación: una sección se recoloca como mucho +-8 compases; Creep desde c.41 queda fuera (estructura
  distinta de la grabación). Buscar en toda la canción no sirve (va a otra repetición del estribillo).

### Notas de la revisión inicial (2026-11-25, antes de tener las tabs nuevas)

Idea: una fila por nota detectada (duración, amplitud, ataque, votos en las corridas 1.0/0.8/0.5) con su
etiqueta según la tab oficial (coincide / sobra / otra octava) y las notas de la tab no detectadas como
faltantes; 3 canciones apartadas como prueba final.

- Bloqueo: solo hay 3 canciones con tab oficial (The Strokes, Odisseo, Metric), las 3 en PDF de Ultimate
  Guitar. Ningún Guitar Pro ni MusicXML en el proyecto, Descargas, Escritorio ni Documentos. Las otras 7
  carpetas de `projects/` solo tienen la tab que genera la app. Apartar 3 de prueba deja 0 para entrenar.
- Las 3 ya no sirven como prueba final limpia: con ellas se fijaron y validaron umbrales (`FIN_ADELANTO`,
  slides 2.6 st, `faltan_stem_mudo` -20 dB, decisiones de h/p).
- La altura de la tab de Odisseo no es fiable en varios tramos: ahí la etiqueta "otra octava" no vale.
- Lo que sí hay: `corridas.json` guarda cada velocidad por separado (inicio, fin, midi, amplitud) para
  The Strokes y Odisseo; `pipeline.detect_consensus(..., return_runs=True)` lo da para las demás;
  `pipeline.attack_ratio` da el ataque; `leer_tab_ug.py` da cuerda/traste/posición. Las 3 alinean con
  tempo constante sin deriva. `leer_tab_ug.py` no expande repeticiones y solo lee 4/4; no hace falta
  `pyguitarpro` mientras no haya archivos Guitar Pro.
- Para que sea viable hacen falta más canciones con tab oficial (mejor en Guitar Pro), que nunca se
  hayan usado para ajustar nada.
- Pendiente para canciones nuevas: la alineación por secciones solo corrige desfases de hasta 60 ms;
  no busca una sección en otro sitio (repeticiones escritas una vez) ni cambios de tempo grandes. Esas
  secciones quedarían fuera por el control de calidad. Si una canción nueva lo necesita, buscar cada
  sección en toda la canción con el tempo local.

## Seguridad (solo si deja de ser local)

- La app no valida la cabecera `Host` ni el `Origin`. Una página abierta en el navegador puede mandar
  peticiones a `127.0.0.1` (CSRF; con DNS rebinding, también leer las respuestas). Arreglo: aceptar solo
  `127.0.0.1`, `localhost` y `host.docker.internal`, y rechazar `Origin` ajeno en lo que no sea GET.
- `requirements.txt` no fija versiones: generar `requirements-fijo.txt` con hashes (`Dockerfile` e
  `iniciar.bat` ya lo usan si existe) y revisarlo con `pip-audit`.
