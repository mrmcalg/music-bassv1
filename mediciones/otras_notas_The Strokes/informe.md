# Notas que no aparecen en la tab oficial: The Adults Are Talking (2026-11-15)

Herramienta: `herramientas/medir_otras_notas.py` (solo mide; no cambia auditoria, detector ni auto-mejora).
Python: `.venv\Scripts\python.exe`. Tab analizada: la de `project.json` (version sin la regla del tercer armonico).
Datos completos: `datos.json`. Escucha: `escucha.wav` + `marcas_audacity.txt`.

## 0. Correccion de la premisa (medido)

La medicion anterior (`../tercer_armonico.md`, seccion The Strokes) leyo toda la tab oficial en la cuerda D.
Eso era falso. Leyendo la posicion de los numeros en el pentagrama (analisis de pixeles del PDF):

| compases | seccion | cuerda | alturas en la tab |
|---|---|---|---|
| 3-15 | intro | D | F2 G2 A#2 C3 |
| 17-56 | verso 1 | A | F2 D2 E2 (trastes 8, 5, 7) |
| 57-72 | estribillo | D | F2 G2 A#2 C3 |
| 73-112 | puente 1 + verso 2 | A | F2 D2 E2 |
| 113-168 | estribillo, puente 2, outro | D | F2 G2 A2 A#2 C3 |
| 169-198 | final | dobles cuerdas | sin analizar |

D2 y E2 SI estan en la tab: son el traste 5 y 7 de la cuerda A en versos y puente 1.
Con el mapa correcto (por altura, tiempo alineado, 1 compas de margen en cada borde de seccion):

| | sin regla | con regla |
|---|---|---|
| nota como en la tab | 944 | 690 |
| misma nota, otra octava | 1 | 51 |
| otra nota | 40 | 30 |
| fuera de las secciones (bordes, final) | 104 | 75 |

Las 40 "otra nota" sin regla: G#2 17, B2 9, F#2 6, A2 5, D2 2, C4 1. D2/E2 fuera de su sitio: solo 2.
El "techo de 348" del enunciado venia de la lectura equivocada; no hay un problema grande de D2/E2.

## 1. Alineacion en el tiempo (medido)

Fragmentos inequivocos: corcheas seguidas, una altura por compas, cuerda A (8 = F2, 5 = D2):
verso 1 (c. 17-28), puente 1 (c. 73-88), verso 2 (c. 93-104). 320 corcheas de referencia.

Ajuste: tempo constante, corchea i en T + i*P, voto por histograma; tolerancia 70 ms (la de `_onset_f1`).
- Resultado: 165.0 bpm (el de la tab), compas 17 en 24.515 s.
- El desfase mediano de nuestras notas frente a la rejilla es -34, -35 y -38 ms en los tres fragmentos: no hay deriva entre el compas 17 y el 104.
- Segundo pico: 166.05 bpm, 283 votos frente a 319. Cae en la misma colocacion de compases en el puente y el verso 2 y corre 3 corcheas el verso 1. Con el primero coincide mucho mas (abajo), asi que la alineacion es fiable.

| fragmento | referencia | nuestras | coinciden | sobran | faltan | sobran por nota |
|---|---|---|---|---|---|---|
| verso 1 | 96 | 96 | 88 | 8 | 8 | D2 7, F2 1 |
| puente 1 | 128 | 135 | 124 | 11 | 4 | D2 7, F2 4 |
| verso 2 | 96 | 93 | 89 | 4 | 7 | D2 3, F2 1 |
| total | 320 | 324 | 301 | 23 | 19 | D2 17, F2 6 |

Ninguna nota a tiempo con otra altura ni con otra octava. Ninguna E2 sobrante (E2 no esta en estos fragmentos).

Rasgo comun de las 23 sobrantes:
- 22 de 23 tienen la MISMA altura que la corchea de la tab mas cercana.
- Esa corchea casi siempre YA tiene su nota nuestra emparejada (falta solo en 1 de 23).
- Estan a 45-90 ms de esa corchea (antes o despues).
Es decir: casi todas son un segundo ataque de la misma nota, pegado a una nota que si coincide.

## 2. Caracterizacion (medido)

Grupos: coinciden (301), D2/E2 sobrantes en los fragmentos (17), resto de sobrantes (6, todas F2),
y D2/E2 en secciones de cuerda D (2, compas 152; solo por altura, sin ritmo).

| medida | coinciden (mediana) | D2/E2 sobrantes (mediana) | AUC sobrantes vs coinciden |
|---|---|---|---|
| duracion (Basic Pitch, s) | 0.174 | 0.074 | 0.014 |
| amplitud Basic Pitch / tipica | 0.99 | 0.98 | 0.47 |
| RMS 0-100 ms / tipico (dB) | +1.3 | +0.2 | 0.28 |
| ataque (`attack_ratio`) | 1.25 | 0.99 | 0.35 |
| con ataque propio (>= 1.3) | 135/301 (45 %) | 4/17 (24 %) | |
| empieza con otra nota sonando | 0/301 | 0/17 | |

AUC: probabilidad de que una sobrante tenga un valor mayor que una coincidente (0.5 = no se separan).
- Duracion: se separan del todo. Sobrantes 0.045-0.111 s; coincidentes 0.059-0.36 s, cuartil 25 = 0.157 s.
- Amplitud: no se separan. Las sobrantes son tan fuertes como la nota tipica.
- Ataque: poca separacion. Ademas la medida discrimina poco en esta cancion: solo el 45 % de las notas correctas pasa el umbral 1.3.
- Solape: ninguna nota de ningun grupo empieza mientras suena otra de distinta altura. La linea es monofonica.
- Las 2 D2 del compas 152 son mas flojas (RMS -5.6 y -6.7 dB) y estan a 88 ms una de otra.

"Solape" = otra nota auditada, de distinta altura, que empezo al menos 30 ms antes y sigue al menos 50 ms despues.

## 3. Hipotesis

| | lo que esperaria | lo que dan los datos | veredicto |
|---|---|---|---|
| (a) resonancia por simpatia | flojas, sin ataque, solapadas con otra nota | amplitud normal, 0 solapes, 13/17 sin ataque (pero 55 % de las correctas tampoco lo tiene) | no la apoyan |
| (b) fuga de otro instrumento | nota en el stem "other" a la misma altura y momento | 1/17 (6 %) frente a 35/301 (12 %) en las correctas; a la octava de arriba 11/17 (65 %) frente a 190/301 (63 %), igual que la tasa base | no la apoyan |
| (c) notas reales que la tab no recoge | fuertes y con ataque propio | fuertes si; con ataque solo 4/17; muy cortas | sin decidir |

- E2: no aparece ninguna E2 sobrante, asi que la parte de E2 de (a) no se pudo probar.
- (b): la guitarra dobla el riff una octava arriba en casi toda la cancion; eso explica el 63-65 % y no distingue grupos.
- (c) frente a un artefacto del detector: los datos no bastan. Una nota de adorno real (un segundo golpe rapido de pua) y un ataque partido en dos por Basic Pitch dan lo mismo en estas medidas: misma altura, a menos de una semicorchea, corta, fuerte.

Suposicion, no medida: lo mas parecido a los datos es un ataque duplicado (detector o consenso a varias velocidades), no una nota distinta. Para distinguirlo habria que ver si la nota aparece en la corrida a 1.0x sola o solo tras el consenso; esta medicion no guarda las corridas por separado.

## 4. Escucha

- `escucha.wav`: izquierda el bajo original (stem, mono), derecha la tab sintetizada de `project.json`; 22050 Hz, 16 bits.
- `marcas_audacity.txt`: 10 marcas (Archivo > Importar > Etiquetas). Repartidas entre los casos: con y sin ataque propio, con y sin nota en "other", verso 1, puente 1 y las 2 D2 del compas 152. No hay casos con solape porque no salio ninguno.
- No se juzga si son correctas.

## Limites

- Paso 1 cubre 320 corcheas de la cuerda A; no prueba la cuerda D ni los compases con silencios (versos con traste 7, estribillos).
- La tab oficial es la referencia; si simplifica adornos, (c) seria cierta y no se veria como error de la tab.
- El tempo constante se extrapola fuera de los fragmentos para la clasificacion por altura; por eso hay 1 compas de margen y 104 notas quedan fuera.
- `attack_ratio` usa 25 ms despues del inicio; en notas de 45-90 ms con otra nota de la misma altura justo antes, la ventana "antes" puede caer dentro de la nota anterior.
- Una sola cancion; 17 notas en el grupo principal.
- Los wav de `_trabajo_bajo/` y `_trabajo_other/` y `escucha.wav` no van al repo.

---

# Rastreo por etapas y arreglo propuesto (2026-11-15, segunda parte)

Referencia: la tab oficial es la verdad; lo que no esta en ella es error y lo que falta tambien.
Alineacion validada: 165 bpm, compas 17 en 24.515 s, tolerancia 70 ms, fragmentos c. 17-28, 73-88, 93-104.
Herramienta: `herramientas/rastrear_notas.py` (solo mide). Datos: `corridas.json` (las tres corridas y el
consenso), `rastreo.json`. Antes de rastrear se comprueba que el consenso de las corridas guardadas es
identico al que produjo la tab de `project.json` y que la copia del agrupado reproduce `consensus_notes`.

## Paso 1: origen de las 23 sobrantes (medido)

Cada nota de una corrida pertenece a un solo grupo del consenso. Para cada sobrante se mira el grupo de
la sobrante y el de su vecina (la nota de la misma altura que si coincide con la tab, a 45-90 ms):
si una corrida aporta a los dos grupos, esa corrida suelta ya da las dos notas.

| origen | sobrantes |
|---|---|
| la corrida 1.0x ya da las dos notas (detector) | 12 |
| 1.0x da una sola; 0.8x y 0.5x dan las dos (detector en las lentas + voto 2 de 3) | 11 |
| ninguna corrida da las dos (las crea la fusion) | 0 |

Corridas en el grupo de la sobrante: 1.0x+0.8x+0.5x en 15, 0.8x+0.5x en 7, 1.0x+0.5x en 1.

Conclusion medida: todas nacen en el detector (Basic Pitch da dos ataques para una nota). La fusion no
las crea; las deja pasar cuando dos corridas coinciden en el error.
Se descarto exigir el voto de la corrida 1.0x: en los fragmentos quitaria 7 sobrantes pero tambien
15 de las 301 notas que coinciden (sus grupos no tienen voto de 1.0x).

## Paso 2: las 19 que faltan (medido)

| donde se pierde | faltantes |
|---|---|
| ninguna corrida la detecta | 2 (c. 18 corchea 5, c. 74 corchea 3; ambas F2) |
| consenso: solo la ve la corrida 0.5x (1 voto) | 3 |
| auditoria, regla de duplicadas | 12 |
| cuantizacion: una sobrante cae en la misma semicorchea y es mas fuerte | 2 |

Las 12 de la auditoria: la nota anterior de la misma altura termina entre 2 y 52 ms DESPUES de que
empiece la faltante (en una, la siguiente empieza 43 ms antes de que termine la faltante). La regla de
duplicadas lo toma como "misma nota sonando a la vez" y borra la mas floja.
Ese solape lo crea el consenso: ninguna corrida suelta tiene dos notas seguidas de la misma altura que
se pisen (0 de 1332, 0 de 1489, 0 de 1923); el consenso si (216 de 1480 pares), porque toma la mediana de
los inicios y la de los finales por separado y las notas consecutivas vienen de corridas distintas.
Tomar el final del mismo miembro que da el inicio no lo arregla (378 solapes).

## Paso 3: las 17 G#2 fuera de la tab (medido sobre la tab; lectura visual de los compases)

Las 17 caen al final del compas (corchea 6.1 a 7.3), en tramos de cuerda D. Dos estan en el c. 164.

| compas | tab en ese momento | luego | G#2 frente a la nota de la tab |
|---|---|---|---|
| 6, 14, 60, 132, 148, 156, 164 (x2) | C3 (traste 10) con slide hacia abajo | F2 (3) | -4 semitonos |
| 12, 66, 122, 138, 162 | G2 (traste 5) con slide hacia arriba | C3 (10) | +1 semitono |
| 62, 158, 166 | F2 (traste 3) con slide hacia arriba | A#2 (8) | +3 semitonos |
| 160 | A2 (traste 7), sin slide | G2 (5) | -1 semitono |

En 16 de 17 hay un slide en la tab justo ahi y G#2 (traste 6) queda entre la nota de salida y la de llegada.
Suposicion, no medida: son el paso del slide por el traste 6. La tab no escribe esas notas, asi que
son error.

## Paso 4: arreglo propuesto (probado en copias; NO integrado)

Causa clara solo para las 12 faltantes de la auditoria. Arreglo dirigido a esa causa, en
`consensus_notes`: despues de fusionar, si la siguiente nota de la misma altura es otro ataque (empieza
a mas de `CONSENSUS_TOL` = 80 ms) y la cola de la anterior la pisa como mucho `CONSENSUS_TOL`, se recorta
ese final al inicio de la siguiente. Devuelve al consenso la propiedad que ya cumple cada corrida suelta.
No borra ninguna nota; los solapes mayores (duplicados de verdad) siguen llegando a la regla de duplicadas.
Las sobrantes (detector) y las G#2 (slides) no tienen arreglo propuesto: la causa no es clara o no es
del consenso.

Prueba: copias de `pipeline.py`/`selfimprove.py`/`learned_params.json` (scratchpad), mismas corridas
guardadas, consenso + auto-mejora como la app. La copia base reproduce exactamente la tab de `project.json`.
Con el arreglo la auto-mejora eligio `min_len` 0.08 en vez de 0.04; por eso hay dos filas: la del flujo
real y otra con los parametros base fijos, que aisla el efecto del arreglo.

Fragmentos (320 corcheas):

| | coinciden | sobran | faltan |
|---|---|---|---|
| antes (`project.json`) | 301 | 23 | 19 |
| arreglo, parametros base fijos | 313 | 29 | 7 |
| arreglo, auto-mejora (`min_len` 0.08) | 315 | 10 | 5 |

Por fragmento (antes / fijos / auto-mejora), coinciden-sobran-faltan:
verso 1 88-8-8 / 93-9-3 / 94-3-2; puente 1 124-11-4 / 126-13-2 / 126-5-2; verso 2 89-4-7 / 94-7-2 / 95-2-1.

Cancion entera, clasificacion por altura (tramos de cuerda D y A, 1 compas de margen):

| | como en la tab | otra octava | otra nota | fuera de secciones | puntaje |
|---|---|---|---|---|---|
| antes | 944 | 1 | 40 | 104 | 0.8346 |
| arreglo, parametros fijos | 1022 | 1 | 39 | 109 | - |
| arreglo, auto-mejora | 947 | 1 | 21 | 105 | 0.8454 |

Esta clasificacion solo mira la altura: una sobrante de la altura correcta cuenta como "como en la tab".
No mide precision; la tabla de fragmentos si.

La Pesca (sin tab de referencia; corridas nuevas con el `.venv`, mismo consenso para base y arreglo):
la auto-mejora elige los mismos parametros en los dos casos (`clean` normal, `min_len` 0.08).
Notas 448 -> 467: 19 nuevas, 0 perdidas, todas en la voz principal; su vecina mas cercana de la misma
altura esta a 99 ms o mas. Duplicadas quitadas por la auditoria 55 -> 34. Puntaje 0.6838 -> 0.6984.
No se puede decir si esas 19 son correctas sin una referencia; si se puede decir que no se pierde ninguna nota.

## Que es medido, que es suposicion, limites

- Medido: origen por corrida de cada sobrante, etapa de perdida de cada faltante, solapes por corrida
  y en el consenso, tablas antes y despues, cambios en La Pesca.
- Lectura visual: la nota de la tab en cada compas con G#2 y los slides (PDF a 200 ppp).
- Suposicion: que las G#2 son el paso del slide; que las 6 sobrantes de mas con parametros fijos son
  ataques dobles que antes la regla de duplicadas quitaba de rebote.
- Limites: una cancion con referencia; 320 corcheas de la cuerda A; La Pesca solo prueba que no se
  pierden notas, no que las nuevas sean correctas. El cambio de `min_len` de la auto-mejora mezcla dos
  efectos en el flujo real. El puntaje no distingue octavas ni sirve como verdad.

---

# Control: separar el arreglo del cambio de `min_len` (2026-11-16)

Mismas corridas (`corridas.json`), parametros fijos `clean` suave, `bpm` None, `min_amp` 0.25,
`legato_ratio` 1.3; solo cambian el arreglo y `min_len`. La base con 0.04 reproduce exactamente la
tab de `project.json` (1085 notas, misma auditoria) y el arreglo con 0.08 fijo reproduce su corrida
con auto-mejora (1074 notas, misma auditoria).

Fragmentos (320 corcheas):

| arreglo | `min_len` | coinciden | sobran | faltan |
|---|---|---|---|---|
| no | 0.04 | 301 | 23 | 19 |
| no | 0.08 | 300 | 7 | 20 |
| si | 0.04 | 313 | 29 | 7 |
| si | 0.08 | 315 | 10 | 5 |

Cancion entera por altura (no mide precision):

| arreglo | `min_len` | como en la tab | otra octava | otra nota | fuera |
|---|---|---|---|---|---|
| no | 0.04 | 944 | 1 | 40 | 104 |
| no | 0.08 | 872 | 1 | 22 | 100 |
| si | 0.04 | 1022 | 1 | 39 | 109 |
| si | 0.08 | 947 | 1 | 21 | 105 |

Conclusiones (medido):
- Los efectos se separan y se suman. El arreglo recupera faltantes (19 -> 7); `min_len` 0.08 quita
  sobrantes (23 -> 7, los ataques dobles cortos). Ninguno de los dos solo llega a 315-10-5.
- `min_len` 0.08 sin arreglo pierde 1 coincidente en los fragmentos, pero 72 notas de altura correcta
  en la cancion entera; con arreglo pierde 75. Esta clasificacion no dice si eran notas reales o dobles.
- Las G#2 de los slides bajan de 17 a 9 solo por `min_len` 0.08.

---

# Estribillos de cuerda D (2026-11-16)

Herramienta: `herramientas/medir_estribillos.py` (solo mide). Ritmo leido del PDF: compas impar en las
corcheas {0,2,3,4,6,7}, compas par en {0,2,3,5,6,7}; alturas en ciclo de 8 compases 5 5 10 10 3 3 8 8
en cuerda D. Fragmentos c. 58-71 y c. 113-127 (174 notas). Misma alineacion que los versos; el desfase
mediano sale -19/-20 ms (estribillo 1) y -32/-35 ms (estribillo 2), como en los versos (-34 a -38 ms).
`project.json` da lo mismo que la base 0.04.

| arreglo | `min_len` | coinciden | otra nota | sobran | faltan |
|---|---|---|---|---|---|
| no (app) | 0.04 | 127 | 16 | 54 | 31 |
| no | 0.08 | 125 | 11 | 37 | 38 |
| si | 0.04 | 138 | 16 | 58 | 20 |
| si | 0.08 | 138 | 11 | 39 | 25 |

Conclusiones (medido):
- El arreglo con `min_len` 0.08 mejora a la app en las cuatro columnas tambien en cuerda D.
- `min_len` 0.08 tiene un coste: con arreglo pierde 5 notas reales de 174 (faltan 20 -> 25) y quita
  19 sobrantes (58 -> 39).
- Los estribillos encajan peor que los versos en todas las variantes (39-58 sobrantes).

## Donde caen sobrantes y faltantes en los estribillos (medido)

Misma herramienta. Cada sobrante se coloca en la rejilla de corcheas alineada; "hueco de negra" es la
corchea que la tab deja vacia porque la nota anterior es una negra. La tab es la verdad: lo que no
esta en ella es error.

| caso | app (`project.json`) | arreglo + 0.08 |
|---|---|---|
| sobra: hueco de negra, misma altura que la nota anterior | 17 | 19 |
| sobra: fuera de la rejilla (> 70 ms de toda corchea) | 16 | 13 |
| sobra: corchea ya ocupada, misma altura (ataque doble) | 16 | 6 |
| sobra: corchea de la tab, otra altura | 5 | 1 |
| falta: corchea 7 (ultima del compas, donde empieza el slide) | 7 | 10 |
| falta: corchea 3 | 10 | 6 |
| falta: resto de corcheas | 14 | 9 |

Conclusiones (medido):
- El arreglo + 0.08 quita casi todos los ataques dobles (16 -> 6), el fallo de los versos.
- El fallo principal que queda en cuerda D es otro: la negra de la tab sale partida en dos ataques de
  la misma altura (19 de 39 sobrantes). En los versos no se ve porque alli todo son corcheas seguidas.
- Segundo foco: faltantes en la corchea 7, junto a los slides de final de compas (10).
- No se sabe aun en que etapa nace la negra partida (detector, consenso o auditoria); es el siguiente
  rastreo.

## Rastreo por etapas de los fallos de los estribillos (medido, codigo de `main`)

Herramienta: `herramientas/rastrear_estribillos.py` (solo mide). Rehace `build_result` con el
pipeline actual y los parametros de la auto-mejora (`clean` suave, `min_len` 0.08), guarda cada
etapa y comprueba que da la misma tab que `build_result` (1074 notas, misma auditoria; los inicios
se comparan con 1 ms de margen porque `times` guarda 3 decimales). Datos: `rastreo_estribillos.json`.

### Negras partidas (19)

| origen | negras |
|---|---|
| detector: la corrida 1.0x ya da la negra en dos notas | 16 |
| detector solo en la corrida 0.8x | 1 |
| ninguna corrida la parte (la crea el consenso) | 2 |

En la corrida 1.0x las dos mitades son contiguas: la primera termina justo donde empieza la segunda.
Por eso se probo que rasgo las separa de las corcheas repetidas reales (las dos notas son corcheas
distintas de la tab; versos y estribillos), en la corrida cruda 1.0x:

| rasgo | corcheas reales | negras partidas | separa |
|---|---|---|---|
| hueco entre las dos notas | 381 de 397 contiguas (0 ms) | 20 de 20 contiguas | no |
| amplitud 2a / 1a (mediana) | 0.99 | 0.90 | poco (AUC 0.23) |
| ataque del audio en la frontera / mediana de la cancion | 5.52 | 1.46 | si (AUC 0.02) |

Ataque = maximo de `librosa.onset.onset_strength` en +-30 ms de la frontera, dividido por la mediana
de la cancion. Si se fusionaran las dos notas cuando el ataque queda por debajo de un umbral:

| umbral | negras arregladas | corcheas reales perdidas |
|---|---|---|
| 1.5 | 10/20 | 1/381 |
| 1.75 | 12/20 | 2/381 |
| 2.0 | 16/20 | 3/381 |
| 2.25 | 16/20 | 12/381 |
| 3.0 | 20/20 | 55/381 |

Aviso: el umbral sale de los mismos datos en los que se mide. Es el fallo que tuvo la regla del
tercer armonico (umbral sacado de notas aisladas, falla en el stem). No se integra sin validarlo en
datos que no se usaron para elegirlo.

### Faltantes de la corchea 7 (10)

| donde se pierde | faltantes |
|---|---|
| ninguna corrida da esa nota | 7 |
| consenso: la ve una sola corrida (1 voto) | 3 |

En ninguno de los 10 casos hay otra nota en la tab final a esa hora. Es la nota de la que sale el
slide hacia el compas siguiente: Basic Pitch no la da. No hay arreglo propuesto fuera del detector.

### Validacion del umbral en otra cancion (2026-11-16)

El umbral 2.0 se probo sin cambiarlo en Odisseo - NO, con su tab oficial
(`../validacion_Odisseo/informe.md`). No pasa: pierde 16/316 notas repetidas reales (5.1 %, limite
fijado 2 %) y arregla 1 de 3 partidas. No se integra.

Seguimiento (2026-11-16): el trabajo siguio en `../validacion_Odisseo/informe.md` (ver "Estado al
cierre de la sesion" al final de ese archivo).
