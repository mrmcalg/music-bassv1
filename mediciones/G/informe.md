# Medicion de la auditoria: G.wav

Cuerda G, trastes 0-20, nivel de auditoria 'normal'.

## Verificacion del etiquetado

| corte | tiempo (s)  | traste | esperada | f0 medida (Hz) | cents | voz  | estado |
|-------|-------------|--------|----------|----------------|-------|------|--------|
| 1     | 1.24-2.35   | 0      | G2       | 97.5           | -9    | 1.00 | ok     |
| 2     | 3.27-4.47   | 1      | G#2      | 104.5          | +11   | 1.00 | ok     |
| 3     | 5.32-6.52   | 2      | A2       | 110.7          | +11   | 1.00 | ok     |
| 4     | 7.38-8.49   | 3      | A#2      | 117.3          | +11   | 0.98 | ok     |
| 5     | 9.42-10.51  | 4      | B2       | 124.2          | +11   | 1.00 | ok     |
| 6     | 11.42-12.49 | 5      | C3       | 131.6          | +11   | 0.98 | ok     |
| 7     | 13.39-14.48 | 6      | C#3      | 139.4          | +11   | 1.00 | ok     |
| 8     | 15.33-16.34 | 7      | D3       | 147.7          | +11   | 1.00 | ok     |
| 9     | 17.30-18.31 | 8      | D#3      | 156.5          | +11   | 1.00 | ok     |
| 10    | 19.32-20.20 | 9      | E3       | 166.8          | +21   | 1.00 | ok     |
| 11    | 21.33-22.30 | 10     | F3       | 176.7          | +21   | 1.00 | ok     |
| 12    | 23.38-24.35 | 11     | F#3      | 185.1          | +1    | 1.00 | ok     |
| 13    | 25.37-26.34 | 12     | G3       | 197.2          | +11   | 1.00 | ok     |
| 14    | 27.50-28.56 | 13     | G#3      | 210.1          | +21   | 1.00 | ok     |
| 15    | 29.62-30.73 | 14     | A3       | 222.6          | +21   | 1.00 | ok     |
| 16    | 31.59-32.76 | 15     | A#3      | 234.5          | +11   | 1.00 | ok     |
| 17    | 33.87-35.14 | 16     | B3       | 249.9          | +21   | 1.00 | ok     |
| 18    | 36.10-37.21 | 17     | C4       | 264.8          | +21   | 1.00 | ok     |
| 19    | 38.21-39.36 | 18     | C#4      | 280.5          | +21   | 1.00 | ok     |
| 20    | 40.26-41.39 | 19     | D4       | 297.2          | +21   | 1.00 | ok     |
| 21    | 42.31-43.40 | 20     | D#4      | 316.7          | +31   | 1.00 | ok     |

## M1. Evidencia de la auditoria: verdadera frente a falsas

Evidencia = pico espectral en la fundamental / tamano del trozo (lo que audit_notes usa).
V/F > 1: la verdadera gana. 'decision' = salida real de audit_notes si recibe la altura falsa.

| traste | nota | evid. verdadera | V/F +1 st | decision +1 st | V/F -1 st | decision -1 st | V/F +8va | decision +8va | V/F -8va | decision -8va | decision verdadera |
|--------|------|-----------------|-----------|----------------|-----------|----------------|----------|---------------|----------|---------------|--------------------|
| 0      | G2   | 0.0375          | 3.68      | deja           | 1.82      | deja           | 0.73     | deja          | 62.95    | deja          | mantiene           |
| 1      | G#2  | 0.0341          | 2.50      | deja           | 3.07      | deja           | 0.77     | deja          | 40.97    | deja          | mantiene           |
| 2      | A2   | 0.0368          | 2.49      | deja           | 3.87      | deja           | 0.79     | deja          | 61.90    | deja          | mantiene           |
| 3      | A#2  | 0.0452          | 2.50      | deja           | 4.26      | deja           | 0.77     | deja          | 74.36    | deja          | mantiene           |
| 4      | B2   | 0.0402          | 3.13      | deja           | 9.68      | deja           | 0.60     | deja          | 75.29    | deja          | mantiene           |
| 5      | C3   | 0.0457          | 2.13      | deja           | 12.06     | deja           | 1.13     | deja          | 144.75   | deja          | mantiene           |
| 6      | C#3  | 0.0645          | 3.02      | deja           | 24.94     | deja           | 1.50     | corrige       | 167.17   | deja          | mantiene           |
| 7      | D3   | 0.0831          | 3.19      | deja           | 28.94     | deja           | 1.72     | corrige       | 279.52   | deja          | mantiene           |
| 8      | D#3  | 0.0911          | 3.67      | deja           | 29.06     | deja           | 2.11     | corrige       | 369.31   | deja          | mantiene           |
| 9      | E3   | 0.0984          | 2.45      | deja           | 32.62     | deja           | 2.51     | corrige       | 217.48   | deja          | mantiene           |
| 10     | F3   | 0.111           | 3.45      | deja           | 29.92     | deja           | 3.56     | corrige       | 259.53   | deja          | mantiene           |
| 11     | F#3  | 0.11            | 30.69     | deja           | 28.25     | deja           | 4.08     | corrige       | 447.06   | deja          | mantiene           |
| 12     | G3   | 0.119           | 11.47     | deja           | 63.70     | deja           | 6.22     | corrige       | 565.56   | deja          | mantiene           |
| 13     | G#3  | 0.124           | 7.96      | deja           | 72.35     | deja           | 10.21    | corrige       | 499.64   | deja          | mantiene           |
| 14     | A3   | 0.124           | 8.24      | deja           | 72.84     | deja           | 16.03    | corrige       | 526.74   | deja          | mantiene           |
| 15     | A#3  | 0.128           | 21.90     | deja           | 74.95     | deja           | 23.08    | corrige       | 651.56   | deja          | mantiene           |
| 16     | B3   | 0.127           | 11.92     | deja           | 108.76    | deja           | 50.61    | corrige       | 361.04   | deja          | mantiene           |
| 17     | C4   | 0.128           | 27.68     | deja           | 94.81     | deja           | 32.97    | corrige       | 627.08   | deja          | mantiene           |
| 18     | C#4  | 0.127           | 26.09     | deja           | 84.87     | deja           | 50.66    | corrige       | 759.10   | deja          | mantiene           |
| 19     | D4   | 0.125           | 31.34     | deja           | 97.00     | deja           | 26.04    | corrige       | 917.24   | deja          | mantiene           |
| 20     | D#4  | 0.121           | 4.63      | E3             | 95.89     | deja           | 15.07    | corrige       | 910.13   | deja          | mantiene           |

| falsa | verdadera gana (evidencia) | audit corrige | audit descarta | audit deja la falsa |
|-------|----------------------------|---------------|----------------|---------------------|
| +1 st | 100% (21/21)               | 0/21          | 0/21           | 20/21               |
| -1 st | 100% (21/21)               | 0/21          | 0/21           | 21/21               |
| +8va  | 76% (16/21)                | 15/21         | 0/21           | 6/21                |
| -8va  | 100% (21/21)               | 0/21          | 0/21           | 21/21               |

Verdadera gana a las 4 falsas a la vez: 76% (16/21).

## M2. Puntaje de auto-mejora: correcta frente a corrompidas

30 sorteos por tipo, semilla 0, rejilla de 0.05 s. Separacion = puntaje correcta - puntaje corrompida (>0: la correcta gana).

| corrupcion | notas movidas | correcta | corrompida (media) | separacion media | sep. min | sep. max | correcta gana | separacion por parte (media)                                    |
|------------|---------------|----------|--------------------|------------------|----------|----------|---------------|-----------------------------------------------------------------|
| semitono   | 2             | 0.5171   | 0.5003             | +0.0168          | +0.0052  | +0.0248  | 100%          | onset_f1 +0.0000, chroma +0.0416, cqt +0.0154, envelope -0.0000 |
| octava     | 2             | 0.5171   | 0.5135             | +0.0036          | +0.0002  | +0.0075  | 100%          | onset_f1 +0.0000, chroma -0.0027, cqt +0.0308, envelope -0.0001 |

Desglose de la correcta: {'onset_f1': 0.3158, 'chroma': 0.7125, 'cqt': 0.5171, 'envelope': 0.5311}

## M3. Fundamental frente a segundo armonico

Picos con la misma ventana que la auditoria (primeros 0.4 s del corte). Energia = magnitud al cuadrado.

| traste | nota | f0 (Hz) | pico f0  | pico 2f0 | energia f0/2f0 | dB    | domina             |
|--------|------|---------|----------|----------|----------------|-------|--------------------|
| 0      | G2   | 98.0    | 331      | 450      | 0.54           | -2.7  | 2o armonico domina |
| 1      | G#2  | 103.8   | 301      | 392      | 0.59           | -2.3  | 2o armonico domina |
| 2      | A2   | 110.0   | 325      | 411      | 0.63           | -2.0  | 2o armonico domina |
| 3      | A#2  | 116.5   | 398      | 519      | 0.59           | -2.3  | 2o armonico domina |
| 4      | B2   | 123.5   | 354      | 594      | 0.35           | -4.5  | 2o armonico domina |
| 5      | C3   | 130.8   | 403      | 358      | 1.27           | +1.0  | f0 domina          |
| 6      | C#3  | 138.6   | 569      | 379      | 2.25           | +3.5  | f0 domina          |
| 7      | D3   | 146.8   | 733      | 427      | 2.95           | +4.7  | f0 domina          |
| 8      | D#3  | 155.6   | 803      | 381      | 4.44           | +6.5  | f0 domina          |
| 9      | E3   | 164.8   | 868      | 346      | 6.30           | +8.0  | f0 domina          |
| 10     | F3   | 174.6   | 978      | 275      | 12.68          | +11.0 | f0 domina          |
| 11     | F#3  | 185.0   | 968      | 237      | 16.67          | +12.2 | f0 domina          |
| 12     | G3   | 196.0   | 1.05e+03 | 169      | 38.71          | +15.9 | f0 domina          |
| 13     | G#3  | 207.7   | 1.09e+03 | 107      | 104.23         | +20.2 | f0 domina          |
| 14     | A3   | 220.0   | 1.09e+03 | 68       | 256.81         | +24.1 | f0 domina          |
| 15     | A#3  | 233.1   | 1.13e+03 | 48.8     | 532.62         | +27.3 | f0 domina          |
| 16     | B3   | 246.9   | 1.12e+03 | 22.1     | 2561.12        | +34.1 | f0 domina          |
| 17     | C4   | 261.6   | 1.13e+03 | 34.1     | 1086.98        | +30.4 | f0 domina          |
| 18     | C#4  | 277.2   | 1.12e+03 | 22       | 2566.69        | +34.1 | f0 domina          |
| 19     | D4   | 293.7   | 1.11e+03 | 42.5     | 678.26         | +28.3 | f0 domina          |
| 20     | D#4  | 311.1   | 1.06e+03 | 70.7     | 226.98         | +23.6 | f0 domina          |
