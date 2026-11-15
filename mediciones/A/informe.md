# Medicion de la auditoria: A.wav

Cuerda A, trastes 0-20, nivel de auditoria 'normal'.

## Verificacion del etiquetado

| corte | tiempo (s)  | traste | esperada | f0 medida (Hz) | cents | voz  | estado |
|-------|-------------|--------|----------|----------------|-------|------|--------|
| 1     | 1.63-2.88   | 0      | A1       | 54.1           | -29   | 1.00 | ok     |
| 2     | 3.34-4.71   | 1      | A#1      | 58.0           | -9    | 1.00 | ok     |
| 3     | 5.31-6.63   | 2      | B1       | 61.4           | -9    | 0.98 | ok     |
| 4     | 7.30-8.79   | 3      | C2       | 65.4           | +1    | 0.92 | ok     |
| 5     | 9.17-10.57  | 4      | C#2      | 68.9           | -9    | 0.89 | ok     |
| 6     | 10.92-12.10 | 5      | D2       | 73.4           | +1    | 1.00 | ok     |
| 7     | 12.76-13.94 | 6      | D#2      | 77.8           | +1    | 1.00 | ok     |
| 8     | 14.58-15.79 | 7      | E2       | 82.0           | -9    | 1.00 | ok     |
| 9     | 16.54-17.66 | 8      | F2       | 87.3           | +1    | 1.00 | ok     |
| 10    | 18.37-19.80 | 9      | F#2      | 92.0           | -9    | 0.84 | ok     |
| 11    | 20.24-21.34 | 10     | G2       | 97.5           | -9    | 0.99 | ok     |
| 12    | 22.05-23.02 | 11     | G#2      | 103.9          | +1    | 1.00 | ok     |
| 13    | 23.61-24.61 | 12     | A2       | 109.4          | -9    | 1.00 | ok     |
| 14    | 25.40-26.44 | 13     | A#2      | 116.6          | +1    | 1.00 | ok     |
| 15    | 27.18-28.57 | 14     | B2       | 123.5          | +1    | 0.95 | ok     |
| 16    | 28.85-30.23 | 15     | C3       | 130.9          | +1    | 0.97 | ok     |
| 17    | 30.63-31.92 | 16     | C#3      | 139.4          | +11   | 0.87 | ok     |
| 18    | 32.62-33.66 | 17     | D3       | 147.7          | +11   | 0.99 | ok     |
| 19    | 34.35-35.40 | 18     | D#3      | 155.6          | +1    | 0.99 | ok     |
| 20    | 36.39-37.40 | 19     | E3       | 164.9          | +1    | 1.00 | ok     |
| 21    | 38.68-40.30 | 20     | F3       | 174.7          | +1    | 1.00 | ok     |

## M1. Evidencia de la auditoria: verdadera frente a falsas

Evidencia = pico espectral en la fundamental / tamano del trozo (lo que audit_notes usa).
V/F > 1: la verdadera gana. 'decision' = salida real de audit_notes si recibe la altura falsa.

| traste | nota | evid. verdadera | V/F +1 st | decision +1 st | V/F -1 st | decision -1 st | V/F +8va | decision +8va | V/F -8va | decision -8va | decision verdadera |
|--------|------|-----------------|-----------|----------------|-----------|----------------|----------|---------------|----------|---------------|--------------------|
| 0      | A1   | 0.0259          | 1.79      | deja           | 1.10      | deja           | 0.95     | deja          | 47.00    | descarta      | mantiene           |
| 1      | A#1  | 0.0368          | 1.47      | deja           | 1.22      | deja           | 0.88     | deja          | 210.92   | descarta      | mantiene           |
| 2      | B1   | 0.0365          | 1.75      | deja           | 1.21      | deja           | 1.03     | deja          | 181.98   | descarta      | mantiene           |
| 3      | C2   | 0.0573          | 1.53      | deja           | 1.51      | deja           | 1.04     | deja          | 140.49   | descarta      | mantiene           |
| 4      | C#2  | 0.0652          | 1.79      | deja           | 1.33      | deja           | 1.14     | deja          | 192.74   | descarta      | mantiene           |
| 5      | D2   | 0.0607          | 1.92      | deja           | 1.45      | deja           | 1.23     | deja          | 78.12    | descarta      | mantiene           |
| 6      | D#2  | 0.074           | 1.91      | deja           | 1.74      | deja           | 1.24     | deja          | 149.06   | descarta      | mantiene           |
| 7      | E2   | 0.0857          | 2.07      | deja           | 1.59      | deja           | 1.49     | deja          | 89.46    | deja          | mantiene           |
| 8      | F2   | 0.0984          | 2.20      | deja           | 1.84      | deja           | 1.88     | corrige       | 108.87   | deja          | mantiene           |
| 9      | F#2  | 0.105           | 3.09      | deja           | 1.66      | deja           | 2.42     | corrige       | 98.13    | deja          | mantiene           |
| 10     | G2   | 0.114           | 3.14      | deja           | 1.98      | deja           | 2.97     | corrige       | 161.50   | deja          | mantiene           |
| 11     | G#2  | 0.114           | 3.34      | deja           | 2.39      | deja           | 3.71     | corrige       | 203.63   | deja          | mantiene           |
| 12     | A2   | 0.116           | 4.27      | deja           | 2.48      | deja           | 4.87     | corrige       | 263.88   | deja          | mantiene           |
| 13     | A#2  | 0.119           | 4.08      | deja           | 3.49      | deja           | 6.99     | corrige       | 241.21   | deja          | mantiene           |
| 14     | B2   | 0.123           | 4.21      | deja           | 7.36      | deja           | 10.57    | corrige       | 284.87   | deja          | mantiene           |
| 15     | C3   | 0.125           | 5.19      | deja           | 8.82      | deja           | 16.82    | corrige       | 293.82   | deja          | mantiene           |
| 16     | C#3  | 0.127           | 3.91      | deja           | 32.25     | deja           | 27.28    | corrige       | 274.99   | deja          | mantiene           |
| 17     | D3   | 0.13            | 3.28      | deja           | 27.73     | deja           | 39.90    | corrige       | 297.09   | deja          | mantiene           |
| 18     | D#3  | 0.131           | 14.51     | deja           | 25.79     | deja           | 22.12    | corrige       | 262.96   | deja          | mantiene           |
| 19     | E3   | 0.131           | 32.61     | deja           | 24.04     | deja           | 19.98    | corrige       | 500.50   | deja          | mantiene           |
| 20     | F3   | 0.131           | 33.80     | deja           | 8.81      | deja           | 10.90    | corrige       | 452.34   | deja          | mantiene           |

| falsa | verdadera gana (evidencia) | audit corrige | audit descarta | audit deja la falsa |
|-------|----------------------------|---------------|----------------|---------------------|
| +1 st | 100% (21/21)               | 0/21          | 0/21           | 21/21               |
| -1 st | 100% (21/21)               | 0/21          | 0/21           | 21/21               |
| +8va  | 90% (19/21)                | 13/21         | 0/21           | 8/21                |
| -8va  | 100% (21/21)               | 0/21          | 7/21           | 14/21               |

Verdadera gana a las 4 falsas a la vez: 90% (19/21).

## M2. Puntaje de auto-mejora: correcta frente a corrompidas

30 sorteos por tipo, semilla 0, rejilla de 0.05 s. Separacion = puntaje correcta - puntaje corrompida (>0: la correcta gana).

| corrupcion | notas movidas | correcta | corrompida (media) | separacion media | sep. min | sep. max | correcta gana | separacion por parte (media)                                    |
|------------|---------------|----------|--------------------|------------------|----------|----------|---------------|-----------------------------------------------------------------|
| semitono   | 2             | 0.5343   | 0.5182             | +0.0161          | +0.0058  | +0.0265  | 100%          | onset_f1 +0.0000, chroma +0.0401, cqt +0.0135, envelope +0.0000 |
| octava     | 2             | 0.5343   | 0.5304             | +0.0039          | +0.0005  | +0.0096  | 100%          | onset_f1 +0.0000, chroma -0.0029, cqt +0.0328, envelope +0.0001 |

Desglose de la correcta: {'onset_f1': 0.3614, 'chroma': 0.732, 'cqt': 0.5392, 'envelope': 0.4714}

## M3. Fundamental frente a segundo armonico

Picos con la misma ventana que la auditoria (primeros 0.4 s del corte). Energia = magnitud al cuadrado.

| traste | nota | f0 (Hz) | pico f0  | pico 2f0 | energia f0/2f0 | dB    | domina             |
|--------|------|---------|----------|----------|----------------|-------|--------------------|
| 0      | A1   | 55.0    | 229      | 240      | 0.91           | -0.4  | 2o armonico domina |
| 1      | A#1  | 58.3    | 325      | 368      | 0.78           | -1.1  | 2o armonico domina |
| 2      | B1   | 61.7    | 322      | 314      | 1.05           | +0.2  | f0 domina          |
| 3      | C2   | 65.4    | 505      | 484      | 1.09           | +0.4  | f0 domina          |
| 4      | C#2  | 69.3    | 575      | 506      | 1.29           | +1.1  | f0 domina          |
| 5      | D2   | 73.4    | 536      | 436      | 1.51           | +1.8  | f0 domina          |
| 6      | D#2  | 77.8    | 652      | 526      | 1.54           | +1.9  | f0 domina          |
| 7      | E2   | 82.4    | 756      | 506      | 2.23           | +3.5  | f0 domina          |
| 8      | F2   | 87.3    | 868      | 462      | 3.52           | +5.5  | f0 domina          |
| 9      | F#2  | 92.5    | 925      | 382      | 5.88           | +7.7  | f0 domina          |
| 10     | G2   | 98.0    | 1e+03    | 338      | 8.80           | +9.4  | f0 domina          |
| 11     | G#2  | 103.8   | 1.01e+03 | 272      | 13.75          | +11.4 | f0 domina          |
| 12     | A2   | 110.0   | 1.02e+03 | 210      | 23.74          | +13.8 | f0 domina          |
| 13     | A#2  | 116.5   | 1.05e+03 | 151      | 48.91          | +16.9 | f0 domina          |
| 14     | B2   | 123.5   | 1.09e+03 | 103      | 111.67         | +20.5 | f0 domina          |
| 15     | C3   | 130.8   | 1.11e+03 | 65.8     | 282.98         | +24.5 | f0 domina          |
| 16     | C#3  | 138.6   | 1.12e+03 | 41.2     | 744.09         | +28.7 | f0 domina          |
| 17     | D3   | 146.8   | 1.15e+03 | 28.8     | 1591.86        | +32.0 | f0 domina          |
| 18     | D#3  | 155.6   | 1.16e+03 | 52.3     | 489.34         | +26.9 | f0 domina          |
| 19     | E3   | 164.8   | 1.15e+03 | 57.6     | 399.26         | +26.0 | f0 domina          |
| 20     | F3   | 174.6   | 1.15e+03 | 106      | 118.73         | +20.7 | f0 domina          |
