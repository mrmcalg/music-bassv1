# Mejoras a futuro

Pendientes detectados y no hechos. Cada uno dice qué pasa hoy, qué haría falta y cómo medirlo.
Historial de lo ya hecho: `mediciones/bucle/registro.md`.

## Ritmo y compás (math rock, grabaciones en vivo)

La app solo está probada con grabaciones de estudio en 4/4 y con tempo estable (Odisseo). El formulario
de n8n lo avisa. Lo siguiente sale de cómo está hecho el código, no de haberlo probado con math rock.

| situación | qué pasa hoy |
|---|---|
| Altura y momento de cada nota | Bien: Basic Pitch y los tiempos reales no dependen del compás. |
| Compás impar con tempo fijo (7/8, 5/4) | La rejilla de semicorcheas sirve, pero los compases se parten cada 16 (`SLOTS = 16`, 4/4): las barras quedan mal. |
| Cambios de compás | Igual, peor: las barras se descuadran en cada cambio. |
| Cambios de tempo | La rejilla tiene un solo tempo (`tempo_peaks` elige el dominante): las demás secciones se corren. |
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
- Compás fijo en 4/4; sin tresillos ni cambios de compás (avisa si un compás no suma 8 corcheas).
- Hammer-on / pull-off (arco entre trastes distintos de la misma cuerda): sin probar, ninguna de las
  dos tabs los tiene (en The Strokes quedan 1 h y 1 p en las dobles cuerdas del final, probablemente
  slides mal leídos). Prioridad baja: el usuario indica que en bajo se usan poco.
- Slides: corregido el 2026-11-23 (barra en el cruce, rayas largas, salto de renglón). Una raya que
  cruza dos dobles cuerdas a la vez puede quedar como h/p en la segunda voz.
- Dobles cuerdas: se leen (The Strokes c.172-198), pero el evaluador todavía no compara la segunda voz
  ni la cuerda/traste (digitación).

## Slides en la app

La app no detecta slides. Lo medido (registro, "Slides (2026-11-23)"): en un slide la f0 se desliza
0.1-0.3 s antes de la llegada. Tramos de f0 continuos (pasos <= 0.5 semitono, >= 2 semitonos) hallan
26/49 slides de The Strokes con 70 % de precisión, pero dan 37 falsas alarmas en Odisseo. Un mínimo de
~2.6 semitonos parece separar, pero se vio con Odisseo: hace falta una tercera canción con tab oficial
de UG y stem para validarlo. Luego: quitar las notas intermedias falsas dentro del slide y dibujar la
raya en el PDF (y `/` `\` en el texto, como UG).

## Duraciones

La app deja las notas 1 semicorchea cortas más veces que largas (The Strokes 127 contra 20; Odisseo 59
contra 36): el PDF sale con silencios cortos de más. Corregir ese sesgo es un umbral nuevo: fijarlo en
una canción y validarlo en otra.

## Evaluación

- El final de The Strokes (desde ~263 s, c.181-197) casi no suena en el stem, pero la tab sigue: 83 de
  sus 192 `faltan` caen ahí. El evaluador debería separarlas o cortar la referencia donde el stem calla.

- La mezcla completa no es determinista: el Demucs de la app (`htdemucs`) aplica un desplazamiento al
  azar y la misma configuración da tabs distintas. Fijar la semilla permitiría evaluar también el camino
  de la mezcla (`--mezcla`). Además el flujo n8n separa con `htdemucs_ft` (M02) y la app con `htdemucs`.
- `herramientas/rastrear_notas.py` y `herramientas/medir_estribillos.py` tienen fijados 165 bpm y el
  compás 17 de The Strokes: solo sirven para esa canción.
- El puntaje casi no ve la octava: `chroma` (0.35), `onset_f1` (0.35) y `envelope` (0.15) no distinguen
  octavas; solo `cqt` (0.15). Los errores de octava dependen de `clean`, que se elige por ritmo.

## Seguridad (solo si deja de ser local)

- La app no valida la cabecera `Host` ni el `Origin`. Una página abierta en el navegador puede mandar
  peticiones a `127.0.0.1` (CSRF; con DNS rebinding, también leer las respuestas). Arreglo: aceptar solo
  `127.0.0.1`, `localhost` y `host.docker.internal`, y rechazar `Origin` ajeno en lo que no sea GET.
- `requirements.txt` no fija versiones: generar `requirements-fijo.txt` con hashes (`Dockerfile` e
  `iniciar.bat` ya lo usan si existe) y revisarlo con `pip-audit`.
