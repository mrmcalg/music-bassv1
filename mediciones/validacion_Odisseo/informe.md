# Validacion del umbral de ataque en otra cancion: Odisseo - NO (2026-11-16)

## Criterio fijado ANTES de medir

Regla que se valida (sale de The Strokes, `../otras_notas_The Strokes/informe.md`, "Negras partidas"):
en la corrida cruda 1.0x, dos notas contiguas de la misma altura (la segunda empieza a <= 1 ms del final
de la primera) se fusionan si el ataque del audio en la frontera queda por debajo de **2.0**.
Ataque = maximo de `librosa.onset.onset_strength` (hop 256) en +-30 ms de la frontera, dividido por la
mediana de la cancion. Mismo codigo que `herramientas/rastrear_estribillos.py` (`frontera`).

- Umbral: 2.0, sin cambiarlo despues de ver los datos de esta cancion.
- Verdad: la tab oficial (`NO TAB by Odisseo @ Ultimate-Guitar.Com.pdf`, en la carpeta del proyecto).
  - "Partida": la segunda nota cae en una posicion de la tab sin ataque (ligadura) y la nota que suena
    ahi tiene esa altura.
  - "Real": las dos notas coinciden con dos ataques distintos de la tab de la misma altura.
- Se considera que el umbral generaliza si arregla al menos la mitad de las partidas y pierde como
  mucho el 2 % de las reales. En The Strokes: 16/20 arregladas, 3/381 reales perdidas (0.8 %).
- La tabla con otros umbrales se da solo como informacion; no se usa para elegir uno nuevo.

## Datos

- Audio: `projects/Odisseo NO (video con letra) (Bajo)/stems/bass.mp3` (no va al repo).
- Corridas: `herramientas/rastrear_notas.py corridas` -> `corridas.json` (1.0x 1248 notas, 0.8x 1453,
  0.5x 1961). El consenso da 1477 notas aceptadas, igual que el `project.json` de la app.
- Referencia: `referencia.json`, leida del PDF con `lectura_pdf/` (render a 200 ppp con `pdftoppm`):
  - `paso1_sistemas.py`: pentagramas, barras, plicas y glifos (componentes negros sobre cada linea).
  - `paso2_referencia.py`: clasifica cada glifo contra las formas de `grupos_glifos.png` (etiquetadas a
    ojo: 0 1 2 3 4 5 7 8 X), lo coloca en la plica mas cercana y arma compas y posicion. 1021 glifos,
    margen minimo 0.65 entre la forma mejor y la segunda.
  - Leidos a mano (sin plicas o con silencios): c. 97-104 (redondas ligadas de dos en dos, cuerda E:
    1, 0, 1, 0), c. 111 (A10 y silencios), c. 141 (E5 y silencios), c. 112 y 142 (silencio).
  - Total: 142 compases, 1024 ataques (128 notas muertas X, sin altura), 130 posiciones ligadas
    (60 dentro de las redondas de c. 97-104), c. 105-110 en semicorcheas.
  - Comprobado a ojo contra el PDF en c. 1-20, 57, 59, 97-104, 105, 111-116 y 137-142.

## Resultado (medido)

Herramienta: `herramientas/validar_umbral_ataque.py` (solo mide). Datos: `validacion.json`.

Alineacion: 160.0 bpm (la tab dice 155), compas 1 en 0.310 s, 587 votos; segundo pico 160.5 bpm con
438. Desfase mediano por tramos de 16 compases: entre +0.5 y +25 ms, sin deriva que crezca.

| | Odisseo | The Strokes |
|---|---|---|
| pares contiguos reales | 316 | 381 |
| pares contiguos partidos | 3 | 20 |
| AUC (partida > real) | 0.15 | 0.02 |
| umbral 2.0: partidas arregladas | 1/3 | 16/20 |
| umbral 2.0: reales perdidas | 16/316 (5.1 %) | 3/381 (0.8 %) |

**Criterio: NO PASA.** Pierde 5.1 % de las notas repetidas reales (limite 2 %) y arregla 1 de 3.

Informativo (no cambia el veredicto):
- Solo corcheas: 7/259 reales perdidas (2.7 %), sigue por encima del 2 %. Semicorcheas (c. 105-110):
  9/57.
- Con ningun umbral de la tabla se cumplen las dos condiciones: con 1.0 se pierden 3/316 y no se
  arregla ninguna partida.
- En esta cancion el detector casi no parte notas ligadas: de las 130 posiciones ligadas, solo 3 tienen
  una nota de la corrida 1.0x con la altura de la nota que suena (contigua o no); 0 en las redondas.
  El problema que la regla queria arreglar apenas existe aqui.

| umbral | partidas arregladas | reales perdidas |
|---|---|---|
| 1.0 | 0/3 | 3/316 |
| 1.5 | 1/3 | 7/316 |
| 2.0 | 1/3 | 16/316 |
| 2.5 | 2/3 | 26/316 |
| 3.0 | 2/3 | 36/316 |

## Conclusion

- El umbral 2.0 no generaliza: en una segunda cancion borra notas reales a una tasa 6 veces mayor que
  en The Strokes. No se integra.
- El rasgo (ataque en la frontera) sigue separando algo (AUC 0.15), pero el corte depende de la
  cancion: la normalizacion por la mediana de la cancion no basta para fijar un umbral comun.
- Con 3 partidas no se puede decir nada sobre la parte de "arregla"; la conclusion se apoya en las reales.

## Limites

- Una sola cancion de validacion; 3 partidas.
- La lectura del PDF es automatica salvo 12 compases; se reviso a ojo una parte, no todo.
- La tab oficial es la verdad. Si simplifica (por ejemplo, escribe dos corcheas donde el bajista liga),
  algunas "reales perdidas" serian correctas; no se escucharon.
- Las notas muertas X no tienen altura: los pares que las tocan no entran en ninguna clase.

---

# Tab de la app frente a la tab de Odisseo (2026-11-16, segunda parte)

Herramienta: `herramientas/medir_tab_referencia.py` (solo mide). Datos: `tab_vs_referencia.json`.
Misma alineacion (160 bpm, compas 1 en 0.310 s), tolerancia 70 ms, emparejado uno a uno por orden:
misma altura, otra octava, nota muerta X, otra nota. Parametros de la auto-mejora del proyecto:
`clean` normal, `bpm` None, `min_amp` 0.25, `legato_ratio` 1.3, `min_len` 0.08. Rehecho con el
codigo actual (con arreglo, `min_len` 0.08) da exactamente la tab de `project.json`.
"Sin arreglo" = copia de `consensus_notes` sin el recorte de cola (`pipeline.py` no se toca).

Referencia: 896 ataques con altura y 128 notas muertas X.

| variante | notas | coinciden | otra octava | otra nota | faltan | sobran | X con nota |
|---|---|---|---|---|---|---|---|
| sin arreglo, `min_len` 0.04 | 987 | 450 | 120 | 229 | 97 | 173 | 15 |
| sin arreglo, `min_len` 0.08 | 900 | 433 | 120 | 213 | 130 | 120 | 14 |
| con arreglo, `min_len` 0.04 | 1016 | 468 | 119 | 227 | 82 | 182 | 20 |
| con arreglo, `min_len` 0.08 (app) | 932 | 452 | 119 | 214 | 111 | 128 | 19 |

## La altura de esta tab no es fiable en varios tramos (medido)

Solo 452 de 896 coinciden en altura. Los fallos se repiten por secciones (c. 9-10, 25-26, 41-42,
73-74, 89-90, 137-138: tab E5 = A1, app D2; c. 121-128: app una octava arriba). La lectura del PDF
es correcta en esos compases (comprobado a ojo: los 5 estan en la linea de abajo).
Energia CQT en la corchea de cada desacuerdo, nota de la tab / nota de la app:

| desacuerdo | notas | mediana | < 0.2 | 0.2-1 | >= 1 |
|---|---|---|---|---|---|
| otra nota | 219 | 0.10 | 150 | 69 | 0 |
| app una octava arriba | 110 | 0.14 | 67 | 37 | 6 |
| app una octava abajo | 18 | 1.74 | 0 | 0 | 18 |

- "Otra nota": en ninguno de los 219 casos suena mas la nota de la tab; en 150 suena menos de la
  quinta parte. Ejemplo, c. 9-10: D2 2.76, A1 0.15 (D2 no es armonico de A1). En esos tramos el
  bajista toca otra cosa que lo que escribe la tab.
- Octava arriba: no se decide con la energia, porque el segundo armonico del bajo suele sonar mas
  que la fundamental (en c. 7-8, donde coinciden, A1 1.25 y A2 1.50).
- Octava abajo (c. 47-48, 95): suena mas la nota de la tab: son errores de la app (18).
- Consecuencia: en esta cancion las columnas de altura no miden la app. Las de ritmo si: "faltan"
  (ataque de la tab sin ninguna nota de la app a +-70 ms) y "sobran" (nota de la app sin ataque de la
  tab cerca) no dependen de la altura.
- La validacion del umbral (primera parte) no se ve afectada en la altura: solo usa pares cuya altura
  coincide con la tab.

## Ritmo: lo integrado frente a lo que habia (medido)

| | faltan | sobran |
|---|---|---|
| arreglo del consenso (con `min_len` 0.04 / 0.08) | 97 -> 82 / 130 -> 111 | 173 -> 182 / 120 -> 128 |
| `min_len` 0.08 en vez de 0.04 (sin / con arreglo) | 97 -> 130 / 82 -> 111 | 173 -> 120 / 182 -> 128 |

- El arreglo del consenso generaliza: recupera 15-19 ataques y anade 8-9 sobrantes, como en
  The Strokes (19 -> 7 faltantes en los versos).
- `min_len` 0.08 cuesta mas aqui: quita 53-54 sobrantes (casi todos ataques dobles: 86 -> 42) pero
  pierde 29-33 ataques reales. En The Strokes perdia 1 en los versos y 5 en los estribillos.
  Es un parametro que elige la auto-mejora por cancion, no un valor fijo.

## Donde caen las 128 sobrantes de la app (medido)

| caso | sobrantes |
|---|---|
| fuera de la rejilla (> 70 ms de toda corchea o semicorchea de la tab) | 69 |
| posicion ya ocupada (ataque doble) | 42 |
| ligadura, otra altura | 14 |
| silencio | 2 |
| ligadura, misma altura (nota partida) | 1 |

Faltan 111: 75 corcheas y 36 semicorcheas (c. 105-110, 96 semicorcheas en la tab).

Notas muertas X: la app pone una nota en 19 de las 128. Las 109 restantes no dan nota: la X no es una
fuente grande de notas falsas (la sospecha previa no se confirma).

## Que falla en las dos canciones (para elegir el siguiente arreglo)

| fallo | The Strokes (estribillos, app) | Odisseo (app) |
|---|---|---|
| sobrante fuera de la rejilla | 16 de 54 | 69 de 128 |
| ataque doble (posicion ya ocupada) | 16 de 54 | 42 de 128 |
| negra / ligadura partida | 17 de 54 | 1 de 128 |
| octava abajo de la tab (error de la app) | 1 en toda la cancion | 18 |

Lo comun son las sobrantes fuera de la rejilla y los ataques dobles. No se sabe aun en que etapa nacen
las de fuera de la rejilla en Odisseo, ni si son notas reales (semicorcheas de adorno) que la tab no
escribe; no se escucharon.

## Limites

- La tab de Odisseo es de Ultimate Guitar y no coincide con la grabacion en varios tramos (arriba).
  Si tambien simplifica el ritmo, parte de "faltan" y "sobran" serian errores de la tab.
- "Fuera de la rejilla" depende de la alineacion de tempo constante (desfase mediano 0-25 ms por tramo).
- La energia CQT por corchea es una medida simple; no separa fundamental y armonicos.

---

# De donde sale la diferencia de altura: stems y mezcla (2026-11-16, tercera parte)

El usuario indica que la tab es la oficial y esta corregida. Se miro si la diferencia nace en la
separacion (Demucs) comparando la energia CQT de la nota de la tab y la de la app en cada stem y en
su suma (la suma de los 4 stems es la mezcla; ver "Deriva entre stems" en `README.md`).
Energia media por tramo (librosa 22050 Hz, hop 256), misma alineacion:

| tramo | stem | nota tab | nota app |
|---|---|---|---|
| c. 7-8, control (tab y app A1) | bajo / otros / bateria / suma | 1.25 / 0.01 / 1.06 / 1.83 | igual |
| c. 9-10 (tab A1, app D2) | bajo | 0.15 | 2.76 |
| | otros | 0.01 | 0.01 |
| | bateria | 1.29 | 2.05 |
| | suma | 1.35 | 3.15 |
| c. 25-26 (tab A1, app D2) | bajo | 0.11 | 2.47 |
| | suma | 1.14 | 3.32 |
| c. 121-122 (tab D2, app D3) | bajo | 0.09 | 2.33 |
| | bateria | 1.90 | 1.00 |
| | suma | 1.90 | 2.65 |

Medido:
- No es la separacion: el A1 de la tab no esta en ningun stem salvo la bateria, y la bateria da lo
  mismo en el control (1.06), donde el bajo si toca A1. El stem "otros" no tiene ni A1 ni D2 (0.01).
  En la mezcla el bajo de c. 9-10 es D2.
- No es la alineacion: c. 7-8 y c. 13-14 (tambien A1 en la tab) coinciden en altura, y el desfase
  por tramo es de 0-25 ms. Los compases con D2 estan entre dos tramos que coinciden.
- No es la medida: en el control el A1 del bajo se ve con 1.25; en c. 9-10 baja a 0.15.

Conclusion: el audio de este proyecto (`stems/bass.mp3`, sacado de "video con letra") tiene D2 donde
la tab escribe A1, ya en la mezcla. Si la tab es correcta, este audio es otra version (otra toma,
otro arreglo o una edicion del video) en esos tramos. La app transcribe bien lo que suena.

---

# Rastreo de las 69 sobrantes fuera de la rejilla (2026-11-16, cuarta parte)

Herramienta: `herramientas/rastrear_fuera_rejilla.py` (solo mide). Datos: `fuera_rejilla.json`.
Rehace `build_result` con los parametros del proyecto y da exactamente la tab de `project.json`.
En Odisseo toda corchea tiene posicion en la referencia, asi que "fuera de la rejilla" = a 70-117 ms
de la corchea mas cercana.

## Que son (medido)

Desfase respecto a la corchea: entre 70 y 94 ms, amontonados justo pasada la tolerancia de 70 ms (no
centrados en la semicorchea, 94 ms). 46 de 69 las dan las tres corridas: nacen en el detector y el
consenso las acepta con todos los votos. Mas cortas (mediana 0.121 s frente a 0.181) y con menos
ataque (3.17 frente a 5.94, AUC 0.22) que las notas que coinciden con la tab.

| corchea mas cercana de la tab | sobrantes |
|---|---|
| ataque ya emparejado con otra nota de la app (ataque de mas) | 37 |
| ataque que FALTA en la app, misma altura | 11 |
| ataque que FALTA en la app, otra altura | 12 |
| ligadura | 7 |
| nota muerta X | 2 |

## Las 23 junto a un ataque que falta: la nota real se pierde y queda el segundo ataque

En casi todas el consenso acepta DOS grupos de la misma altura: uno en la corchea (la nota real) y otro
70-90 ms despues (segundo ataque, como en The Strokes). Donde se pierde el de la corchea:

| etapa | notas |
|---|---|
| `min_len` 0.08: la nota de la corchea dura 54-75 ms y se borra | 14 |
| auditoria | 5 |
| no hay nota en la corchea en el consenso | 4 |

La nota real dura poco porque Basic Pitch la corta donde empieza el segundo ataque; `min_len` la borra
y deja el segundo ataque, que esta fuera de tiempo. Cuenta dos veces: una sobrante y una faltante.
El arreglo del consenso no interviene: las duraciones son las mismas con y sin el.

En toda la cancion hay 148 notas cortas (< 0.08 s) seguidas de otra de la misma altura cuyo inicio
esta a <= 150 ms; en 147 el hueco entre las dos es de -49 a +12 ms (contiguas). Frente a la tab
(147 casos):

| caso | notas | efecto de unirlas (inicio de la corta, final de la siguiente) |
|---|---|---|
| las dos en el mismo ataque de la tab | 106 | neutro (sigue una nota en ese ataque) |
| la corta en un ataque, la siguiente fuera | 22 | arregla: recupera el ataque y quita la sobrante |
| la siguiente en un ataque, la corta fuera | 7 | empeora: mueve la nota fuera de tiempo |
| dos semicorcheas distintas (c. 105-110) | 9 | neutro en numero: hoy se pierde la primera, se perderia la segunda |
| ninguna en un ataque | 3 | - |

## Arreglo candidato (NO probado ni integrado)

En `build_result`, al aplicar `min_len`: una nota mas corta que `min_len` seguida, sin hueco (<= 15 ms),
de otra de la misma altura no se borra: se une con la siguiente (inicio de la corta, final de la
siguiente). Usa el `min_len` que ya elige la auto-mejora; no anade un umbral de ataque.
Cuenta esperada en Odisseo, sin medir aun sobre la tab final: +22 arregladas, -7 empeoradas.
Hay que probarlo en las dos canciones, con el criterio escrito antes de medir.

---

# Prueba del arreglo "unir nota corta con la siguiente" (2026-11-16, quinta parte)

## Criterio fijado ANTES de medir

Regla probada (en una copia, sin tocar `pipeline.py`): antes del filtro `min_len`, una nota mas corta
que `min_len` seguida de la siguiente nota de la misma altura con hueco <= 15 ms (o solapada) se une
con ella: inicio de la corta, final de la siguiente, amplitud mayor. Despues se aplica `min_len` igual
que hoy. Parametros fijos de cada proyecto (los que eligio la auto-mejora), solo cambia la regla.

- Odisseo (solo ritmo): `faltan` y `sobran` de `herramientas/medir_tab_referencia.py`.
- The Strokes: versos (320 corcheas) y estribillos (174 notas) con las herramientas de siempre
  (`medir_otras_notas`, `medir_estribillos`): `faltan` y `sobran`, sumando los dos tramos.
- Se integra solo si en LAS DOS canciones baja `faltan + sobran` y `faltan` no sube mas de 2.
- Si no se cumple en una de las dos, no se integra, aunque mejore la otra.

## Resultado (medido)

Herramienta: `herramientas/probar_unir_cortas.py`. Datos: `prueba_unir_cortas.json`. Las bases
reproducen la app: Odisseo da la tab de `project.json`; The Strokes da 315-10-5 en los versos y
138 / 39 sobran / 25 faltan en los estribillos, como en su informe.

| cancion | notas unidas | faltan | sobran | faltan + sobran | cumple |
|---|---|---|---|---|---|
| Odisseo | 140 | 111 -> 95 | 128 -> 118 | 239 -> 213 | si |
| The Strokes (versos + estribillos) | 105 | 30 -> 42 | 49 -> 63 | 79 -> 105 | no |

The Strokes por tramo, coinciden-sobran-faltan: versos 315-10-5 -> 305-20-14; estribillos 138-39-25
-> 134-43-28.

**Criterio: NO SE CUMPLE.** Mejora Odisseo (26 errores menos, 8 sobrantes fuera de la rejilla menos)
y empeora The Strokes (26 errores mas, 12 faltantes mas). No se integra.

Suposicion, no medida: en The Strokes la nota corta suele ser el segundo ataque (45-90 ms despues de
la nota buena, ver su informe) y la siguiente de la misma altura es la corchea real que viene despues;
unirlas deja el inicio del segundo ataque y se come esa corchea. En Odisseo es al reves (la corta es la
nota real). Con lo medido no hay un rasgo que diga cual de las dos es la buena.

---

# Estado al cierre de la sesion (2026-11-16)

Hecho hoy (todo en `main`):
- Exportacion de la tab en texto ASCII (boton "Descargar texto", `render_text`, `docs/notacion_tab.md`).
  Para verla en la app hay que reiniciar M03.
- Validacion en Odisseo del umbral de ataque de las negras partidas: no pasa, no se integra.
- Tab de la app frente a la tab de Odisseo: el audio del proyecto no coincide en altura con la tab en
  varios tramos (ya en la mezcla); con esta cancion solo se mide el ritmo. El arreglo del consenso
  generaliza; `min_len` 0.08 cuesta 29-33 ataques reales aqui.
- Rastreo de las 69 sobrantes fuera de la rejilla: 23 son segundos ataques que quedan porque `min_len`
  (14) o la auditoria (5) borran la nota real, que Basic Pitch deja corta.
- Prueba de "unir nota corta con la siguiente": mejora Odisseo, empeora The Strokes: no se integra.

Reglas descartadas por no generalizar entre canciones: tercer armonico, umbral de ataque 2.0, unir
notas cortas. Las tres se eligieron o funcionaron con una cancion y fallaron con la otra.

Siguiente paso recomendado: conseguir una tercera cancion con tab oficial cuyo audio coincida en altura
(comprobar unos compases con la energia CQT antes de usarla). Con tres canciones, elegir cualquier
regla con dos y validarla en la tercera, con el criterio escrito antes de medir.
Herramientas listas para una cancion nueva: `rastrear_notas.py corridas`, lectura del PDF en
`lectura_pdf/` (adaptar `NOMBRES` y `CUENTA`), `validar_umbral_ataque.py` (alineacion),
`medir_tab_referencia.py`, `rastrear_fuera_rejilla.py`.
