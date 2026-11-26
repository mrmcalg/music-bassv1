# Bass Tab Local

mp3 -> stem de bajo (Demucs) -> notas (Basic Pitch) -> rejilla rítmica (librosa)
-> cuerda/traste (Viterbi) -> tablatura editable en el navegador -> PDF (reportlab).

Todo corre en tu máquina. El servidor escucha solo en 127.0.0.1.

## Instalación
1. Instala ffmpeg (necesario para leer mp3 con Demucs).
2. Crea un entorno virtual y instala dependencias:
       python -m venv .venv
       source .venv/bin/activate        # Windows: .venv\Scripts\activate
       pip install -r requirements.txt
3. Ejecuta:
       python app.py
4. Abre http://127.0.0.1:8010 (puerto por defecto; cámbialo con la variable `BASSTAB_PORT`.
   El 8000 lo usa M02, el separador).

La primera ejecución descarga los pesos del modelo de Demucs (requiere internet
una sola vez). Después funciona sin conexión.

## Bajo ya aislado (modo por defecto)
Si subes un archivo que ya es solo el bajo (por ejemplo, un stem separado con otra herramienta),
deja marcada la casilla "Este archivo ya es solo el bajo". La app lo convierte a WAV mono con
ffmpeg y se salta Demucs, así que tarda mucho menos. Desmárcala si subes la canción completa.
Mejor calidad de entrada (WAV o mp3 de alta tasa) probablemente ayude, pero no está medido.

## Reproducción y resaltado
Al terminar, el audio subido queda cargado en el reproductor de la página.
- **▶ Reproducir**: la nota que suena se resalta en la tablatura, con cursor y compás activo.
- **Fuente**: Original, Tablatura (sintetizador simple del navegador: tocará lo que dice la
  tab, útil para comparar de oído sin tocar el bajo) o Ambos.
- **Velocidad** 0.5× / 0.75× / 1× y **bucle** entre compás A y B (para revisar solo lo dudoso).
- Clic en el número de un compás: el audio salta ahí. **Ajuste (ms)** corrige desfases.
- Si el resaltado va un poco desplazado, usa los botones ◀◀ ◀ ▶ ▶▶ (mueven la rejilla de compases).

## Pista de audio (onda + barra)
Debajo del reproductor hay una pista como en un editor: la onda del audio subido se desplaza
bajo una **barra roja fija** (el instante actual) y las notas detectadas aparecen como bloques
con su nombre. Clic en la pista = saltar a ese instante. El *Ajuste de sincronía* mueve los
bloques respecto a la onda, así ves el desfase a ojo. La barra roja de la tablatura también
aparece desde el inicio. La onda se calcula en tu navegador; si no puede decodificar el formato,
se muestran igual los bloques de nota.

## Bajo virtual (auditoría por oído)
Mástil de 4 cuerdas y 20 trastes dentro de la app, sin servicios externos.
- Durante la reproducción muestra la nota actual (círculo lleno), la **anterior** y la
  **siguiente** (círculos discontinuos): sirve para ver los saltos 3 → 7 → 3 sobre el mástil.
- Clic en cualquier casilla: suena esa nota y se compara con la nota de la tab en ese momento:
  "coincide", "misma nota en otra octava" o "difiere ±N semitonos".
- Es una comprobación manual: tú decides qué nota oyes. No mide el audio automáticamente.

## Saltos de mano (traste 3 → 7 → 3)
- Los saltos de 4 o más trastes entre notas seguidas se marcan con un anillo naranja y se
  cuentan arriba.
- Clic sobre una nota: menú con las otras posiciones donde suena esa misma nota (misma altura,
  distinta cuerda/traste), cambiar la nota o borrarla.
- Deslizador **Quedarse en posición** + **Recalcular digitación**: vuelve a elegir cuerdas y
  trastes sin cambiar las alturas. Más peso = menos movimiento de mano.
- Cuando cambias solo la posición de una nota, se conserva su tiempo real.

## Mover una nota arrastrando
Al pasar el ratón sobre una nota aparece la manito (cursor "agarrar"). Mantén pulsado y arrastra:
- **Horizontal (misma cuerda)**: la nota cambia de tiempo (otro hueco o compás); la altura no cambia.
- **Vertical (otra cuerda)**: la nota pasa a otra cuerda **con el mismo traste** (cambia la altura).
- Un recuadro punteado muestra el destino: verde = libre, rojo = ocupado (no se mueve). **Esc** cancela.
- Un clic sin arrastrar sigue abriendo el menú de posiciones alternativas.
- La nota movida pierde su tiempo real (usa la rejilla) y sus marcas h/p; la doble cuerda se
  conserva solo si no cambia de cuerda. Las marcas h/p de la nota siguiente no se recalculan.
- Solo con ratón o lápiz; en pantalla táctil se sigue usando el menú.

## Hammer-on y pull-off (marcas h / p)
La tab marca en ámbar una **h** (hammer-on, ligado ascendente) o una **p** (pull-off, ligado
descendente) a la izquierda de la nota, y también aparece en el PDF (leyenda: "h = hammer-on,
p = pull-off"). El contador de arriba muestra cuántos hay.
Cómo se decide (`legato_flags` y `build_arts` en `pipeline.py`): una nota es ligado solo si
1. tiene distinta altura que la anterior,
2. empieza a menos de `LEGATO_GAP` = 0.12 s del final de la anterior, y
3. su ataque es suave: `attack_ratio` < `legato_ratio` (por defecto 1.3; menos de eso = no se volvió a pulsar).
Además, la digitación (Viterbi) penaliza con `LEGATO_PENALTY` = 50 cambiar de cuerda en un ligado,
así que ligado y misma cuerda van juntos. La marca solo se pone si, ya digitadas, las dos notas
quedaron en la misma cuerda y en trastes distintos: **h** si el traste sube, **p** si baja.
- Pasa el cursor sobre la marca para ver "Hammer-on (ligado ascendente)" o "Pull-off (ligado descendente)".
- Si editas o borras esa nota a mano, su marca se elimina.
- `legato_ratio` es uno de los parámetros que ajusta la auto-mejora (1.15 / 1.3 / 1.5).
- Es una estimación a partir del audio: puede marcar de más o de menos.

## Dobles cuerdas
El bajo es casi monofónico, pero si dos notas empiezan casi a la vez se escriben en la **misma
columna**, en dos cuerdas (en la página, la segunda cifra aparece con el aviso "Dos notas a la vez";
el PDF lo explica en la leyenda: "dos cifras en la misma columna suenan a la vez").
Reglas (`to_voices`, `quantize`, `build_extras`):
- Se agrupan las notas cuyo inicio difiere menos de 40 ms y se conservan **como máximo 2** por grupo
  (la más grave primero; manda la más fuerte).
- Se descarta la segunda si repite la misma altura, si es un **armónico** de la otra
  (diferencia de 12, 19 o 24 semitonos) o si suena a menos de la mitad del volumen de la primera
  (`SIMUL_MIN_REL` = 0.5).
- Al cuantizar, si dos notas caen en el mismo hueco de semicorchea se aplican las mismas reglas.
- La primera nota se digita con Viterbi como siempre; la segunda va en **otra cuerda**, lo más cerca
  posible de la mano (`place_extra`).
- Si una nota principal sigue sonando cuando empieza el grupo siguiente, se recorta.
- Contador: "N dobles cuerdas" en la línea de arriba.
- Al recalcular la digitación (**Recalcular digitación**) las dobles cuerdas se reubican también.

## Ritmo en el PDF y en la web (como las tabs oficiales de Ultimate Guitar)
La tab de la web, el mezclador y sus copias offline muestran el mismo ritmo que el PDF (`static/tabcore.js`,
mismo cálculo que `pipeline.py`; `tests/test_tabcore_ritmo.py` compara las dos versiones con node).
Las copias offline se rehacen al arrancar la app si cambió `pipeline.py` o la interfaz.

El PDF dibuja, debajo de la tab, el ritmo de cada nota, como las tabs oficiales de Ultimate Guitar
(Guitar Pro):
- Plicas (corta para la blanca, ninguna para la redonda), barras que unen las corcheas y semicorcheas
  del mismo tiempo, banderas en las notas sueltas y puntillos.
- Dentro de la tab: silencios (redonda, blanca, negra, corchea, semicorchea), ligaduras sobre la cuerda
  (también entre compases) y ♩ = tempo sobre el primer compás.
- Duraciones: el fin real de cada nota (`times`), redondeado al hueco más cercano y cortado en el ataque
  siguiente (`build_rhythm` / `rhythm_from_tab`); se escriben con figuras de 4/4 (`split_figures`). Una
  nota editada a mano (sin tiempo real) dura hasta la siguiente.
- Espaciado: cada columna mide lo que necesita su cifra (`layout_rows`); el número de compases por fila varía.
- Signos dibujados con trazos propios (sin fuente musical). Tests: `tests/test_ritmo.py`, `tests/test_pdf_ritmo.py`.

## Tab en texto (botón "Descargar texto")
Descarga la misma tab que el PDF como texto ASCII (`.txt`), para pegarla en un foro o un editor.
Formato según `docs/notacion_tab.md` (guía de notación de tab de Ultimate Guitar):
- Cabecera: título, afinación (E A D G), 4/4, BPM aproximado y leyenda de símbolos.
- Cuatro líneas G D A E, barras `|` entre compases y el número de compás encima.
- Cada columna es una semicorchea. Si la columna lleva una cifra de dos dígitos (o `h`/`p`), se ensancha en las 4 cuerdas.
- Dos notas seguidas en la misma cuerda llevan un `-` entre ellas (si no, `3` y `3` se leerían `33`); `5h7` va junto.
  Por eso la separación de columnas da el ritmo de forma aproximada, no exacta.
- Se juntan compases en una línea mientras quepan en 60 caracteres; un compás más ancho va solo en su línea.
- Sin duraciones, como las tabs de texto de Ultimate Guitar: el ritmo va solo en el PDF.
- API: `POST /api/txt` (mismo cuerpo que `/api/pdf`) y `GET /api/projects/{id}/txt`. La copia offline guarda
  `<título>.txt` junto al PDF; offline se descarga esa copia (sin los cambios hechos offline).
- Código: `render_text` en `pipeline.py`; tests en `tests/test_texto.py`.

## Resumen de lo que muestra la línea de estado
`Aprox. <BPM> BPM · <compases> compases · <notas> notas · <saltos> saltos de 4+ trastes · <N> hammer-on · <N> pull-off ·
<N> dobles cuerdas · Parecido al bajo original: <%> …` (esto último solo con auto-mejora, con el desglose
ritmo / notas / octava) y debajo la línea **Auditoría contra el audio**.

## Auditoría contra el audio (limpieza)
Antes de armar la tab, cada nota candidata de Basic Pitch se contrasta con el espectro real
(`audit_notes`). Corrige o descarta, y la página lo resume en la línea "Auditoría contra el audio":
- **octava**: baja la nota una octava si hay más energía abajo (umbral `oct`);
- **fuera del alcance del bajo**: fuera de E1 (MIDI 28) … G2 + traste 20 (MIDI 63);
- **armónicos** de otra nota simultánea, **repetidas** y **demasiado flojas** (posible fuga de otro instrumento).

| Nivel | `oct` | `flojas` | `arm` |
|---|---|---|---|
| suave | 2.5 | 0.10 | 1.0 |
| normal | 1.5 | 0.25 | 0.7 |
| agresiva | 1.1 | 0.45 | 0.5 |
| ninguna | sin auditoría | | |

Si falta una nota que sí tocabas, prueba con limpieza Suave o Ninguna. `min_amp` (0.25) descarta
notas con amplitud baja y `min_len` (s) descarta notas más cortas; la auto-mejora también los ajusta.

## Notas dudosas / panel de concordancia
**No implementado.** No hay un panel de concordancia ni notas dudosas subrayadas en esta versión
del código. Lo más cercano: la línea de auditoría, el puntaje de auto-mejora y la comparación manual del
bajo virtual.

## Mezclador: tocar encima de la canción original (`/mixer?project=<carpeta>`)
Tercera URL del flujo n8n (campo `mezclador_y_tablatura`). Sirve para ver la tablatura del bajo mientras
oyes la canción por instrumentos y decides qué se oye.
- **Un solo play** para todo. Bajo, batería, voz y "otros" suenan a la vez (su suma es la mezcla original).
  Cada canal tiene **volumen**, **Silenciar** y **Solo**; hay también volumen general.
- **Tablatura (sintetizador)** es un canal más del mezclador, **silenciado al inicio** para que
  suene solo lo original. Actívalo para contrastarlo con el bajo real.
- Cursor y nota activa sobre la tab, compás clicable para saltar, barra de posición y "Seguir la tablatura".
  **Ajuste tab/audio (ms)** corrige un desfase a ojo.
- **Lee el proyecto de M03** (`GET /api/projects/<id>`); no guarda otra copia de la tab. Cada 2 s mira si
  guardaste cambios en el editor (**Guardar proyecto**) y redibuja la tab **sin parar el audio**.
- **Solo lectura**: la página no tiene código de guardado y se sirve con una política CSP (`form-action 'none'`,
  `connect-src 'self'`). Ojo: está en el mismo origen que la API, así que la CSP no puede impedir que alguien
  escriba a mano un `fetch` en la consola del navegador.
- Sin dependencias nuevas. Comparte con el editor el módulo `static/tabcore.js` (geometría, dibujo de la tab,
  cursor y sintetizador); `index.html` lo usa también y se comporta igual.
- Todo el audio se decodifica en memoria (4 stems estéreo ≈ 85 MB cada 4 min de canción) y se arranca con
  `AudioBufferSource` en el mismo instante del reloj de audio: los stems no pueden separarse durante la reproducción.
- **Corrección (carga de stems)**: antes la página podía quedarse en "Descargando y decodificando audio…". Sin un clic
  previo el navegador deja el `AudioContext` en `suspended` y `resume()` no resuelve nunca. Ahora la carga crea el contexto
  sin reanudarlo (`ensureCtx(false)`; `decodeAudioData` funciona suspendido) y solo se reanuda al pulsar ▶ (gesto del usuario).
  Mientras carga, el estado muestra "Descargando audio… N/total" y "Audio listo N/total".

### Proyecto guardado = abre y toca
Al crear el proyecto, n8n envía las URLs de los stems (`stems`, JSON `{nombre: url}`; M02 no se toca) y M03:
1. **copia los stems** a `projects/<proyecto>/stems/` (el proyecto ya no depende de M02 ni de n8n);
2. guarda en `project.json` la tab y los nombres de los stems (nunca se rehace la transcripción al abrir);
3. escribe `abrir-mezclador.html` y `abrir-tablatura.html` dentro de la carpeta: son lanzadores que
   **solo redirigen** a `http://127.0.0.1:<puerto>/…?project=…`. Necesitan M03 encendido: desde `file://` el
   origen es "null" y CORS bloquea las peticiones, por eso las páginas reales las sirve M03.
Solo se aceptan URLs de stems hacia 127.0.0.1/localhost. Los proyectos anteriores sin stems abren el mezclador
con solo el audio del bajo.

### Deriva entre stems (medida con tus archivos)
- Entre stems: 0 muestras de diferencia de longitud en las 2 canciones medidas (Desaparecer 3 788 928 muestras,
  16 Bits 2 882 304 @ 44.1 kHz) y desfase 0 entre cada stem y la suma de los demás (en 16 Bits, el bajo: 2 muestras = 0.05 ms).
- Suma de los 4 stems vs **mezcla original** de M01: los stems llegan **2120 muestras = 48.07 ms tarde** en las dos
  canciones (relación señal/residuo: −3 dB sin corregir, **22 dB** al corregirlo) y duran ≈ 75–82 ms más.
  Es un desfase fijo, típico del retardo del codificador mp3. No afecta al mezclador (solo usa stems) pero sí si
  comparas con la mezcla original en otro reproductor.
- El navegador decodifica el mp3 del bajo con **0 muestras** de diferencia respecto a ffmpeg, así que la tab queda
  alineada con lo que oyes.
- Sin medir: deriva con audio de muchos minutos o con otros navegadores; el sintetizador y el audio comparten el mismo reloj.

## Proyectos (flujo n8n M01 → M02 → M03)
Cada canción se guarda como proyecto en `projects/<canción (Bajo)>/` (variable `BASSTAB_PROJECTS`):
`project.json` (tab + título) y el audio con el mismo nombre. Se abre con `/?project=<carpeta>`;
los cambios de edición se guardan en el mismo proyecto.
- `POST /api/projects`: recibe `file` **o** `source_url` (solo `http(s)` hacia 127.0.0.1/localhost,
  para bajar el stem de M02 sin pasarlo por n8n), más `title`, `bpm`, `bass_only`, `clean`, `auto_improve`.
- `GET /api/projects/{id}`: estado (`running`/`done`/`error`) y etapa; al terminar, el proyecto.
- `PUT /api/projects/{id}`: guarda la tab editada. `GET .../audio`, `GET .../pdf` y `GET .../stems/<nombre>` (con Range): audio, PDF y stems.
- Campos extra de `POST /api/projects`: `stems` (JSON `{nombre: url}`), `consensus`, `auto_improve`.
- `n8n/bass-tab-flow.json`: flujo que encadena M01 (descarga de YouTube) → M02 (separar) →
  M03 (esta app) → PDF, con esperas y control de fallos. Los puertos se fijan en el nodo `Config`.
- `n8n/firewall-docker.ps1` (como Administrador): deja los puertos 7756, 8000 y 8010 accesibles
  solo desde las redes internas de Docker.

## Elegir velocidad o calidad (casillas al inicio)
Antes de generar, el formulario tiene dos casillas independientes; sin ninguna marcada es lo más rápido.
| Opción | Qué hace | Costo |
|---|---|---|
| (ninguna) | Transcripción directa con tus ajustes de BPM y limpieza | el más rápido |
| **Auto-mejora** | Sintetiza la tab, la compara con el bajo original y prueba tempo ×½/×2, `clean`, `min_amp`, `min_len`, `legato_ratio` (hasta 14 intentos) | + unos intentos baratos (no repite Basic Pitch) |
| **Consenso a varias velocidades** | Transcribe el bajo a 1×, 0.8× y 0.5× (ffmpeg `atempo`, mismo tono), reescala los tiempos y conserva solo las notas que coinciden en altura y ataque (±80 ms) en **al menos 2** velocidades | Basic Pitch corre 3 veces (~3× en esa etapa) |
Se pueden combinar: el consenso decide qué notas entran y la auto-mejora ajusta los parámetros sobre ellas.
La línea de estado muestra "Consenso (3 velocidades): X de Y notas con ≥2 votos". Si ffmpeg no puede
generar las copias lentas, se usa la detección normal. El consenso reduce errores al azar, **no** los
sistemáticos (un error que el modelo repite a todas las velocidades sigue ahí).
API: `auto_improve` y `consensus` (true/false) en `POST /api/transcribe` y `POST /api/projects`.
En n8n: el formulario tiene los desplegables `auto_mejora` y `consenso` (si/no, por defecto no).

## Auto-mejora
Casilla `auto_improve` (también en la API). La app sintetiza la tab como un bajo virtual, la compara con
el stem original y busca parámetros que suban el puntaje (0–1): tempo (los dos mejores tempos de la
rejilla, fijada una vez por canción, y ×½/×2 si no pierde notas por choque de huecos), `clean`, `min_amp`,
`min_len`, `merge_window`, `simul_min_rel` y, con consenso, `consensus_tol` y `consensus_votes`
(máx. 18 intentos, reutilizando las notas crudas de Basic Pitch; el consenso solo repite la votación).
- Puntaje = onsets F1 (0.35) + chroma (0.35) + CQT (0.15) + envolvente (0.15).
- **No es verdad de terreno**: no hay partitura de referencia. Sirve para comparar intentos de la
  misma canción, no para decir que la tab es correcta.
- Solo se buscan parámetros que el puntaje puede ver (altura y tiempo de las notas). `legato_ratio`
  no se busca: solo cambia cuerda y traste.
- Los mejores parámetros se guardan en `learned_params.json` (últimos 200). Punto de partida para
  canciones nuevas: la mediana del mejor intento de cada canción (un voto por canción).
- Evaluación a ciegas contra una tab oficial: `herramientas/evaluar_a_ciegas.py` (ver su docstring).
- Tests: `python -m pytest tests -q` (tab conocida → audio sintético → el puntaje debe premiar la correcta).

## ¿Estoy viendo la versión nueva?
La huella de la página se calcula sola con el contenido de `index.html` (no hay número que editar a mano): el servidor la graba al servir la página y `/api/version` devuelve la del archivo actual en disco. Si difieren, el aviso rojo indica que el navegador tiene una copia vieja (Ctrl+F5).
Bajo el título aparece "Versión de la página: una huella (hash) de `static/index.html` · servidor: `APP_VERSION` en `app.py`".
- Si no aparece esa línea, el navegador muestra una página antigua o hay otro servidor/contenedor
  más viejo escuchando en el puerto 8000: ciérralo y arranca este.
- Si "página" y "servidor" no coinciden, aparece un aviso en rojo.
- Docker (puerto de la app: 8010 en tu PC, 8000 dentro del contenedor): `docker compose down` y luego `docker compose up --build` desde ESTA carpeta.
  La carpeta `static` se monta en vivo: tras cambiarla basta Ctrl+F5.
- Sin Docker (Windows): cerrar el servidor anterior y ejecutar `iniciar.bat`. Para arrancar de nuevo sin reinstalar: `arrancar.bat` (abre el navegador solo con `BASSTAB_OPEN=1`).

## Logs
Cada ejecución escribe `logs.txt` junto a `app.py` (o en `BASSTAB_LOG`) (se sobrescribe al reiniciar): versión de
Python, paquetes instalados, ffmpeg, salida completa de Demucs y el traceback de cualquier error.

## Windows (sin Docker)
Requisitos: **Python 3.11** (con 3.12 o superior falla la instalación de numpy) y ffmpeg en el PATH.
Pon tu `requirements-fijo.txt` junto a `iniciar.bat` y haz doble clic en `iniciar.bat`: crea
`.venv` dentro de esta carpeta, instala las dependencias y arranca la app. Para desinstalar todo
basta borrar la carpeta. `iniciar.bat` también instala `setuptools<81`: con uno más nuevo falla con
`No module named 'pkg_resources'`. No lo combines con Docker: ambos usan el mismo puerto.

## Limitaciones conocidas
- La digitación es una propuesta (minimiza movimiento de mano), no la del bajista.
- Solo bajo de 4 cuerdas, afinación estándar, compás 4/4, rejilla de semicorchea.
- Máximo 2 notas simultáneas; las marcas h/p son una estimación del audio.
- Duraciones solo en el PDF; tienden a salir 1 semicorchea cortas (más silencios cortos de la cuenta).
- No detecta slides.
- Errores de octava y notas falsas son esperables; por eso la edición manual.
- En canciones de semicorcheas el BPM puede salir al doble del de la tab oficial (cada compás de la
  tab son dos); se puede escribir a mano.
- El pulso se busca entre 40 y 260 bpm con los ataques detectados (`pipeline.grid_candidates`) y la
  rejilla sigue los cambios lentos de tempo por tramos de 16 s (`pipeline.tempo_map`), con los golpes
  del stem de batería si n8n lo manda y si no con las notas del bajo. Compases impares, cambios de
  compás y tresillos no están resueltos: ver `MEJORAS_FUTURAS.md`.
- El compás 1 empieza en el primer tiempo estimado por los cambios de nota del bajo
  (`pipeline.downbeat_offset`); si falla, usa los botones de alineación.
- El audio original solo suena si el navegador soporta el formato subido.
- La digitación real del bajista no se puede deducir del audio (solo se conoce la altura).
- Con Docker, tras actualizar estos archivos hay que reconstruir: `docker compose up --build`.
