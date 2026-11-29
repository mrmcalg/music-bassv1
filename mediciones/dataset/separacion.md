# Separación del conjunto de datos (fijada el 2026-11-25)

## Desarrollo (se pueden usar para construir, entrenar y ajustar umbrales)

- The Strokes - The Adults Are Talking
- Metric - Black Sheep
- Odisseo - NO (solo las etiquetas de ritmo: la altura de su tab no es fiable en varios tramos)

Las tres se usaron antes para fijar reglas de la app (`FIN_ADELANTO`, slides, `faltan_stem_mudo`,
h/p). Por eso no pueden ser prueba final.

## Prueba final (nunca para entrenar ni ajustar umbrales; solo la evaluación del final)

Pendiente: se eligen entre las canciones nuevas con tab oficial, con este procedimiento, ANTES de
procesar ninguna de ellas (ni corridas, ni alineación, ni mirar su calidad):

1. Lista de las canciones nuevas, ordenada por el nombre de su carpeta en `projects/`.
2. `random.Random(20261125).sample(lista, 3)` elige las 3 de prueba.
3. Se apuntan aquí, con la fecha y el sha256 de su stem y de su PDF.

Reglas para las de prueba:
- Su tab se lee con `herramientas/leer_tab_ug.py` y se verifica igual que las demás, pero sus
  resultados no se miran hasta la evaluación final.
- Los umbrales de calidad (`MEJORAS_FUTURAS.md` y `registro.md`) y cualquier modelo se fijan sin ellas.
- Si una de prueba no pasa la lectura de la tab (ilegible), se cambia por la siguiente del mismo sorteo
  (`sample(lista, 4)`, la cuarta), y se apunta aquí por qué.

## Elegidas (sorteo del 2026-11-25, antes de leer ninguna tab nueva)

Lista sorteada (10 canciones nuevas, orden de `sorted()` sobre el nombre de carpeta):
Coldplay - Sparks; Coldplay - Yellow; Eagles - Hotel California; I Am the Highway; Master of Puppets;
No Surprises; Radiohead - Creep; RHCP - Give It Away; RHCP - Dark Necessities; RHCP - Scar Tissue.
`random.Random(20261125).sample(lista, 4)`:

| | carpeta en `projects/` | sha256 de `stems/bass.mp3` | PDF en `tabs oficiales/` | sha256 del PDF |
|---|---|---|---|---|
| prueba 1 | `Coldplay - Sparks (Bajo)` | `16c97fc47e41cd66a4730b8eeacdd85741fc708f8ef8d7ba3beb0b4ce3c7ec7f` | `OFFICIAL SPARKS CHORDS & TABS by Coldplay @ Ultimate-Guitar.Com.pdf` | `a1543489ab76d430a40e61a34bd2798809cdc378e6d1482b22f9f8e233c7b36a` |
| prueba 2 | `No Surprises (Bajo)` | `c49152b28385618ead0604799fd75d03f27e139618c8c65256b565967137c33d` | `NO SURPRISES TAB by Radiohead @ Ultimate-Guitar.Com.pdf` | `91742f7c574570e05481f78507263f50eab47d294111fd5d295c920efb684b4a` |
| prueba 3 | `Red Hot Chili Peppers  - Give It Away (Bajo)` | `3e29a47b0a3761266fcd6d6ed5f5b8359166a72c1d5b1094b3c0b83592944453` | `OFFICIAL GIVE IT AWAY CHORDS & TABS by Red Hot Chili Peppers @ Ultimate-Guitar.Com.pdf` | `36c228e65dd65e999f6933a84e093774255f1313fc15d9a410624b3b4a5a690b` |
| reserva | `Master of Puppets (Remastered) (Bajo)` | `5ec4a09b665dac6dbda73d6edbe8a2aff3ac139edd71b4779d324936ce966659` | `MASTER OF PUPPETS TAB by Metallica @ Ultimate-Guitar.Com.pdf` | `3fdf7250e6e1fd76c29172d7ea23873760bdf44dc45be7a4f789ff060e8ce92f` |

La reserva solo pasa a prueba si una de las tres no se puede leer; mientras tanto es de entrenamiento.
Entrenamiento: las 7 nuevas restantes + las 3 de desarrollo.

## Sustituciones (2026-11-25, al leer las tabs; sin alinear ni mirar resultados de ninguna de prueba)

Criterio de "legible", fijado antes de calcularlo para las candidatas: 4/4 en toda la canción y >= 75 %
de compases fiables (suman 8 corcheas y sin glifos desconocidos, según los avisos de `leer_tab_ug.py`).

| candidata | legible | por qué |
|---|---|---|
| Sparks | no | 6/8 (visto en la cabecera del PDF); `leer_tab_ug.py` solo lee 4/4: 1 de 82 compases suma 8 |
| Give It Away | no | 108 glifos desconocidos y 22 compases mal sumados: 19 de 103 compases fiables (18.4 %) |
| Master of Puppets (reserva) | no | cambia a 11/16 y a otros compases (visto en la página 1); 67.4 % fiables |

La regla de arriba solo nombraba la cuarta. Se sigue el mismo orden del sorteo:
`random.Random(20261125).sample(lista, 10)` (para n = 10, Python usa el mismo método de sorteo con
k = 4 y k = 10, así que los cuatro primeros coinciden; comprobado). Orden: Sparks, No Surprises,
Give It Away, Master of Puppets, **Yellow**, **Scar Tissue**, I Am the Highway, Creep, Dark Necessities,
Hotel California.

## Prueba final definitiva

| | carpeta en `projects/` | sha256 de `stems/bass.mp3` | PDF en `tabs oficiales/` | sha256 del PDF | compases fiables |
|---|---|---|---|---|---|
| prueba 1 | `No Surprises (Bajo)` | `c49152b28385618ead0604799fd75d03f27e139618c8c65256b565967137c33d` | `NO SURPRISES TAB by Radiohead @ Ultimate-Guitar.Com.pdf` | `91742f7c574570e05481f78507263f50eab47d294111fd5d295c920efb684b4a` | 90.3 % |
| prueba 2 | `Coldplay - Yellow (Bajo)` | `009e600569d1a560f39a695b2ee1bd34b49114f50ab7c072f843056c4845e2e7` | `OFFICIAL YELLOW CHORDS & TABS by Coldplay @ Ultimate-Guitar.Com.pdf` | `7602a641eb0a3e5e5182bc9e491e4a5767c85ba73fdbcc44e4ad2d230e49fada` | 100 % |
| prueba 3 | `Red Hot Chili Peppers - Scar Tissue (Highest Quality) (Bajo)` | `540a3de6a2d58f3597540a77a589bfb3234d9ac3aaf32ef884ebe29ff7128ae2` | `SCAR TISSUE TAB by Red Hot Chili Peppers @ Ultimate-Guitar.Com.pdf` | `d605bd5686694a5e2f75228c0d015556a0e31c6444a693cbcc92774a4cc1838a` | 75.6 % (justo encima del corte) |

Sus lecturas están en `datos/dataset/prueba/` (local, fuera del repo). No se alinean ni se construye su conjunto hasta la
evaluación final.

Aviso de contaminación (leve): antes del sorteo definitivo, compases de Scar Tissue se usaron para
mejorar `leer_tab_ug.py` (silencios de semicorchea y con puntillo, barras cortas, puntillo en grupos
con barra). Eso toca el instrumento que lee la tab, no el modelo ni los umbrales del conjunto, y ningún
resultado de la app sobre Scar Tissue se ha mirado.

Entrenamiento: The Strokes, Metric, Odisseo + I Am the Highway, Creep, Dark Necessities, Hotel California.
Fuera: Sparks, Give It Away, Master of Puppets (`datos/dataset/fuera/`).

## Nota (2026-11-25, compases)

El lector ya lee Sparks (6/8, 95 % de compases fiables) y Master of Puppets (2/4, 11/16, 4/4; 69 %). Siguen
fuera de la prueba (ya está fijada) y por ahora también del entrenamiento: no alinean. Sparks tiene notas
un semitono arriba (afinación de la grabación) y en Master of Puppets la app oye armónicos. Su lectura y
corridas están en `datos/dataset/fuera/`.
