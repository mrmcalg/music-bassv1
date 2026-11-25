# Notacion de tablatura: que dicen las guias y que cubre la app (2026-11-16)

Fuentes (copias locales, fuera del repo, en `..\recursos online\`):
- `como leer un tab.md`: "Guide To Tab Notation", Ultimate Guitar, 2003. Simbolos de tab en texto y
  como escribir una tab legible.
- `recursos tab teoria.md`: "Ultimate Guide to Reading Standard Notation for Guitar", Guitar Gear
  Finder, 2020. Pentagrama, figuras ritmicas, ligaduras, repeticiones.

Las dos son guias de guitarra; aqui solo se recoge lo que aplica al bajo de 4 cuerdas.
Nada de este documento esta medido salvo donde se cita una medicion de `mediciones/`.

## 1. Lo que la notacion puede decir y lo que hace la app

| elemento | simbolo habitual | la app |
|---|---|---|
| cuerda y traste | numero sobre la linea | si |
| notas a la vez | cifras en la misma columna | si, maximo 2 (`to_voices`) |
| hammer-on / pull-off | `5h7`, `7p5` | no (apagado desde 2026-11-25, `pipeline.MARCAR_LIGADOS`): las `h`/`p` estimadas por el ataque (`legato_flags`) eran casi todas falsas |
| slide arriba / abajo | `7/9`, `9\7`, a veces `s` | no |
| slide sin nota de salida o llegada | `/7`, `7\` | no |
| nota muerta (apagada, percusiva) | `x` | no |
| vibrato | `v` o `~` | no |
| bend y release | `7b9`, `9r7` | no (raro en bajo) |
| armonico natural | `<12>` | no |
| nota de adorno u opcional | `(5)` | no |
| tapping | `t` | no |
| slap / pop | `s` / `p` debajo de las lineas | no |
| barras de compas | `\|` | si |
| afinacion | cabecera de la tab | solo estandar E A D G |
| compas (metrica) | 4/4, 3/4, 6/8 | solo 4/4 |
| tempo | negra = N | si (BPM) |
| duracion de cada nota | figuras (redonda ... fusa), puntillo, tresillo | no: solo la posicion en el compas |
| ligadura de prolongacion | curva entre dos notas iguales | no |
| silencios | figuras de silencio | no (hueco vacio) |
| secciones y repeticiones | etiquetas "Verso", `\|: :\|`, casillas 1-3 / 4 | no |
| leyenda de simbolos | lista al principio | si, en el PDF (h, p, dobles cuerdas) |
| exportar en texto | tab ASCII, lineas de 60 caracteres como maximo | si, `render_text` (boton "Descargar texto") |

Choque de simbolos: en bajo `p` puede ser pull-off (sobre la linea) o pop (debajo). Si algun dia se
anade slap/pop, hay que separarlos.

Las guias dicen que la tab en texto casi nunca da duraciones; la oficial en PDF si las da (pentagrama
encima). Los comentarios de la guia de Ultimate Guitar avisan de que las tabs "oficiales/pro" usan
simbolos distintos a los de la guia y que no hay un glosario unico.

## 2. Relacion con lo medido en The Strokes (`mediciones/otras_notas_The Strokes/informe.md`)

Definiciones de las guias:
- Slide: solo se pulsa la primera nota; las demas suenan por el sustain, sin ataque nuevo.
- Hammer-on / pull-off: igual, solo se pulsa la primera.
- Ligadura entre dos notas iguales: la segunda continua la primera; no se vuelve a pulsar.
- Una negra dura lo mismo que dos corcheas, pero es un solo ataque.

| fallo medido | que dice la notacion | lectura |
|---|---|---|
| 17 G#2 fuera de la tab, 16 junto a un slide de la tab | el slide se escribe con su nota de salida y la de llegada; las intermedias no se escriben | encaja con la suposicion del informe (nota de paso del slide). Sigue sin medir. |
| 19 negras partidas en dos ataques de la misma altura | negra = un ataque; dos corcheas = dos ataques | el criterio medido (ataque del audio en la frontera, AUC 0.02) es justo la diferencia que define la notacion. Esto no valida el umbral 2.0: solo dice que el rasgo es el correcto. |
| 10 faltantes en la corchea 7 (nota de salida del slide) | la nota de salida es la que se pulsa | Basic Pitch no la da (medido); la notacion no explica por que. |
| `h`/`p` por ataque suave | solo se pulsa la primera nota | ya es lo que hace `legato_flags`. |

Prueba posible, no hecha: si las G#2 son notas de paso de un slide, deberian tener poco ataque propio
(`attack_ratio` bajo) y estar entre dos notas que si lo tienen.

## 3. Mejoras que salen de las guias (no implementadas)

1. Slides: escribir `C3\F2` en vez de una nota de paso (G#2). Necesita detectar el deslizamiento de
   altura en el audio; afecta a 17 notas medidas en The Strokes.
2. Hecho (2026-11-16): exportar la tab en texto ASCII (`render_text`, ver `README.md`). No toca la
   transcripcion.
3. Duraciones: distinguir negra de dos corcheas en la salida. Hoy la tab solo da posiciones
   (ver "Limitaciones conocidas" en `README.md`).
4. Notas muertas `x`, etiquetas de seccion y repeticiones: menos prioridad.
