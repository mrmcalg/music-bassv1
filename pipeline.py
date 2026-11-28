"""Pipeline local: mp3 -> stem de bajo -> notas -> rejilla rítmica -> cuerda/traste -> PDF.

Todo corre en la máquina del usuario. Los modelos (Demucs, Basic Pitch) se
descargan o se leen de disco; el audio nunca se envía a ningún servicio.
"""
import io
import logging
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

log = logging.getLogger("basstab")

# Bajo de 4 cuerdas, afinación estándar. Índice 0 = cuerda más grave.
OPEN_MIDI = [28, 33, 38, 43]  # E1, A1, D2, G2
STRING_NAMES = ["E", "A", "D", "G"]
MAX_FRET = 20
SLOTS = 16  # semicorcheas por compás (4/4)


# ---------------------------------------------------------------- 1. stems
def separate_bass(src: Path, workdir: Path) -> Path:
    """Aísla el bajo con Demucs. Requiere ffmpeg para leer mp3."""
    ffmpeg = shutil.which("ffmpeg")
    log.info("ffmpeg en PATH: %s", ffmpeg)
    if src.suffix.lower() == ".mp3" and not ffmpeg:
        raise RuntimeError(
            "ffmpeg no está en el PATH. Instálalo y reabre la terminal (ver README)."
        )
    cmd = [sys.executable, "-m", "demucs", "--two-stems=bass", "-o", str(workdir), str(src)]
    log.info("Ejecutando: %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    log.info("Demucs código de salida: %s", proc.returncode)
    if proc.stdout:
        log.info("Demucs stdout:\n%s", proc.stdout)
    if proc.stderr:
        log.info("Demucs stderr:\n%s", proc.stderr)
    if proc.returncode != 0:
        tail = (proc.stderr or "")[-600:]
        raise RuntimeError(f"Demucs falló (código {proc.returncode}). Final de su salida:\n{tail}")
    found = list(workdir.rglob("bass.wav"))
    log.info("bass.wav encontrados: %s", found)
    if not found:
        raise RuntimeError("Demucs terminó pero no generó bass.wav.")
    return found[0]


def prepare_isolated_bass(src: Path, workdir: Path) -> Path:
    """El usuario ya subió solo el bajo: se convierte a WAV mono 22050 Hz con ffmpeg.

    Así Basic Pitch y librosa leen un WAV y no dependen de decodificar mp3.
    """
    ffmpeg = shutil.which("ffmpeg")
    log.info("ffmpeg en PATH: %s", ffmpeg)
    if not ffmpeg:
        if src.suffix.lower() == ".wav":
            log.info("Sin ffmpeg; el archivo ya es WAV, se usa tal cual.")
            return src
        raise RuntimeError(
            "ffmpeg no está en el PATH y el archivo no es WAV. Instálalo o sube un WAV."
        )
    out = workdir / "bass_isolated.wav"
    cmd = [ffmpeg, "-y", "-i", str(src), "-ac", "1", "-ar", "22050", str(out)]
    log.info("Ejecutando: %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    log.info("ffmpeg código de salida: %s", proc.returncode)
    if proc.returncode != 0:
        log.info("ffmpeg stderr:\n%s", proc.stderr)
        raise RuntimeError(f"ffmpeg no pudo leer el archivo (código {proc.returncode}):\n{(proc.stderr or '')[-400:]}")
    return out


# ---------------------------------------------------------------- 2. notas
def detect_notes(wav: Path):
    """Devuelve [(inicio_s, fin_s, midi, amplitud)] usando Basic Pitch."""
    from basic_pitch.inference import predict

    _, _, events = predict(
        str(wav),
        minimum_frequency=35.0,   # un poco por debajo de E1 (41.2 Hz)
        maximum_frequency=400.0,  # bajo grave y medio; ignora armónicos altos
        minimum_note_length=60,   # ms
    )
    log.info("Basic Pitch devolvió %d eventos de nota", len(events))
    if events:
        log.info("Primer evento (crudo): %r", events[0])
    return [(float(s), float(e), int(p), float(a)) for s, e, p, a, *_ in events]


# ------------------------------------------- 2a. consenso a varias velocidades
CONSENSUS_SPEEDS = (1.0, 0.8, 0.5)   # 1.0 = audio original; <1 = mas lento, mismo tono
CONSENSUS_TOL = 0.08                 # s: dos notas son "la misma" si el ataque difiere menos que esto
CONSENSUS_MIN_VOTES = 2              # corridas que deben coincidir en altura y ataque


def slow_down(bass: Path, workdir: Path, speed: float):
    """Copia del bajo a otra velocidad SIN cambiar el tono (ffmpeg atempo). None si falla."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    out = workdir / f"bass_x{speed}.wav"
    cmd = [ffmpeg, "-y", "-i", str(bass), "-filter:a", f"atempo={speed}", "-ac", "1", "-ar", "22050", str(out)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        log.info("ffmpeg atempo %.2f falló:\n%s", speed, (proc.stderr or "")[-300:])
        return None
    return out


def consensus_notes(runs, min_votes=CONSENSUS_MIN_VOTES, tol=CONSENSUS_TOL):
    """runs: lista de listas [(inicio, fin, midi, amp)] ya en el tiempo del audio original.

    Una nota se conserva si al menos min_votes corridas distintas la tienen con la misma
    altura y el ataque a menos de tol segundos. Devuelve (notas, estadisticas).
    """
    cands = sorted(((n[0], n[1], n[2], n[3], r) for r, notes in enumerate(runs) for n in notes),
                   key=lambda n: n[0])
    clusters = []                          # cada uno: notas de la misma altura y ataque cercano
    for n in cands:
        for c in reversed(clusters[-60:]):
            if c[0][2] == n[2] and abs(n[0] - c[0][0]) <= tol and all(x[4] != n[4] for x in c):
                c.append(n)
                break
        else:
            clusters.append([n])
    out, kept = [], 0
    for c in clusters:
        if len({x[4] for x in c}) < min_votes:
            continue
        kept += 1
        starts = sorted(x[0] for x in c)
        ends = sorted(x[1] for x in c)
        mid = len(c) // 2
        out.append((starts[mid], max(ends[mid], starts[mid]), c[0][2], float(np.mean([x[3] for x in c]))))
    out.sort(key=lambda n: n[0])
    # Inicio y fin salen de medianas de corridas distintas: la cola de una nota puede pisar
    # unos ms el ataque siguiente de la misma altura, cosa que ninguna corrida suelta hace.
    # La auditoria lo tomaba por dos notas sonando a la vez y borraba una (regla de duplicadas).
    # Se recorta solo ese caso: la siguiente es otro ataque (empieza a mas de tol) y la pisa
    # como mucho tol; los solapes mayores se dejan para la auditoria.
    ultima = {}
    for i, (s, e, m, a) in enumerate(out):
        j = ultima.get(m)
        if j is not None:
            ps, pe, pm, pa = out[j]
            if s - ps > tol and 0 < pe - s <= tol:
                out[j] = (ps, s, pm, pa)
        ultima[m] = i
    stats = {"corridas": len(runs), "candidatas": len(clusters), "aceptadas": kept,
             "descartadas": len(clusters) - kept}
    log.info("Consenso: %d corridas, %d candidatas, %d aceptadas, %d descartadas",
             stats["corridas"], stats["candidatas"], stats["aceptadas"], stats["descartadas"])
    return out, stats


def detect_consensus(bass: Path, workdir: Path, on_stage=lambda _t: None, return_runs=False):
    """Basic Pitch a varias velocidades + votacion. Devuelve (notas, estadisticas).

    return_runs=True devuelve (notas, estadisticas, corridas): la auto-mejora repite la votacion
    (barata) con otra tolerancia o minimo de votos sin repetir Basic Pitch (caro)."""
    notes, stats, runs = _detect_consensus(bass, workdir, on_stage)
    return (notes, stats, runs) if return_runs else (notes, stats)


def _detect_consensus(bass: Path, workdir: Path, on_stage):
    runs = []
    for speed in CONSENSUS_SPEEDS:
        on_stage(f"Consenso: detectando notas a {speed:g}x")
        wav = bass if speed == 1.0 else slow_down(bass, workdir, speed)
        if wav is None:
            log.info("Consenso: se omite la velocidad %.2f (no se pudo generar)", speed)
            continue
        notes = detect_notes(wav)
        runs.append([(a * speed, b * speed, p, amp) for a, b, p, amp in notes])  # al tiempo original
    if len(runs) < 2:
        log.info("Consenso: menos de 2 corridas, se usa solo la detección normal")
        return ((runs[0] if runs else []), {"corridas": len(runs), "candidatas": 0, "aceptadas": 0, "descartadas": 0},
                None)
    on_stage("Consenso: votando notas")
    notes, stats = consensus_notes(runs)
    return notes, stats, runs


SIMUL_MIN_REL = 0.5     # la segunda voz debe sonar al menos a la mitad que la primera
MERGE_WINDOW = 0.04      # s: ataques mas cercanos que esto son el mismo instante (posible doble cuerda)
LEGATO_RATIO = 1.3       # por debajo de esto no hay pulsacion nueva: ligado
LEGATO_GAP = 0.12        # hueco maximo (s) entre dos notas ligadas


def to_voices(notes, min_amp=0.25, merge_window=MERGE_WINDOW, max_voces=2, simul_min_rel=SIMUL_MIN_REL):
    """El bajo es casi monofonico, pero admite dobles cuerdas puntuales.

    Agrupa por instante de ataque y de cada grupo conserva hasta max_voces:
    descarta alturas repetidas, armonicos de la otra voz y notas demasiado
    flojas para ser una doble cuerda de verdad.
    """
    notes = sorted((n for n in notes if n[3] >= min_amp), key=lambda n: n[0])
    grupos = []
    for n in notes:
        if grupos and n[0] - grupos[-1][0][0] < merge_window:
            grupos[-1].append(n)
        else:
            grupos.append([n])

    out, previo = [], []
    for g in grupos:
        g = sorted(g, key=lambda n: -n[3])                 # manda la mas fuerte
        elegidas = [g[0]]
        for c in g[1:]:
            if len(elegidas) >= max_voces:
                break
            if any(c[2] == e[2] for e in elegidas):
                continue
            if any(abs(c[2] - e[2]) in (12, 19, 24) for e in elegidas):
                continue                                   # armonico de la otra voz
            if c[3] < simul_min_rel * elegidas[0][3]:
                continue
            elegidas.append(c)
        elegidas.sort(key=lambda n: n[2])                  # grave primero
        inicio = elegidas[0][0]
        for i in previo:                                   # recorta lo que siga sonando
            if out[i][1] > inicio:
                a, b, pm, am = out[i]
                out[i] = (a, inicio, pm, am)
        previo = list(range(len(out), len(out) + len(elegidas)))
        out.extend(elegidas)
    return out


def to_monophonic(notes, min_amp=0.25, merge_window=MERGE_WINDOW):
    """Compatibilidad: una sola voz."""
    return to_voices(notes, min_amp, merge_window, max_voces=1)


def _rms(y, sr, t0, t1) -> float:
    a, b = max(0, int(t0 * sr)), min(len(y), int(t1 * sr))
    return float(np.sqrt(np.mean(y[a:b] ** 2))) if b - a >= 32 else 0.0


def attack_ratio(y, sr, start) -> float:
    """Cuanto crece el contenido agudo al empezar la nota.

    Se mide sobre la diferencia de la senal, que realza los agudos: el golpe
    del dedo o la pua mete un transitorio brillante que un ligado no tiene.
    Medido en la banda completa la diferencia era minima (1.29 frente a 0.86);
    en agudos se separa mucho mas (1.61 y 9.54 frente a 0.98).

    La diferencia se calcula solo en el trozo que se mide (unos 60 ms), no en toda la cancion: antes
    se hacia np.diff de la cancion entera en cada nota y era el 43 % del tiempo total de la app
    (The Strokes, 2026-11-28). Mismos valores y mismos limites que _rms sobre la diferencia completa.
    """
    n = max(len(y) - 1, 0)                     # largo de np.diff(y)

    def rms_agudos(t0, t1):
        a, b = max(0, int(t0 * sr)), min(n, int(t1 * sr))
        if b - a < 32:
            return 0.0
        agudos = np.diff(np.asarray(y[a:b + 1], dtype=float))   # = np.diff(y)[a:b]
        return float(np.sqrt(np.mean(agudos ** 2)))

    antes = rms_agudos(start - 0.035, start - 0.005)
    despues = rms_agudos(start + 0.002, start + 0.027)
    return float("inf") if antes <= 1e-6 else despues / antes


# ------------------------------------------------- 2b. auditoria contra el audio
BASS_MIN_MIDI = OPEN_MIDI[0]            # E1 = 28, cuerda al aire mas grave
BASS_MAX_MIDI = OPEN_MIDI[-1] + 20      # G2 + traste 20 = 63

# oct   : cuanta mas energia debe haber una octava abajo para bajar la nota
# flojas: umbral de volumen respecto a la nota tipica (mediana) para descartar
# arm   : por debajo de este volumen relativo, una nota que coincide con el
#         armonico de otra simultanea se considera eso, un armonico
AUDIT_LEVELS = {
    "suave":    {"oct": 2.5, "flojas": 0.10, "arm": 1.0},
    "normal":   {"oct": 1.5, "flojas": 0.25, "arm": 0.7},
    "agresiva": {"oct": 1.1, "flojas": 0.45, "arm": 0.5},
}


def load_mono(wav: Path):
    """Carga el audio una sola vez: lo usan la auditoría y el ritmo."""
    import librosa

    return librosa.load(str(wav), sr=22050, mono=True)


def midi_to_hz(midi) -> float:
    return 440.0 * 2.0 ** ((midi - 69) / 12.0)


def _segment(y, sr, start, end):
    a = max(0, int(start * sr))
    b = min(len(y), max(int(end * sr), a + 512))
    seg = y[a:b][: int(0.4 * sr)]
    return seg if seg.size >= 256 else None


def _spectrum(seg, sr):
    """Espectro con relleno de ceros: mejora la resolucion en graves."""
    n = 1
    while n < seg.size * 4:
        n *= 2
    mag = np.abs(np.fft.rfft(seg * np.hanning(seg.size), n))
    return np.fft.rfftfreq(n, 1.0 / sr), mag


def _band(freqs, mag, f) -> float:
    """Pico del espectro alrededor de f (+-3 %, con un minimo de 3 bandas)."""
    if f <= 0:
        return 0.0
    half = max(f * 0.03, 3.0 * (freqs[1] - freqs[0]))
    sel = (freqs >= f - half) & (freqs <= f + half)
    return float(np.max(mag[sel])) if sel.any() else 0.0


def audit_notes(y, sr, notes, level="normal"):
    """Contrasta cada nota candidata con el audio real.

    Corrige octavas, descarta lo que cae fuera del alcance del bajo, los
    armonicos de otra nota y las notas mucho mas flojas que el resto (tipico
    de la fuga de otro instrumento). Devuelve (notas, estadisticas).
    """
    cfg = AUDIT_LEVELS.get(level, AUDIT_LEVELS["normal"])
    stats = {"entraron": len(notes), "octava": 0, "fuera_de_rango": 0,
             "armonico": 0, "duplicadas": 0, "flojas": 0}
    cand = []
    for start, end, midi, amp in notes:
        seg = _segment(y, sr, start, end)
        if seg is None:
            cand.append({"s": start, "e": end, "m": midi, "a": amp, "ener": None})
            continue
        freqs, mag = _spectrum(seg, sr)
        # suelo de ruido: sin esto, dos valores casi nulos disparaban la
        # correccion de octava por puro ruido numerico
        banda = (freqs >= 40) & (freqs <= 400)
        piso = 0.05 * float(np.max(mag[banda])) if banda.any() else 0.0
        m = midi
        for _ in range(2):                                   # 1. error de octava
            if m - 12 < BASS_MIN_MIDI:
                break
            f = midi_to_hz(m)
            abajo = _band(freqs, mag, f / 2.0)
            if abajo > piso and abajo > cfg["oct"] * _band(freqs, mag, f):
                m -= 12
                stats["octava"] += 1
            else:
                break
        if m > BASS_MAX_MIDI and m - 12 >= BASS_MIN_MIDI:    # 2. alcance del bajo
            m -= 12
            stats["octava"] += 1
        if not BASS_MIN_MIDI <= m <= BASS_MAX_MIDI:
            stats["fuera_de_rango"] += 1
            continue
        # energia DE ESTA nota: pico en su fundamental, normalizado por la duracion
        # del trozo (el volumen del trozo no sirve: dos notas solapadas lo comparten)
        cand.append({"s": start, "e": end, "m": m, "a": amp,
                     "ener": _band(freqs, mag, midi_to_hz(m)) / seg.size})

    # Para cada nota, las otras (con energia) que suenan a la vez, en el orden de cand. Antes se
    # recorrian todos los pares (1,9 millones por llamada en The Strokes); solo cuentan las que se
    # solapan. El recorrido sigue siendo en orden y mirando "fuera" en cada paso: mismo resultado.
    vivas = [i for i, c in enumerate(cand) if c["ener"] is not None]
    ini = np.array([cand[i]["s"] for i in vivas], dtype=float)
    fin = np.array([cand[i]["e"] for i in vivas], dtype=float)
    a_la_vez = {}
    for k, i in enumerate(vivas):
        c = cand[i]
        sel = np.nonzero(~((fin <= c["s"]) | (ini >= c["e"])))[0]   # negacion exacta de "no suenan a la vez"
        a_la_vez[i] = [cand[vivas[j]] for j in sel if j != k]

    for i, c in enumerate(cand):                             # 3. armonico de otra
        if c["ener"] is None:
            continue
        for o in a_la_vez[i]:
            if o.get("fuera"):
                continue
            if c["m"] - o["m"] in (12, 19, 24) and c["ener"] < cfg["arm"] * o["ener"]:
                c["fuera"] = "armonico"
                stats["armonico"] += 1
                break

    for i, c in enumerate(cand):                             # 3b. duplicadas
        if c["ener"] is None or c.get("fuera"):
            continue
        for o in a_la_vez[i]:
            if o.get("fuera"):
                continue
            if o["m"] != c["m"]:
                continue
            # misma nota sonando a la vez: suele ser un armonico ya corregido
            if (c["ener"], c["s"]) < (o["ener"], o["s"]):
                c["fuera"] = "duplicada"
                stats["duplicadas"] += 1
                break

    vivos = [c for c in cand if not c.get("fuera") and c["ener"] is not None]
    if vivos:                                                # 4. notas muy flojas
        tipico = float(np.median([c["ener"] for c in vivos]))
        for c in vivos:
            if c["ener"] < cfg["flojas"] * tipico:
                c["fuera"] = "floja"
                stats["flojas"] += 1

    out = [(c["s"], c["e"], c["m"], c["a"]) for c in cand if not c.get("fuera")]
    stats["salieron"] = len(out)
    log.info("Auditoria (%s): %d -> %d notas | octavas corregidas: %d, fuera de rango: %d, "
             "armonicos: %d, duplicadas: %d, flojas: %d", level, stats["entraron"], stats["salieron"],
             stats["octava"], stats["fuera_de_rango"], stats["armonico"], stats["duplicadas"],
             stats["flojas"])
    return out, stats


# ---------------------------------------------------------------- 3. ritmo
TEMPO_SPAN = 0.03        # el afinado busca a +-3 % del tempo de beat_track
TEMPO_RES = 0.01         # bpm: con ~200 s de cancion, 0.01 bpm desplaza menos de 0.1 semicorchea
TEMPO_MIN_NOTES = 32


def tempo_peaks(onsets, est, span=TEMPO_SPAN, res=TEMPO_RES, n=2):
    """Los n tempos (a +-span del estimado) que dejan los ataques mas pegados a una rejilla de
    semicorcheas de paso fijo, de mejor a peor: [(bpm, fase, coherencia)].

    beat_track da un tempo aproximado; con paso fijo, un error del 1 % corre la rejilla mas de un
    compas en una cancion entera aunque cada nota quede bien en el tiempo. Coherencia de fase: cada
    ataque es un angulo 2*pi*t/paso; con la rejilla buena los angulos coinciden. Una cancion puede
    encajar casi igual en dos tempos cercanos (un tramo algo mas rapido): por eso devuelve varios
    picos y la auto-mejora elige con su puntaje. Dos picos se separan al menos 3 veces la resolucion
    de la cancion (15/duracion bpm: la diferencia de tempo que corre la rejilla una semicorchea).
    fase: un instante (s) sobre una linea de la rejilla. Sin bastantes ataques devuelve []."""
    onsets = np.asarray(onsets, dtype=float)
    if len(onsets) < TEMPO_MIN_NOTES or not est > 0:
        return []
    cands = np.arange(est * (1 - span), est * (1 + span) + res, res)
    steps = 60.0 / cands / 4.0
    f = np.exp(2j * np.pi * onsets[None, :] / steps[:, None]).mean(axis=1)
    r = np.abs(f)
    sep = 3 * 15.0 / max(float(onsets.max() - onsets.min()), 1.0)
    picos = []
    for i in np.argsort(-r):
        if 0 < i < len(r) - 1 and (r[i] < r[i - 1] or r[i] < r[i + 1]):
            continue                                       # no es un maximo local
        if any(abs(cands[i] - p[0]) < sep for p in picos):
            continue
        picos.append((float(cands[i]), float((np.angle(f[i]) / (2 * np.pi)) % 1.0 * steps[i]), float(r[i])))
        if len(picos) == n:
            break
    return picos


def refine_tempo(onsets, est, span=TEMPO_SPAN, res=TEMPO_RES):
    """El mejor pico de tempo_peaks: (bpm, fase). Sin bastantes ataques, (est, None)."""
    picos = tempo_peaks(onsets, est, span, res, n=1)
    return (picos[0][0], picos[0][1]) if picos else (float(est), None)


# Pulso buscado en un rango amplio con los ataques del bajo (sin beat_track). beat_track con +-3 % de
# afinado caia en otra familia de tempo en 2 de 7 canciones con tab oficial (Creep x2.2, Dark
# Necessities 4:3); este barrido da el tempo de la tab o su doble en las 7 (mediciones/bucle/registro.md,
# "Compases: pulso y primer tiempo").
PULSO_MIN_BPM = 40.0
PULSO_MAX_BPM = 260.0
PULSO_RES = 0.05
PULSO_VENTANA = 20.0         # s: coherencia por tramos (el tempo de una grabacion se mueve un poco)
PULSO_MIN_NOTAS = 16         # ataques minimos de un tramo para que cuente


def pulse_tempo(onsets, lo=PULSO_MIN_BPM, hi=PULSO_MAX_BPM, res=PULSO_RES, ventana=PULSO_VENTANA):
    """Tempo (bpm de negra) cuya rejilla de CORCHEAS deja los ataques mas pegados, en lo-hi bpm.

    Coherencia de fase como tempo_peaks, pero en tramos de `ventana` s (cada tramo con su fase) y
    promediada: un tempo que deriva un poco no la hunde. Una rejilla mas fina que la real tambien
    encaja; la de corcheas mas gruesa que encaja casi entera es la que gana, porque el temblor de los
    ataques pesa mas cuanto mas fina es la rejilla. Asi sale el tempo cuya corchea es la nota mas
    corta habitual: en canciones de semicorcheas, el doble del de la tab (la octava no se decide aqui).
    Sin tramos con bastantes ataques devuelve None."""
    t = np.sort(np.asarray(onsets, dtype=float))
    if len(t) < TEMPO_MIN_NOTES:
        return None
    cands = np.arange(lo, hi + res, res)
    corchea = 60.0 / cands / 2
    tramos = []
    for a in np.arange(t[0], t[-1], ventana):
        x = t[(t >= a) & (t < a + ventana)]
        if len(x) >= PULSO_MIN_NOTAS:
            tramos.append(np.abs(np.exp(2j * np.pi * x[None, :] / corchea[:, None]).mean(axis=1)))
    if not tramos:
        return None
    return float(cands[int(np.argmax(np.mean(tramos, axis=0)))])


def grid_candidates(onsets, n=2):
    """[(bpm, fase, coherencia)] de la rejilla: pulse_tempo afinado con tempo_peaks sobre la rejilla de
    CORCHEAS (semicorcheas de la mitad de tempo). Afinar sobre semicorcheas saltaba a otro pico en
    canciones con pocas semicorcheas (Creep: 93.5 en vez de 92.4). La fase cae en una corchea."""
    P = pulse_tempo(onsets)
    if P is None:
        return []
    return [(2 * b, fase, r) for b, fase, r in tempo_peaks(onsets, P / 2, n=n)]


# Primer tiempo del compas: el bajo cambia de nota sobre todo al empezar el compas (el acorde cambia
# en la barra). En las 7 canciones con tab oficial el maximo de cambios cae en la corchea 1 del compas
# de la tab (mediciones/bucle/registro.md, "Compases: pulso y primer tiempo").
COMPAS_MIN_CAMBIOS = 16


def downbeat_offset(notes, ref, step, slots=SLOTS, golpes=None):
    """Hueco de un primer tiempo (semicorcheas desde ref, modulo slots), o None con pocos datos.

    ref: instante de una linea de corchea de la rejilla; step: semicorchea (s). Cuenta, por corchea del
    compas, las notas que caen en una corchea y cambian de altura respecto a la nota anterior; el
    primer tiempo es la corchea con mas cambios.
    golpes: (instantes, fuerza) de la bateria en el mismo tiempo que notes. El primer tiempo cae en un
    tiempo, no a contratiempo, y bombo y caja marcan los tiempos: solo se miran las corcheas de la
    paridad (pares o impares) con mas fuerza de bateria. Sin esto el bajo que adelanta el cambio una
    corchea empataba (Odisseo: 59 cambios en la corchea anterior frente a 60 en la barra)."""
    notas = sorted(notes)
    t = np.array([n[0] for n in notas], dtype=float)
    p = np.array([n[2] for n in notas])
    if len(t) < 2:
        return None
    g = (t - ref) / (2 * step)
    k = np.round(g).astype(int)
    cambio = np.concatenate([[False], p[1:] != p[:-1]])
    sel = cambio & (np.abs(g - k) <= 0.25)
    if sel.sum() < COMPAS_MIN_CAMBIOS:
        return None
    por = slots // 2
    cuenta = np.bincount(k[sel] % por, minlength=por).astype(float)
    if golpes is not None and len(golpes[0]):
        gg = (np.asarray(golpes[0], dtype=float) - ref) / (2 * step)
        gk = np.round(gg).astype(int)
        cerca = np.abs(gg - gk) <= 0.25
        w = np.asarray(golpes[1], dtype=float)
        par = w[cerca & (gk % 2 == 0)].sum()
        impar = w[cerca & (gk % 2 == 1)].sum()
        cuenta[np.arange(por) % 2 == (1 if par >= impar else 0)] = -1     # fuera la paridad floja
    return 2 * int(np.argmax(cuenta))


# Tempo por tramos: la rejilla de paso fijo se corre en grabaciones que no van a tempo fijo (Creep, en
# vivo: 95.8 a 90.8 bpm). Se sigue la fase de la rejilla de corcheas en ventanas de TRAMO_VENTANA s;
# con 8 s el primer tiempo de Creep caia en otra corchea. Golpes de bateria si hay stem (coherencia ~0.8
# frente a ~0.3 de las notas del bajo en Creep); si no, las notas del bajo (mediciones/bucle/registro.md,
# "Compases: tempo por tramos").
TRAMO_VENTANA = 16.0      # s
TRAMO_PASO = 1.0          # s entre centros de ventana
TRAMO_MIN_GOLPES = 8      # ataques o golpes minimos de una ventana (sin minimo de coherencia: exigirla
                          # quitaba ventanas a Creep y empeoraba el mapa)


def drum_hits(path):
    """(instantes, fuerza) de los golpes del stem de bateria: picos de librosa.onset.onset_strength."""
    import librosa
    y, sr = librosa.load(str(path), sr=22050, mono=True)
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=256)
    pk = librosa.util.peak_pick(env, pre_max=5, post_max=5, pre_avg=10, post_avg=10,
                                delta=float(np.percentile(env, 80)) * 0.5, wait=5)
    return librosa.frames_to_time(pk, sr=sr, hop_length=256), env[pk].astype(float)


def tempo_map(onsets, bpm, fase, golpes=None):
    """Desfase (s) de la rejilla real respecto a la de paso fijo (bpm, fase), por tramos:
    (centros, desfase) para np.interp, o None si no hay bastantes ventanas.

    En cada ventana, la fase de los ataques (o golpes) sobre la rejilla de corcheas; se desenrolla
    tomando cada vez el valor mas cercano al anterior. Con golpes de bateria, el mapa se ancla despues
    a las notas del bajo (la bateria puede ir unos ms antes o despues)."""
    corchea = 60.0 / bpm / 2
    ons = np.sort(np.asarray(onsets, dtype=float))
    if golpes is not None and len(golpes[0]):
        t, w = np.asarray(golpes[0], dtype=float), np.asarray(golpes[1], dtype=float)
    else:
        t, w = ons, np.ones(len(ons))
    if len(t) < TEMPO_MIN_NOTES or len(ons) < TEMPO_MIN_NOTES:
        return None
    cs, d = [], []
    for c in np.arange(t.min(), t.max() + TRAMO_PASO, TRAMO_PASO):
        m = np.abs(t - c) <= TRAMO_VENTANA / 2
        if m.sum() < TRAMO_MIN_GOLPES:
            continue
        ww = w[m]
        z = (ww * np.exp(2j * np.pi * (t[m] - fase) / corchea)).sum() / ww.sum()
        cs.append(float((ww * t[m]).sum() / ww.sum()))   # instante medio de la ventana: menos retraso en los bordes
        d.append(np.angle(z) / (2 * np.pi) * corchea)
    if len(cs) < 2:
        return None
    d = np.array(d)
    for i in range(1, len(d)):
        d[i] -= corchea * np.round((d[i] - d[i - 1]) / corchea)
    cs = np.array(cs)
    if golpes is not None:
        resto = ons - fase - np.interp(ons, cs, d)
        d += np.angle(np.exp(2j * np.pi * resto / corchea).mean()) / (2 * np.pi) * corchea
    return cs, d


def warp(t, mapa):
    """Instante real -> instante en la rejilla de paso fijo (quita el desfase del mapa)."""
    return t if mapa is None else t - float(np.interp(t, mapa[0], mapa[1]))


def unwarp(x, mapa):
    """Inversa de warp: instante de la rejilla de paso fijo -> instante real."""
    if mapa is None:
        return x
    t = x + float(np.interp(x, mapa[0], mapa[1]))
    return x + float(np.interp(t, mapa[0], mapa[1]))


def grid_pos(t, t0, step, barras=None):
    """Posicion (semicorcheas desde el hueco 0, con decimales) del instante real t. Con barras (instante
    real de cada barra, tempo por tramos) se interpola compas a compas; fuera de ellas, paso fijo."""
    if barras and len(barras) >= 2:
        if t < barras[0]:
            return (t - barras[0]) / step
        if t > barras[-1]:
            return (len(barras) - 1) * SLOTS + (t - barras[-1]) / step
        return float(np.interp(t, barras, np.arange(len(barras)) * SLOTS))
    return (t - t0) / step


def grid_time(h, t0, step, barras=None):
    """Inversa de grid_pos: instante real del hueco h (puede tener decimales)."""
    if barras and len(barras) >= 2:
        n = len(barras) - 1
        if h < 0:
            return barras[0] + h * step
        if h > n * SLOTS:
            return barras[-1] + (h - n * SLOTS) * step
        return float(np.interp(h, np.arange(n + 1) * SLOTS, barras))
    return t0 + h * step


def beat_tempo(y, sr, start_bpm=120.0, beat_cache=None):
    """librosa.beat.beat_track (tempo, golpes en s), con cache {bpm inicial: resultado} para el MISMO audio."""
    import librosa
    if beat_cache is not None and start_bpm in beat_cache:
        return beat_cache[start_bpm]
    out = librosa.beat.beat_track(y=y, sr=sr, start_bpm=start_bpm, units="time")
    if beat_cache is not None:
        beat_cache[start_bpm] = out
    return out


def quantize(wav: Path, notes, bpm=None, y=None, sr=None, beat_cache=None, grid=None, golpes=None,
             mapa=None, return_map=False):
    """Asigna cada nota a una rejilla de semicorcheas.

    Devuelve (bpm, {slot: nota}, t0, step): t0 es el instante (s) del hueco 0 y
    step la duración (s) de una semicorchea, así que el hueco n suena en t0 + n*step.
    Con tempo por tramos (sin bpm manual: tempo_map con golpes de bateria o con estas notas, o el
    `mapa` dado) t0 y los huecos estan en el tiempo de la rejilla de paso fijo: el hueco n suena en
    unwarp(t0 + n*step, mapa). mapa=False: paso fijo. return_map=True devuelve ademas el mapa (o None).
    beat_cache: dict opcional {bpm inicial: (tempo, beats)} para no repetir beat_track
    sobre el MISMO audio (lo usa la auto-mejora, que llama aqui una vez por intento).
    Tempo: bpm manual tal cual (fase del primer golpe de beat_track); si no, grid=(bpm, fase) dado (la
    auto-mejora lo fija una vez por cancion); si no, grid_candidates (pulso amplio con estas notas). Solo
    con muy pocas notas se usa beat_track.
    Compas 1: empieza en el ultimo primer tiempo (downbeat_offset) antes de la primera nota; sin
    bastantes cambios de nota, en la primera nota.
    """
    first, est = None, None
    if not bpm:
        if grid:
            est, first = grid
        else:
            cands = grid_candidates([n[0] for n in notes], n=1)
            if cands:
                est, first = cands[0][0], cands[0][1]
                log.info("Tempo de la rejilla (pulso amplio): %.2f bpm", est)
    if first is None:
        if y is None:
            y, sr = load_mono(wav)
        tempo, beats = beat_tempo(y, sr, bpm or 120.0, beat_cache)
        est = float(bpm) if bpm else float(np.atleast_1d(tempo)[0])
        if not est > 0:  # beat_track puede devolver 0 en audio casi sin golpes
            est = 120.0
        first = float(beats[0]) if len(beats) else notes[0][0]
    step = 60.0 / est / 4.0
    if bpm or mapa is False:
        mapa = None                       # bpm manual: rejilla de paso fijo (puede no encajar en las notas)
    elif mapa is None:
        mapa = tempo_map([n[0] for n in notes], est, first, golpes)

    raw, extra = {}, {}
    for s, _e, p, a in notes:
        k = int(round((warp(s, mapa) - first) / step))
        if k not in raw:
            raw[k] = (s, _e, p, a)
            continue
        fuerte, floja = (raw[k], (s, _e, p, a)) if raw[k][3] >= a else ((s, _e, p, a), raw[k])
        raw[k] = fuerte
        if floja[2] == fuerte[2] or floja[3] < SIMUL_MIN_REL * fuerte[3]:
            continue                                        # no es una doble cuerda creible
        if abs(floja[2] - fuerte[2]) in (12, 19, 24):
            continue                                        # armonico
        if k not in extra or floja[3] > extra[k][3]:
            extra[k] = floja
    if not raw:
        return (est, {}, {}, first, step, mapa) if return_map else (est, {}, {}, first, step)
    offset = min(raw)  # sin primer tiempo, el compás 1 empieza en la primera nota
    golpes_w = None if golpes is None else (np.array([warp(x, mapa) for x in golpes[0]]), golpes[1])
    barra = downbeat_offset([(warp(n[0], mapa),) + tuple(n[1:]) for n in notes], first, step, golpes=golpes_w)
    if barra is not None:
        offset -= (offset - barra) % SLOTS          # último primer tiempo en o antes de la primera nota
    t0 = first + offset * step
    out = (est, {k - offset: v for k, v in raw.items()},
           {k - offset: v for k, v in extra.items() if k in raw}, t0, step)
    return out + (mapa,) if return_map else out


def grid_losses(notes, slots, extras) -> int:
    """Notas que quantize descarto porque otra mas fuerte ocupaba su hueco (ni nota ni doble cuerda)."""
    return len(notes) - len(slots) - len(extras)


# ---------------------------------------------------------------- 4. trastes
def _candidates(pitch):
    while pitch < OPEN_MIDI[0]:
        pitch += 12
    while pitch > OPEN_MIDI[-1] + MAX_FRET:
        pitch -= 12
    return [(s, pitch - o) for s, o in enumerate(OPEN_MIDI) if 0 <= pitch - o <= MAX_FRET]


def _transition(a, b, move=1.0):
    """Costo de pasar de la posición a a la b.

    move multiplica el costo de desplazar la mano por el mástil; a partir de 3
    trastes de distancia el costo crece más rápido (la mano ya no alcanza sin mover).
    """
    (s0, f0), (s1, f1) = a, b
    string_jump = 0.3 * abs(s1 - s0)
    if f0 > 0 and f1 > 0:
        d = abs(f1 - f0)
        return move * (d + 0.5 * max(0, d - 3)) + string_jump
    return 0.5 + string_jump  # cuerda al aire: la mano no se desplaza


LEGATO_PENALTY = 50.0    # un ligado se toca en la misma cuerda: cambiarla sale carisimo


def assign_frets(pitches, move=1.0, legato=None):
    """Viterbi: elige cuerda/traste minimizando movimiento de mano y posiciones altas.

    legato[i] = True obliga (en la practica) a que la nota i caiga en la misma
    cuerda que la i-1: el audio dice que no se volvio a pulsar, y eso solo
    ocurre ligando sobre la misma cuerda.
    """
    if not pitches:
        return []
    layers = [_candidates(p) for p in pitches]
    cost = [[0.1 * f for _s, f in layers[0]]]
    back = []
    for i in range(1, len(layers)):
        row, ptr = [], []
        liga = bool(legato and i < len(legato) and legato[i])
        for cand in layers[i]:
            best_c, best_j = min(
                (cost[-1][j] + _transition(prev, cand, move)
                 + (LEGATO_PENALTY if liga and prev[0] != cand[0] else 0.0), j)
                for j, prev in enumerate(layers[i - 1])
            )
            row.append(best_c + 0.1 * cand[1])
            ptr.append(best_j)
        cost.append(row)
        back.append(ptr)
    j = min(range(len(cost[-1])), key=cost[-1].__getitem__)
    path = [j]
    for ptr in reversed(back):
        j = ptr[j]
        path.append(j)
    path.reverse()
    return [layers[i][k] for i, k in enumerate(path)]


def refret(measures, move=1.0, extras=None):
    """Recalcula cuerda/traste de una tablatura ya hecha, conservando cada altura.

    La altura sale de OPEN_MIDI[cuerda] + traste, así que no hace falta el audio.
    """
    order = [(m, k) for m, ms in enumerate(measures) for k, n in enumerate(ms) if n]
    pitches = []
    for m, k in order:
        s, f = measures[m][k]
        if not 0 <= s < len(OPEN_MIDI) or f < 0:
            raise ValueError(f"Nota inválida en compás {m + 1}, hueco {k}: {[s, f]}")
        pitches.append(OPEN_MIDI[s] + f)
    fretted = assign_frets(pitches, move)
    out = [[None] * len(ms) for ms in measures]
    for (m, k), (s, f) in zip(order, fretted):
        out[m][k] = [s, f]
    if extras is None:
        return out, None
    # la segunda voz se recoloca: la principal puede haber cambiado de cuerda
    out_ex = [[None] * len(ms) for ms in measures]
    for m, fila in enumerate(extras):
        for k, ex in enumerate(fila or []):
            if not ex or not out[m][k]:
                continue
            if not 0 <= ex[0] < len(OPEN_MIDI) or ex[1] < 0:
                raise ValueError(f"Segunda nota inválida en compás {m + 1}, hueco {k}: {ex}")
            pos = place_extra(OPEN_MIDI[ex[0]] + ex[1], *out[m][k])
            if pos:
                out_ex[m][k] = [pos[0], pos[1]]
    return out, out_ex


def legato_flags(y, sr, slots, ratio=None):
    """Para cada nota (en orden), si empezo SIN pulsacion nueva y pegada a la anterior."""
    ratio = LEGATO_RATIO if ratio is None else ratio
    orden = sorted(slots)
    flags = [False] * len(orden)
    for i in range(1, len(orden)):
        prev, cur = slots[orden[i - 1]], slots[orden[i]]
        if cur[2] == prev[2]:
            continue                                   # misma altura: no es ligado
        if cur[0] - prev[1] > LEGATO_GAP:
            continue
        flags[i] = attack_ratio(y, sr, cur[0]) < ratio
    return flags


def build_measures(slots, legato=None):
    """{slot: nota} -> lista de compases; cada compás son 16 huecos: None o [cuerda, traste]."""
    if not slots:
        return []
    ordered = sorted(slots)
    fretted = assign_frets([slots[k][2] for k in ordered], legato=legato)
    n_measures = ordered[-1] // SLOTS + 1
    measures = [[None] * SLOTS for _ in range(n_measures)]
    for k, (s, f) in zip(ordered, fretted):
        measures[k // SLOTS][k % SLOTS] = [s, f]
    return measures


def place_extra(pitch, s_main, f_main):
    """Cuerda/traste para la segunda voz: otra cuerda, lo mas cerca posible de la mano."""
    opciones = [c for c in _candidates(pitch) if c[0] != s_main]
    if not opciones:
        return None
    return min(opciones, key=lambda c: abs(c[1] - f_main) + 0.1 * c[1])


def build_extras(extras, measures):
    """Segunda nota de cada hueco, con la misma forma que measures."""
    out = [[None] * SLOTS for _ in measures]
    for k, (_s, _e, p, _a) in extras.items():
        mi, ki = k // SLOTS, k % SLOTS
        if mi >= len(measures) or not measures[mi][ki]:
            continue
        pos = place_extra(p, *measures[mi][ki])
        if pos:
            out[mi][ki] = [pos[0], pos[1]]
    return out


# Las 'h'/'p' que salen de legato_flags son casi todas falsas: Odisseo 155 marcas sin ningun h/p en su
# tab, Metric 123, The Strokes 42 (mediciones/bucle/registro.md, "Slides: detector validado en Metric").
# Apagadas hasta tener un detector que funcione: no se generan ni se dibujan (tampoco las de proyectos
# guardados). static/tabcore.js tiene el mismo interruptor. legato_flags sigue eligiendo cuerda/traste.
MARCAR_LIGADOS = False


def build_arts(slots, measures, legato):
    """Marca 'h' (hammer-on) o 'p' (pull-off) a partir de las banderas de ligado."""
    out = [[None] * SLOTS for _ in measures]
    orden = sorted(slots)
    for i in range(1, len(orden)):
        if not legato[i]:
            continue
        prev, cur = orden[i - 1], orden[i]
        mp, kp, mc, kc = prev // SLOTS, prev % SLOTS, cur // SLOTS, cur % SLOTS
        if mc >= len(measures) or mp >= len(measures):
            continue
        a, b = measures[mp][kp], measures[mc][kc]
        if not a or not b or a[0] != b[0] or a[1] == b[1]:
            continue                                   # no cuadro en la misma cuerda
        if b[1] > a[1] and b[1] > 0:
            out[mc][kc] = "h"
        elif b[1] < a[1] and a[1] > 0:
            out[mc][kc] = "p"
    return out


def build_times(slots, n_measures):
    """Inicio y fin reales (s) de cada nota, con la misma forma que measures; None si no hay nota."""
    times = [[None] * SLOTS for _ in range(n_measures)]
    for k, (start, end, _p, _a) in slots.items():
        times[k // SLOTS][k % SLOTS] = [round(start, 3), round(max(end, start), 3)]
    return times


# Basic Pitch cierra la nota un poco antes de que el bajista la suelte: sin esto la tab sale 1 semicorchea
# corta mucho mas a menudo que larga. Fijado en The Strokes y validado en Odisseo sin reajustar
# (mediciones/bucle/registro.md, "Duraciones: sesgo de -1 semicorchea"). static/tabcore.js usa el mismo valor.
FIN_ADELANTO = 0.25      # semicorcheas que se corre el fin real antes de redondearlo


def build_rhythm(slots, n_measures, t0, step, barras=None):
    """Ritmo de la voz principal, compas a compas: [[inicio, duracion, tipo], ...] en semicorcheas.

    tipo: "nota" (ataque), "liga" (sigue sonando la nota del compas anterior) o "silencio".
    El fin de cada nota, corrido FIN_ADELANTO, se redondea al hueco mas cercano y se corta en el ataque siguiente (el bajo
    es una sola voz; la segunda voz de una doble cuerda dura lo mismo). Minimo una semicorchea.
    Una nota con fin None (sin tiempo real) suena hasta el ataque siguiente."""
    total = n_measures * SLOTS
    sonido = [None] * total                    # por hueco: "nota", "liga" o None (silencio)
    orden = sorted(k for k in slots if 0 <= k < total)
    for i, k in enumerate(orden):
        tope = orden[i + 1] if i + 1 < len(orden) else total
        fin = tope if slots[k][1] is None else int(round(grid_pos(slots[k][1], t0, step, barras) + FIN_ADELANTO))
        fin = min(max(fin, k + 1), tope)
        sonido[k] = "nota"
        for h in range(k + 1, fin):
            sonido[h] = "liga" if h % SLOTS == 0 else "sigue"
    out = []
    for m in range(n_measures):
        eventos = []
        for h in range(m * SLOTS, (m + 1) * SLOTS):
            s, pos = sonido[h], h - m * SLOTS
            if s == "sigue" or (s is None and eventos and eventos[-1][2] == "silencio"):
                eventos[-1][1] += 1
            else:
                eventos.append([pos, 1, s or "silencio"])
        out.append(eventos)
    return out


def rhythm_from_tab(measures, times, t0, step, barras=None):
    """build_rhythm a partir de la tab guardada (measures + times, con t0, step y barras del resultado).
    Sirve tambien para la tab editada en la web: una nota sin tiempo real (times null, o sin times,
    t0 o step) suena hasta el ataque siguiente."""
    reales = times is not None and t0 is not None and step is not None
    slots = {}
    for m, fila in enumerate(measures):
        for k, n in enumerate(fila):
            if not n:
                continue
            tt = times[m][k] if reales and m < len(times) and k < len(times[m]) else None
            slots[m * SLOTS + k] = (tt[0], tt[1]) if tt else (None, None)
    return build_rhythm(slots, len(measures), t0, step, barras)


def split_figures(start, length):
    """Escribe `length` semicorcheas desde el hueco `start` del compas como figuras habituales
    (16 redonda, 12 blanca con puntillo, 8 blanca, 6 negra con puntillo, 4 negra, 3 corchea con
    puntillo, 2 corchea, 1 semicorchea), ligadas si hace falta mas de una. Regla de escritura de
    4/4: una figura menor que la negra no cruza el tiempo; la negra y la negra con puntillo empiezan
    en un tiempo y no cruzan la mitad del compas; la blanca empieza en una mitad; las de 12 y 16,
    al inicio del compas."""
    def cabe(p, d):
        if d < 4:
            return p // 4 == (p + d - 1) // 4
        if d in (4, 6):
            return p % 4 == 0 and p // 8 == (p + d - 1) // 8
        if d == 8:
            return p % 8 == 0
        return p == 0

    out, p, resto = [], start, length
    while resto > 0:
        d = next(d for d in (16, 12, 8, 6, 4, 3, 2, 1) if d <= resto and cabe(p, d))
        out.append(d)
        p += d
        resto -= d
    return out


def transcribe(src: Path, workdir: Path, bpm=None, on_stage=lambda _t: None, already_bass=False,
               clean="normal", auto_improve=False, title="", consensus=False, drums=None):
    def stage(name):
        log.info("=== Etapa: %s", name)
        on_stage(name)

    t0 = time.time()
    log.info("Archivo de entrada: %s (%d bytes), BPM manual: %s", src, src.stat().st_size, bpm)

    log.info("Modo: %s", "bajo ya aislado (se omite Demucs)" if already_bass else "mezcla completa (se separa con Demucs)")
    if already_bass:
        stage("Preparando el audio del bajo")
        bass = prepare_isolated_bass(src, workdir)
        log.info("Audio preparado: %s en %.1f s", bass, time.time() - t0)
    else:
        stage("Separando el bajo de la mezcla")
        bass = separate_bass(src, workdir)
        log.info("Separación lista en %.1f s", time.time() - t0)

    stage("Detectando notas")
    cstats, runs = None, None
    if consensus:
        raw, cstats, runs = detect_consensus(bass, workdir, on_stage=on_stage, return_runs=True)
        if not raw:
            raise RuntimeError("No se detectaron notas en el stem de bajo.")
    else:
        raw = detect_notes(bass)
    y, sr = load_mono(bass)
    golpes = None
    if drums is not None and Path(drums).exists():          # stem de bateria (n8n): tempo por tramos
        try:
            golpes = drum_hits(drums)
            log.info("Golpes de bateria: %d (%s)", len(golpes[0]), drums)
        except Exception as e:                              # sin bateria se sigue con las notas del bajo
            log.warning("No se pudo leer la bateria %s: %s", drums, e)
    if auto_improve:
        import selfimprove  # import tardio: selfimprove importa este modulo
        result, _info = selfimprove.improve(bass, raw, y, sr, bpm=bpm, title=title, on_stage=on_stage,
                                            runs=runs, golpes=golpes)
    else:
        result = build_result(bass, raw, y, sr, bpm=bpm, clean=clean, on_stage=on_stage, t_start=t0,
                              golpes=golpes)
    if cstats:
        result["consenso"] = cstats
    return result


def build_result(bass, raw, y, sr, bpm=None, clean="normal", min_amp=0.25, legato_ratio=None,
                 min_len=0.0, on_stage=lambda _t: None, t_start=None, beat_cache=None,
                 simul_min_rel=SIMUL_MIN_REL, merge_window=MERGE_WINDOW, grid=None, golpes=None, mapa=None):
    """Todo lo que va despues de Basic Pitch. Es barato: el bucle de auto-mejora lo repite
    con otros parametros sin volver a detectar notas. golpes: drum_hits del stem de bateria (o None);
    mapa: tempo_map ya calculado (la auto-mejora lo fija una vez por cancion)."""
    def stage(name):
        log.info("=== Etapa: %s", name)
        on_stage(name)

    t0 = t_start or time.time()
    if min_len:
        raw = [n for n in raw if n[1] - n[0] >= min_len]
    if clean == "ninguna":
        audit = {"entraron": len(raw), "salieron": len(raw), "octava": 0,
                 "fuera_de_rango": 0, "armonico": 0, "duplicadas": 0, "flojas": 0}
        log.info("Auditoría desactivada por el usuario.")
    else:
        stage("Contrastando las notas con el audio")
        raw, audit = audit_notes(y, sr, raw, clean)

    notes = to_voices(raw, min_amp=min_amp, merge_window=merge_window, simul_min_rel=simul_min_rel)
    log.info("Notas tras el filtro de voces: %d (de %d)", len(notes), len(raw))
    if not notes:
        raise RuntimeError("No se detectaron notas en el stem de bajo.")

    stage("Ajustando al ritmo")
    est, slots, extras, t0_grid, step, mapa = quantize(bass, notes, bpm, y=y, sr=sr, beat_cache=beat_cache,
                                                        grid=grid, golpes=golpes, mapa=mapa, return_map=True)
    log.info("BPM usado: %.2f, notas en rejilla: %d, hueco 0 en %.3f s, semicorchea %.4f s, tempo por "
             "tramos: %s", est, len(slots), t0_grid, step, "si" if mapa is not None else "no")

    stage("Asignando cuerdas y trastes")
    legato = legato_flags(y, sr, slots, legato_ratio)
    measures = build_measures(slots, legato)
    extra_pos = build_extras(extras, measures)
    arts = build_arts(slots, measures, legato) if MARCAR_LIGADOS else [[None] * SLOTS for _ in measures]
    n_h = sum(a == "h" for ms in arts for a in ms)
    n_p = sum(a == "p" for ms in arts for a in ms)
    log.info("Compases generados: %d | dobles cuerdas: %d | hammer-on: %d, pull-off: %d | "
             "tiempo total: %.1f s", len(measures), len(extras), n_h, n_p, time.time() - t0)
    barras = None
    if mapa is not None:              # instante real de cada barra (tempo por tramos)
        barras = [round(unwarp(t0_grid + m * SLOTS * step, mapa), 4) for m in range(len(measures) + 1)]
        t0_grid = barras[0]
        step = (barras[-1] - barras[0]) / (len(measures) * SLOTS)
    res = {
        "bpm": round(est, 1),
        "measures": measures,
        "note_count": len(slots),
        "t0": round(t0_grid, 4),      # instante del hueco 0 (s)
        "step": round(step, 5),       # duración de una semicorchea (s); con barras, la media
        "times": build_times(slots, len(measures)),
        "extras": extra_pos,
        "arts": arts,
        "audit": audit,
        "perdidas_rejilla": grid_losses(notes, slots, extras),   # notas que no cupieron en su hueco
    }
    if barras:
        res["barras"] = barras        # instante real de cada barra: el hueco k del compas m suena en
                                      # barras[m] + k/SLOTS*(barras[m+1]-barras[m]) (grid_time)
    return res


# ---------------------------------------------------------------- 5. PDF
FIG_BASE = {16: (16, False), 12: (8, True), 8: (8, False), 6: (4, True), 4: (4, False),
            3: (2, True), 2: (2, False), 1: (1, False)}   # semicorcheas -> (figura base, puntillo)


def rhythm_figures(events):
    """Eventos de un compas (build_rhythm) -> figuras a dibujar, en orden: dict con slot, len, base,
    dot, rest, attack (pulsacion nueva) y tie (ligada a la figura anterior)."""
    figs = []
    for ini, dur, tipo in events:
        p = ini
        for i, d in enumerate(split_figures(ini, dur)):
            base, dot = FIG_BASE[d]
            figs.append({"slot": p, "len": d, "base": base, "dot": dot, "rest": tipo == "silencio",
                         "attack": tipo == "nota" and i == 0,
                         "tie": tipo != "silencio" and (i > 0 or tipo == "liga")})
            p += d
    return figs


def beam_groups(figs):
    """Indices de figuras que van unidas por barra: corcheas y semicorcheas seguidas dentro del
    mismo tiempo (4 semicorcheas), sin silencio en medio. Solo grupos de 2 o mas."""
    out, cur = [], []
    for i, f in enumerate(figs):
        if f["rest"] or f["base"] > 2:
            if len(cur) > 1:
                out.append(cur)
            cur = []
            continue
        if cur and cur[-1] == i - 1 and figs[cur[-1]]["slot"] // 4 == f["slot"] // 4:
            cur.append(i)
        else:
            if len(cur) > 1:
                out.append(cur)
            cur = [i]
    if len(cur) > 1:
        out.append(cur)
    return out


SLOT_MIN = 7.5                          # pt: ancho minimo de un hueco (semicorchea) en el PDF
LABEL_FONT, LABEL_SIZE = "Helvetica-Bold", 8


def _label_w(text):
    """Ancho (pt) que ocupa una cifra de la tab en el PDF, con un poco de aire."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    return stringWidth(text, LABEL_FONT, LABEL_SIZE) + 2.0


def _slot_texts(measures, extras, arts, mi, k):
    out = []
    n = measures[mi][k]
    if n:
        art = arts[mi][k] if arts and mi < len(arts) and arts[mi] and k < len(arts[mi]) else None
        out.append((art or "") + str(n[1]))
    ex = extras[mi][k] if extras and mi < len(extras) and extras[mi] and k < len(extras[mi]) else None
    if ex:
        out.append(str(ex[1]))
    return out


def layout_rows(measures, extras, arts, width):
    """Reparte los compases en filas de `width` pt. Cada hueco mide al menos SLOT_MIN y lo bastante
    para su cifra (asi 10 y 12 seguidos no se pisan); la fila se estira hasta el ancho (la ultima,
    no mas que la anterior). Devuelve [[(compas, x0, [x de cada hueco], ancho), ...], ...], con x
    relativas al inicio de la fila y x de cada hueco en su centro."""
    nat = []
    for mi in range(len(measures)):
        nat.append([max([SLOT_MIN] + [_label_w(t) for t in _slot_texts(measures, extras, arts, mi, k)])
                    for k in range(SLOTS)])
    rows, cur, acc = [], [], 0.0
    for mi, ws in enumerate(nat):
        if cur and acc + sum(ws) > width:
            rows.append(cur)
            cur, acc = [], 0.0
        cur.append(mi)
        acc += sum(ws)
    if cur:
        rows.append(cur)
    out, f_prev = [], 1.0
    for ri, row in enumerate(rows):
        tot = sum(sum(nat[mi]) for mi in row)
        f = width / tot if ri < len(rows) - 1 else min(width / tot, f_prev)
        f_prev = f
        x, items = 0.0, []
        for mi in row:
            xs, c = [], x
            for w in nat[mi]:
                xs.append(c + w * f / 2)
                c += w * f
            items.append((mi, x, xs, c - x))
            x = c
        out.append(items)
    return out


def _draw_rest(c, x, y, gap, base):
    """Silencio dentro de la tab (y = linea de arriba). Trazos propios, sin fuente musical."""
    mid = y - 1.5 * gap
    if base == 16:                                         # redonda: cuelga de la segunda linea
        c.rect(x - 3, y - gap - 2.5, 6, 2.5, stroke=0, fill=1)
    elif base == 8:                                        # blanca: apoyada en la tercera
        c.rect(x - 3, y - 2 * gap, 6, 2.5, stroke=0, fill=1)
    elif base == 4:                                        # negra: zigzag
        top = mid + 6.5
        c.setLineWidth(1.3)
        p = c.beginPath()
        p.moveTo(x - 1.5, top)
        p.lineTo(x + 1.8, top - 3.8)
        p.lineTo(x - 0.9, top - 6.6)
        p.lineTo(x + 1.8, top - 9.8)
        p.curveTo(x - 1.9, top - 9.2, x - 2.1, top - 12.2, x + 0.3, top - 13.4)
        c.drawPath(p, stroke=1, fill=0)
        c.setLineWidth(0.5)
    else:                                                  # corchea (1 gancho) o semicorchea (2)
        c.setLineWidth(0.9)
        for j in range(1 if base == 2 else 2):
            yy, dx = mid + 3 - 3.6 * j, -0.8 * j
            c.circle(x - 1.6 + dx, yy, 1.2, stroke=0, fill=1)
            c.bezier(x - 1.6 + dx, yy - 0.9, x - 0.2 + dx, yy - 1.6, x + 1.4 + dx, yy - 0.6, x + 2.2 + dx, yy + 0.4)
        largo = 2.5 if base == 1 else 0.0
        c.line(x + 2.2, mid + 3.4, x - 0.6 - largo / 3, mid - 5.5 - largo)
        c.setLineWidth(0.5)


def _draw_dot(c, x, y):
    c.circle(x, y, 0.9, stroke=0, fill=1)


def _draw_figures(c, figs, xs, y, gap, bx, mw):
    """Plicas, barras, banderas y puntillos debajo de la tab, y silencios dentro (y = linea de
    arriba). Plica normal para negra y menores, corta para la blanca, nada para la redonda."""
    stem_top = y - 3 * gap - 4
    stem_bot = stem_top - 15
    grupos = beam_groups(figs)
    en_grupo = {i for g in grupos for i in g}
    for i, f in enumerate(figs):
        x = bx + mw / 2 if f["rest"] and f["len"] == SLOTS else xs[f["slot"]]
        if f["rest"]:
            _draw_rest(c, x, y, gap, f["base"])
            if f["dot"]:
                _draw_dot(c, x + 4.5, y - 1.5 * gap + 2)
            continue
        if f["base"] >= 16:
            if f["dot"]:
                _draw_dot(c, x + 3, stem_top - 2)
            continue
        fin = stem_top - 8 if f["base"] == 8 else stem_bot
        c.setLineWidth(0.7)
        c.line(x, stem_top, x, fin)
        c.setLineWidth(0.5)
        if f["dot"]:                                         # a la derecha de la plica (o de la bandera)
            _draw_dot(c, x + (6.5 if f["base"] <= 2 and i not in en_grupo else 2.8), fin + 2)
        if f["base"] <= 2 and i not in en_grupo:          # bandera(s): plica hacia abajo, sube a la derecha
            for j in range(1 if f["base"] == 2 else 2):
                yy = stem_bot + 3.6 * j
                p = c.beginPath()
                p.moveTo(x, yy)
                p.curveTo(x + 1.2, yy + 3.2, x + 5.2, yy + 4.2, x + 4.4, yy + 9)
                p.curveTo(x + 4.6, yy + 5.6, x + 1.8, yy + 4.6, x, yy + 2.6)
                p.close()
                c.drawPath(p, stroke=0, fill=1)
    for g in grupos:
        xa, xb = xs[figs[g[0]]["slot"]], xs[figs[g[-1]]["slot"]]
        c.rect(xa - 0.35, stem_bot, xb - xa + 0.7, 1.8, stroke=0, fill=1)
        for n, i in enumerate(g):                           # segunda barra de las semicorcheas
            if figs[i]["base"] != 1:
                continue
            xi = xs[figs[i]["slot"]]
            sig = g[n + 1] if n + 1 < len(g) else None
            if sig is not None and figs[sig]["base"] == 1:
                c.rect(xi - 0.35, stem_bot + 3.4, xs[figs[sig]["slot"]] - xi + 0.7, 1.6, stroke=0, fill=1)
            elif not (n > 0 and figs[g[n - 1]]["base"] == 1):
                lado = 4 if n == 0 else -4
                c.rect(min(xi, xi + lado), stem_bot + 3.4, 4, 1.6, stroke=0, fill=1)


def _tempo_mark(c, x, y, bpm):
    """Negra = bpm encima del primer compas."""
    c.ellipse(x, y, x + 4.6, y + 3.4, stroke=0, fill=1)
    c.setLineWidth(0.7)
    c.line(x + 4.3, y + 1.8, x + 4.3, y + 11)
    c.setLineWidth(0.5)
    c.setFont("Helvetica-Bold", 8)
    c.drawString(x + 7, y + 0.5, f"= {bpm:.0f}")


def render_pdf(measures, title="Tablatura de bajo", bpm=None, extras=None, arts=None,
               times=None, t0=None, step=None, barras=None) -> bytes:
    """Tab en PDF con el ritmo debajo (plicas, barras, banderas, puntillos), silencios en la tab,
    ligaduras y la marca de tempo. Las duraciones salen de times/t0/step (rhythm_from_tab); sin
    ellos, cada nota dura hasta la siguiente."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    if not MARCAR_LIGADOS:
        arts = None
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    W, H = A4
    margin, gap = 40, 9
    x0 = margin + 18
    sys_h = 3 * gap + 60
    rows = layout_rows(measures, extras, arts, W - x0 - margin)
    ritmo = rhythm_from_tab(measures, times, t0, step, barras)

    c.setTitle(title)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(margin, H - margin, title[:80])
    c.setFont("Helvetica", 9)
    sub = "4/4 - E A D G" + (f" - aprox. {bpm:.0f} BPM" if bpm else "")
    c.drawString(margin, H - margin - 14, sub)
    c.drawString(margin, H - margin - 26, "Generada automáticamente: revisar antes de tocar. Debajo de la tab, "
                                          "el ritmo de cada nota.")
    c.drawString(margin, H - margin - 38, ("h = hammer-on, p = pull-off; d" if MARCAR_LIGADOS else "D")
                 + "os cifras en la misma columna suenan a la vez.")
    y = H - margin - 70
    previa = None                                          # (x, cuerda, fila) de la nota que suena

    for ri, row in enumerate(rows):
        if y < margin + sys_h:
            c.showPage()
            y = H - margin - 14
        width = sum(item[3] for item in row)
        c.setFont("Helvetica-Bold", 9)
        for i, name in enumerate(reversed(STRING_NAMES)):  # G arriba, E abajo
            c.drawString(margin + 4, y - i * gap - 3, name)
        c.setLineWidth(0.5)
        for i in range(4):
            c.line(x0, y - i * gap, x0 + width, y - i * gap)
        if ri == 0 and bpm:
            _tempo_mark(c, x0 + 14, y + 13, bpm)
        for mi, mx, rel, mw in row:
            xs = [x0 + v for v in rel]
            bx = x0 + mx
            slots = measures[mi]
            ex_row = extras[mi] if extras and mi < len(extras) else None
            ar_row = arts[mi] if arts and mi < len(arts) else None
            c.line(bx, y, bx, y - 3 * gap)
            c.setFont("Helvetica", 7)
            c.drawString(bx + 2, y + 5, str(mi + 1))
            for k, note in enumerate(slots):
                if not note:
                    continue
                pares = [note]
                if ex_row and ex_row[k]:
                    pares.append(ex_row[k])
                for s, f in pares:
                    ty = y - (3 - s) * gap
                    label = str(f)
                    lw = _label_w(label) - 1.0
                    c.setFillColorRGB(1, 1, 1)
                    c.rect(xs[k] - lw / 2, ty - 4, lw, 8, stroke=0, fill=1)
                    c.setFillColorRGB(0, 0, 0)
                    c.setFont(LABEL_FONT, LABEL_SIZE)
                    c.drawCentredString(xs[k], ty - 2.8, label)
                if ar_row and ar_row[k]:                      # h / p antes de la nota
                    c.setFont("Helvetica-Bold", 6)
                    c.drawRightString(xs[k] - _label_w(str(note[1])) / 2, y - (3 - note[0]) * gap + 2.5,
                                      ar_row[k])
            figs = rhythm_figures(ritmo[mi])
            _draw_figures(c, figs, xs, y, gap, bx, mw)
            for f in figs:                                  # ligaduras, sobre la cuerda de la nota
                x = xs[f["slot"]]
                if f["rest"]:
                    previa = None
                elif f["attack"]:
                    previa = (x, slots[f["slot"]][0] if slots[f["slot"]] else None, ri)
                elif f["tie"] and previa and previa[1] is not None:
                    ys = y - (3 - previa[1]) * gap + 4.5
                    xa = previa[0] + 3 if previa[2] == ri else max(x - 12, x0 - 3)   # viene de la fila anterior
                    c.setLineWidth(0.6)
                    c.bezier(xa, ys, xa + 2, ys + 3, x - 2, ys + 3, x, ys)
                    c.setLineWidth(0.5)
                    previa = (x, previa[1], ri)
        c.line(x0 + width, y, x0 + width, y - 3 * gap)
        y -= sys_h
    c.save()
    return buf.getvalue()


# ---------------------------------------------------------------- 6. texto ASCII
TEXT_WIDTH = 60   # ancho maximo de linea: las tabs en texto mas largas se parten al mostrarlas


def _text_measure(slots, ex_row, ar_row):
    """Un compas -> 4 cadenas (indice = cuerda, 0 = E). Cada hueco es una columna de
    semicorchea; su ancho es el de la cifra mas larga de esa columna, igual en las 4 cuerdas.
    Si en la columna siguiente hay otra cifra en la misma cuerda se deja un '-' entre las dos
    (si no, 3 y 3 se leerian 33); no hace falta si la siguiente empieza por h/p (5h7)."""
    cols = []
    for k, note in enumerate(slots):
        labels = {}
        if note:
            labels[note[0]] = ((ar_row[k] or "") if ar_row and k < len(ar_row) else "") + str(note[1])
        extra = ex_row[k] if ex_row and k < len(ex_row) else None
        if extra and extra[0] not in labels:
            labels[extra[0]] = str(extra[1])
        cols.append(labels)
    rows = [[] for _ in STRING_NAMES]
    for k, labels in enumerate(cols):
        nxt = cols[k + 1] if k + 1 < len(cols) else {}
        sep = any(s in nxt and nxt[s][0].isdigit() for s in labels)
        w = max([1] + [len(t) for t in labels.values()]) + (1 if sep else 0)
        for s in range(len(STRING_NAMES)):
            rows[s].append(labels.get(s, "").ljust(w, "-"))
    return ["".join(r) + "|" for r in rows]


def render_text(measures, title="Tablatura de bajo", bpm=None, extras=None, arts=None,
                width=TEXT_WIDTH) -> str:
    """Tablatura en texto ASCII: cabecera con afinacion, compas, tempo y leyenda; barras de compas
    y lineas de `width` caracteres como maximo (un compas mas ancho que eso va solo en su linea).
    Mismos datos que render_pdf. Sin ritmo, como las tabs de texto de Ultimate Guitar: las
    duraciones solo van en el PDF."""
    if not MARCAR_LIGADOS:
        arts = None
    sub = "Afinacion: E A D G (estandar) | 4/4" + (f" | aprox. {bpm:.0f} BPM" if bpm else "")
    out = [title, sub,
           "Generada automaticamente: revisar antes de tocar."]
    if MARCAR_LIGADOS:
        out.append("h = hammer-on, p = pull-off.")
    out += ["Dos cifras en la misma columna suenan a la vez.",
           "Cada columna es una semicorchea (16 por compas).",
           "Encima de cada linea, el numero de compas.",
           ""]
    blocks = []
    for mi, slots in enumerate(measures):
        ex_row = extras[mi] if extras and mi < len(extras) else None
        ar_row = arts[mi] if arts and mi < len(arts) else None
        blocks.append((mi + 1, _text_measure(slots, ex_row, ar_row)))

    prefix = 2   # "G|"
    i = 0
    while i < len(blocks):
        line = [blocks[i]]
        used = prefix + len(blocks[i][1][0])
        i += 1
        while i < len(blocks) and used + len(blocks[i][1][0]) <= width:
            used += len(blocks[i][1][0])
            line.append(blocks[i])
            i += 1
        nums = " " * prefix
        for num, rows in line:
            nums += str(num).ljust(len(rows[0]))
        out.append(nums.rstrip())
        for s in reversed(range(len(STRING_NAMES))):                  # G arriba, E abajo
            out.append(STRING_NAMES[s] + "|" + "".join(rows[s] for _, rows in line))
        out.append("")
    return "\n".join(out)
