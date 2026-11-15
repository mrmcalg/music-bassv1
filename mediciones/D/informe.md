# Medicion de la auditoria: D.wav

Cuerda D, trastes 0-20, nivel de auditoria 'normal'.

## Verificacion del etiquetado

| corte | tiempo (s)  | traste | esperada | f0 medida (Hz) | cents | voz  | estado |
|-------|-------------|--------|----------|----------------|-------|------|--------|
| 1     | 1.50-2.76   | 0      | D2       | 73.0           | -9    | 1.00 | ok     |
| 2     | 3.30-4.50   | 1      | D#2      | 77.8           | +1    | 1.00 | ok     |
| 3     | 5.28-6.87   | 2      | E2       | 82.4           | +1    | 1.00 | ok     |
| 4     | 7.30-8.51   | 3      | F2       | 87.3           | +1    | 0.97 | ok     |
| 5     | 9.29-10.36  | 4      | F#2      | 93.1           | +11   | 1.00 | ok     |
| 6     | 11.26-12.31 | 5      | G2       | 98.0           | +1    | 1.00 | ok     |
| 7     | 13.21-14.26 | 6      | G#2      | 103.9          | +1    | 1.00 | ok     |
| 8     | 15.31-16.39 | 7      | A2       | 110.7          | +11   | 1.00 | ok     |
| 9     | 17.26-18.24 | 8      | A#2      | 117.3          | +11   | 1.00 | ok     |
| 10    | 19.20-20.05 | 9      | B2       | 123.5          | +1    | 1.00 | ok     |
| 11    | 21.15-22.07 | 10     | C3       | 131.6          | +11   | 0.99 | ok     |
| 12    | 23.23-24.07 | 11     | C#3      | 139.4          | +11   | 1.00 | ok     |
| 13    | 25.07-25.94 | 12     | D3       | 147.7          | +11   | 1.00 | ok     |
| 14    | 27.04-27.96 | 13     | D#3      | 156.5          | +11   | 1.00 | ok     |
| 15    | 29.16-30.02 | 14     | E3       | 165.8          | +11   | 1.00 | ok     |
| 16    | 31.53-32.31 | 15     | F3       | 176.7          | +21   | 1.00 | ok     |
| 17    | 33.45-34.27 | 16     | F#3      | 186.1          | +11   | 1.00 | ok     |
| 18    | 35.22-36.04 | 17     | G3       | 198.3          | +21   | 1.00 | ok     |
| 19    | 37.28-38.07 | 18     | G#3      | 208.9          | +11   | 1.00 | ok     |
| 20    | 39.33-40.14 | 19     | A3       | 222.6          | +21   | 1.00 | ok     |
| 21    | 41.40-42.52 | 20     | A#3      | 235.9          | +21   | 1.00 | ok     |

## M1. Evidencia de la auditoria: verdadera frente a falsas

Evidencia = pico espectral en la fundamental / tamano del trozo (lo que audit_notes usa).
V/F > 1: la verdadera gana. 'decision' = salida real de audit_notes si recibe la altura falsa.

| traste | nota | evid. verdadera | V/F +1 st | decision +1 st | V/F -1 st | decision -1 st | V/F +8va | decision +8va | V/F -8va | decision -8va | decision verdadera |
|--------|------|-----------------|-----------|----------------|-----------|----------------|----------|---------------|----------|---------------|--------------------|
| 0      | D2   | 0.025           | 2.46      | deja           | 1.23      | deja           | 0.72     | deja          | 69.62    | descarta      | mantiene           |
| 1      | D#2  | 0.0343          | 1.66      | deja           | 1.93      | deja           | 0.73     | deja          | 34.65    | descarta      | mantiene           |
| 2      | E2   | 0.0316          | 1.74      | deja           | 1.93      | deja           | 0.81     | deja          | 19.25    | deja          | mantiene           |
| 3      | F2   | 0.0377          | 2.06      | deja           | 1.93      | deja           | 0.90     | deja          | 24.44    | deja          | mantiene           |
| 4      | F#2  | 0.0453          | 1.93      | deja           | 2.55      | deja           | 0.86     | deja          | 42.87    | deja          | mantiene           |
| 5      | G2   | 0.0515          | 2.49      | deja           | 2.41      | deja           | 0.96     | deja          | 54.63    | deja          | mantiene           |
| 6      | G#2  | 0.0534          | 3.04      | deja           | 2.58      | deja           | 1.03     | deja          | 59.19    | deja          | mantiene           |
| 7      | A2   | 0.0579          | 2.09      | deja           | 5.34      | deja           | 1.00     | deja          | 109.28   | deja          | mantiene           |
| 8      | A#2  | 0.0533          | 2.39      | deja           | 7.13      | deja           | 1.26     | deja          | 109.67   | deja          | mantiene           |
| 9      | B2   | 0.0558          | 4.00      | deja           | 11.04     | deja           | 1.15     | deja          | 168.59   | deja          | mantiene           |
| 10     | C3   | 0.083           | 2.60      | deja           | 29.77     | deja           | 2.24     | corrige       | 302.56   | deja          | mantiene           |
| 11     | C#3  | 0.0895          | 3.51      | deja           | 26.06     | deja           | 2.28     | corrige       | 241.37   | deja          | mantiene           |
| 12     | D3   | 0.081           | 3.92      | deja           | 34.79     | deja           | 2.48     | corrige       | 252.68   | deja          | mantiene           |
| 13     | D#3  | 0.107           | 5.70      | deja           | 32.77     | deja           | 3.69     | corrige       | 471.75   | deja          | mantiene           |
| 14     | E3   | 0.119           | 4.13      | deja           | 33.08     | deja           | 5.33     | corrige       | 433.09   | deja          | mantiene           |
| 15     | F3   | 0.125           | 2.94      | deja           | 72.75     | deja           | 8.11     | corrige       | 527.48   | deja          | mantiene           |
| 16     | F#3  | 0.12            | 9.03      | deja           | 59.34     | deja           | 9.15     | corrige       | 506.22   | deja          | mantiene           |
| 17     | G3   | 0.126           | 3.33      | deja           | 53.91     | deja           | 15.79    | corrige       | 393.38   | deja          | mantiene           |
| 18     | G#3  | 0.118           | 15.07     | deja           | 63.49     | deja           | 16.70    | corrige       | 540.91   | deja          | mantiene           |
| 19     | A3   | 0.128           | 7.28      | deja           | 57.55     | deja           | 35.44    | corrige       | 424.03   | deja          | mantiene           |
| 20     | A#3  | 0.125           | 5.68      | deja           | 61.42     | deja           | 30.44    | corrige       | 546.53   | deja          | mantiene           |

| falsa | verdadera gana (evidencia) | audit corrige | audit descarta | audit deja la falsa |
|-------|----------------------------|---------------|----------------|---------------------|
| +1 st | 100% (21/21)               | 0/21          | 0/21           | 21/21               |
| -1 st | 100% (21/21)               | 0/21          | 0/21           | 21/21               |
| +8va  | 71% (15/21)                | 11/21         | 0/21           | 10/21               |
| -8va  | 100% (21/21)               | 0/21          | 2/21           | 19/21               |

Verdadera gana a las 4 falsas a la vez: 71% (15/21).

## M2. Puntaje de auto-mejora: correcta frente a corrompidas

30 sorteos por tipo, semilla 0, rejilla de 0.05 s. Separacion = puntaje correcta - puntaje corrompida (>0: la correcta gana).

| corrupcion | notas movidas | correcta | corrompida (media) | separacion media | sep. min | sep. max | correcta gana | separacion por parte (media)                                    |
|------------|---------------|----------|--------------------|------------------|----------|----------|---------------|-----------------------------------------------------------------|
| semitono   | 2             | 0.6097   | 0.5893             | +0.0204          | +0.0067  | +0.0329  | 100%          | onset_f1 +0.0000, chroma +0.0508, cqt +0.0176, envelope -0.0000 |
| octava     | 2             | 0.6097   | 0.6051             | +0.0046          | -0.0004  | +0.0095  | 97%           | onset_f1 +0.0000, chroma -0.0032, cqt +0.0384, envelope -0.0001 |

Desglose de la correcta: {'onset_f1': 0.3902, 'chroma': 0.8088, 'cqt': 0.632, 'envelope': 0.6352}

## M3. Fundamental frente a segundo armonico

Picos con la misma ventana que la auditoria (primeros 0.4 s del corte). Energia = magnitud al cuadrado.

| traste | nota | f0 (Hz) | pico f0  | pico 2f0 | energia f0/2f0 | dB    | domina             |
|--------|------|---------|----------|----------|----------------|-------|--------------------|
| 0      | D2   | 73.4    | 220      | 307      | 0.52           | -2.9  | 2o armonico domina |
| 1      | D#2  | 77.8    | 303      | 416      | 0.53           | -2.8  | 2o armonico domina |
| 2      | E2   | 82.4    | 279      | 344      | 0.66           | -1.8  | 2o armonico domina |
| 3      | F2   | 87.3    | 333      | 371      | 0.80           | -0.9  | 2o armonico domina |
| 4      | F#2  | 92.5    | 400      | 463      | 0.75           | -1.3  | 2o armonico domina |
| 5      | G2   | 98.0    | 454      | 473      | 0.92           | -0.4  | 2o armonico domina |
| 6      | G#2  | 103.8   | 471      | 455      | 1.07           | +0.3  | f0 domina          |
| 7      | A2   | 110.0   | 511      | 510      | 1.00           | +0.0  | f0 domina          |
| 8      | A#2  | 116.5   | 470      | 374      | 1.58           | +2.0  | f0 domina          |
| 9      | B2   | 123.5   | 492      | 428      | 1.32           | +1.2  | f0 domina          |
| 10     | C3   | 130.8   | 732      | 327      | 5.01           | +7.0  | f0 domina          |
| 11     | C#3  | 138.6   | 789      | 347      | 5.18           | +7.1  | f0 domina          |
| 12     | D3   | 146.8   | 714      | 288      | 6.14           | +7.9  | f0 domina          |
| 13     | D#3  | 155.6   | 939      | 255      | 13.58          | +11.3 | f0 domina          |
| 14     | E3   | 164.8   | 1.05e+03 | 197      | 28.42          | +14.5 | f0 domina          |
| 15     | F3   | 174.6   | 1.1e+03  | 136      | 65.78          | +18.2 | f0 domina          |
| 16     | F#3  | 185.0   | 1.05e+03 | 115      | 83.75          | +19.2 | f0 domina          |
| 17     | G3   | 196.0   | 1.11e+03 | 70.3     | 249.35         | +24.0 | f0 domina          |
| 18     | G#3  | 207.7   | 1.04e+03 | 62.1     | 278.86         | +24.5 | f0 domina          |
| 19     | A3   | 220.0   | 1.13e+03 | 31.9     | 1256.13        | +31.0 | f0 domina          |
| 20     | A#3  | 233.1   | 1.1e+03  | 36.1     | 926.53         | +29.7 | f0 domina          |
