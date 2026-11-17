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
