# Medicion de la auditoria: E.wav

Cuerda E, trastes 0-20, nivel de auditoria 'normal'.

## Verificacion del etiquetado

| corte | tiempo (s)  | traste | esperada | f0 medida (Hz) | cents | voz  | estado |
|-------|-------------|--------|----------|----------------|-------|------|--------|
| 1     | 1.34-2.57   | 0      | E1       | 41.0           | -9    | 1.00 | ok     |
| 2     | 3.56-4.78   | 1      | F1       | 43.7           | +1    | 1.00 | ok     |
| 3     | 5.55-6.82   | 2      | F#1      | 46.3           | +1    | 1.00 | ok     |
| 4     | 7.35-8.63   | 3      | G1       | 49.3           | +11   | 1.00 | ok     |
| 5     | 9.37-10.51  | 4      | G#1      | 52.2           | +11   | 1.00 | ok     |
| 6     | 11.31-12.47 | 5      | A1       | 55.3           | +11   | 1.00 | ok     |
| 7     | 13.17-14.27 | 6      | A#1      | 58.6           | +11   | 1.00 | ok     |
| 8     | 14.87-15.98 | 7      | B1       | 62.1           | +11   | 1.00 | ok     |
| 9     | 16.72-17.93 | 8      | C2       | 65.8           | +11   | 0.98 | ok     |
| 10    | 18.61-19.70 | 9      | C#2      | 69.7           | +11   | 0.98 | ok     |
| 11    | 20.45-21.58 | 10     | D2       | 73.9           | +11   | 1.00 | ok     |
| 12    | 22.24-23.60 | 11     | D#2      | 77.8           | +1    | 0.93 | ok     |
| 13    | 23.93-25.01 | 12     | E2       | 82.9           | +11   | 1.00 | ok     |
| 14    | 25.62-26.78 | 13     | F2       | 87.8           | +11   | 1.00 | ok     |
| 15    | 27.45-28.98 | 14     | F#2      | 92.5           | +1    | 0.95 | ok     |
| 16    | 29.23-30.31 | 15     | G2       | 98.0           | +1    | 1.00 | ok     |
| 17    | 31.03-32.09 | 16     | G#2      | 103.9          | +1    | 1.00 | ok     |
| 18    | 32.75-33.80 | 17     | A2       | 110.0          | +1    | 1.00 | ok     |
| 19    | 34.50-35.57 | 18     | A#2      | 117.9          | +21   | 1.00 | ok     |
| 20    | 36.58-37.73 | 19     | B2       | 125.0          | +21   | 1.00 | ok     |
| 21    | 38.53-39.68 | 20     | C3       | 131.6          | +11   | 1.00 | ok     |

## M1. Evidencia de la auditoria: verdadera frente a falsas

Evidencia = pico espectral en la fundamental / tamano del trozo (lo que audit_notes usa).
V/F > 1: la verdadera gana. 'decision' = salida real de audit_notes si recibe la altura falsa.

| traste | nota | evid. verdadera | V/F +1 st | decision +1 st | V/F -1 st | decision -1 st | V/F +8va | decision +8va | V/F -8va | decision -8va | decision verdadera |
|--------|------|-----------------|-----------|----------------|-----------|----------------|----------|---------------|----------|---------------|--------------------|
| 0      | E1   | 0.0223          | 1.14      | deja           | 1.17      | descarta       | 0.33     | deja          | 23.01    | descarta      | mantiene           |
| 1      | F1   | 0.0286          | 1.19      | deja           | 1.22      | deja           | 0.46     | deja          | 33.95    | descarta      | mantiene           |
| 2      | F#1  | 0.0365          | 1.23      | deja           | 1.31      | deja           | 0.58     | deja          | 68.57    | descarta      | mantiene           |
| 3      | G1   | 0.0442          | 1.18      | deja           | 1.37      | deja           | 0.70     | deja          | 53.71    | descarta      | mantiene           |
| 4      | G#1  | 0.0535          | 1.19      | deja           | 1.35      | deja           | 0.86     | deja          | 76.23    | descarta      | mantiene           |
| 5      | A1   | 0.0674          | 1.15      | deja           | 1.65      | deja           | 1.20     | deja          | 116.19   | descarta      | mantiene           |
| 6      | A#1  | 0.0699          | 1.14      | deja           | 1.68      | deja           | 1.12     | deja          | 69.05    | descarta      | mantiene           |
| 7      | B1   | 0.0765          | 1.15      | deja           | 1.98      | deja           | 1.17     | deja          | 113.93   | descarta      | mantiene           |
| 8      | C2   | 0.088           | 1.11      | deja           | 2.75      | deja           | 1.44     | deja          | 84.97    | descarta      | mantiene           |
| 9      | C#2  | 0.0942          | 1.25      | deja           | 1.98      | deja           | 1.61     | corrige       | 125.90   | descarta      | mantiene           |
| 10     | D2   | 0.101           | 1.40      | deja           | 2.03      | deja           | 2.04     | corrige       | 156.80   | descarta      | mantiene           |
| 11     | D#2  | 0.109           | 1.65      | deja           | 1.88      | deja           | 2.25     | corrige       | 159.04   | descarta      | mantiene           |
| 12     | E2   | 0.115           | 1.45      | deja           | 2.36      | deja           | 2.60     | corrige       | 183.18   | deja          | mantiene           |
| 13     | F2   | 0.123           | 1.53      | deja           | 2.75      | deja           | 3.38     | corrige       | 230.15   | deja          | mantiene           |
| 14     | F#2  | 0.126           | 1.76      | deja           | 2.76      | deja           | 4.60     | corrige       | 181.66   | deja          | mantiene           |
| 15     | G2   | 0.126           | 3.36      | deja           | 1.94      | deja           | 5.03     | corrige       | 299.44   | deja          | mantiene           |
| 16     | G#2  | 0.129           | 2.72      | deja           | 2.72      | deja           | 8.92     | corrige       | 151.37   | deja          | mantiene           |
| 17     | A2   | 0.131           | 2.29      | deja           | 4.84      | deja           | 17.19    | corrige       | 203.89   | deja          | mantiene           |
| 18     | A#2  | 0.133           | 1.54      | deja           | 25.61     | deja           | 38.43    | corrige       | 356.78   | deja          | mantiene           |
| 19     | B2   | 0.133           | 1.56      | deja           | 27.12     | deja           | 46.47    | corrige       | 720.50   | deja          | mantiene           |
| 20     | C3   | 0.132           | 2.28      | deja           | 20.48     | deja           | 70.71    | corrige       | 607.15   | deja          | mantiene           |

| falsa | verdadera gana (evidencia) | audit corrige | audit descarta | audit deja la falsa |
|-------|----------------------------|---------------|----------------|---------------------|
| +1 st | 100% (21/21)               | 0/21          | 0/21           | 21/21               |
| -1 st | 100% (21/21)               | 0/21          | 1/21           | 20/21               |
| +8va  | 76% (16/21)                | 12/21         | 0/21           | 9/21                |
| -8va  | 100% (21/21)               | 0/21          | 12/21          | 9/21                |

Verdadera gana a las 4 falsas a la vez: 76% (16/21).

## M2. Puntaje de auto-mejora: correcta frente a corrompidas

30 sorteos por tipo, semilla 0, rejilla de 0.05 s. Separacion = puntaje correcta - puntaje corrompida (>0: la correcta gana).

| corrupcion | notas movidas | correcta | corrompida (media) | separacion media | sep. min | sep. max | correcta gana | separacion por parte (media)                                    |
|------------|---------------|----------|--------------------|------------------|----------|----------|---------------|-----------------------------------------------------------------|
| semitono   | 2             | 0.5440   | 0.5302             | +0.0138          | +0.0073  | +0.0190  | 100%          | onset_f1 +0.0000, chroma +0.0334, cqt +0.0138, envelope -0.0000 |
| octava     | 2             | 0.5440   | 0.5397             | +0.0043          | +0.0012  | +0.0098  | 100%          | onset_f1 +0.0000, chroma -0.0021, cqt +0.0331, envelope +0.0001 |

Desglose de la correcta: {'onset_f1': 0.3704, 'chroma': 0.7441, 'cqt': 0.578, 'envelope': 0.4482}

## M3. Fundamental frente a segundo armonico

Picos con la misma ventana que la auditoria (primeros 0.4 s del corte). Energia = magnitud al cuadrado.

| traste | nota | f0 (Hz) | pico f0  | pico 2f0 | energia f0/2f0 | dB    | domina             |
|--------|------|---------|----------|----------|----------------|-------|--------------------|
| 0      | E1   | 41.2    | 196      | 596      | 0.11           | -9.6  | 2o armonico domina |
| 1      | F1   | 43.7    | 252      | 553      | 0.21           | -6.8  | 2o armonico domina |
| 2      | F#1  | 46.2    | 322      | 553      | 0.34           | -4.7  | 2o armonico domina |
| 3      | G1   | 49.0    | 389      | 557      | 0.49           | -3.1  | 2o armonico domina |
| 4      | G#1  | 51.9    | 472      | 549      | 0.74           | -1.3  | 2o armonico domina |
| 5      | A1   | 55.0    | 594      | 497      | 1.43           | +1.6  | f0 domina          |
| 6      | A#1  | 58.3    | 616      | 553      | 1.24           | +0.9  | f0 domina          |
| 7      | B1   | 61.7    | 675      | 578      | 1.36           | +1.3  | f0 domina          |
| 8      | C2   | 65.4    | 776      | 540      | 2.07           | +3.2  | f0 domina          |
| 9      | C#2  | 69.3    | 830      | 515      | 2.60           | +4.2  | f0 domina          |
| 10     | D2   | 73.4    | 894      | 438      | 4.17           | +6.2  | f0 domina          |
| 11     | D#2  | 77.8    | 965      | 428      | 5.08           | +7.1  | f0 domina          |
| 12     | E2   | 82.4    | 1.02e+03 | 391      | 6.76           | +8.3  | f0 domina          |
| 13     | F2   | 87.3    | 1.09e+03 | 321      | 11.44          | +10.6 | f0 domina          |
| 14     | F#2  | 92.5    | 1.11e+03 | 242      | 21.12          | +13.2 | f0 domina          |
| 15     | G2   | 98.0    | 1.11e+03 | 221      | 25.29          | +14.0 | f0 domina          |
| 16     | G#2  | 103.8   | 1.14e+03 | 128      | 79.53          | +19.0 | f0 domina          |
| 17     | A2   | 110.0   | 1.16e+03 | 67.3     | 295.60         | +24.7 | f0 domina          |
| 18     | A#2  | 116.5   | 1.17e+03 | 30.5     | 1476.93        | +31.7 | f0 domina          |
| 19     | B2   | 123.5   | 1.18e+03 | 25.3     | 2159.91        | +33.3 | f0 domina          |
| 20     | C3   | 130.8   | 1.17e+03 | 16.5     | 4999.72        | +37.0 | f0 domina          |
