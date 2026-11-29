"""Auto-mejora: sintetiza la tab como un "bajo virtual", la compara con el bajo original
y ajusta los parametros de la transcripcion por cancion.

El puntaje mide cuanto se parece lo que dice la tab a lo que suena en el stem. No es
verdad de terreno (no hay partitura de referencia), asi que sirve para comparar
intentos de la MISMA cancion y para aprender parametros que suelen puntuar bien.
"""
import json
import logging
import threading
import time
from pathlib import Path
from statistics import median

import numpy as np

import pipeline

log = logging.getLogger("basstab")

SR = 22050
LEARNED_FILE = Path(__file__).parent / "learned_params.json"
_LOCK = threading.Lock()

BASE_PARAMS = {"clean": "normal", "bpm": None, "min_amp": 0.25, "legato_ratio": 1.3, "min_len": 0.0,
               "consensus_tol": pipeline.CONSENSUS_TOL, "consensus_votes": pipeline.CONSENSUS_MIN_VOTES,
               "merge_window": pipeline.MERGE_WINDOW, "simul_min_rel": pipeline.SIMUL_MIN_REL}
# Valores a probar por parametro (busqueda coordenada a coordenada, en este orden: primero lo que
# va antes en el pipeline). Cada lista es el valor por defecto y uno a cada lado: no salen de una
# cancion concreta.
# Solo entra lo que el puntaje puede ver: la sintesis usa altura y tiempo de cada nota. Por eso
# legato_ratio no se busca: solo cambia cuerda y traste (ligados), nunca la altura ni el tiempo.
SEARCH = {
    "consensus_tol": [0.05, 0.08, 0.11],     # solo con consenso (necesita las corridas)
    "consensus_votes": [2, 3],               # solo con consenso
    "clean": ["suave", "normal", "agresiva"],
    "min_amp": [0.15, 0.25, 0.4],
    "min_len": [0.0, 0.08, 0.12],
    "merge_window": [0.03, 0.04, 0.06],
    "simul_min_rel": [0.35, 0.5, 0.7],
}
# Orden de desempate de `clean` en la moda (de menos a mas destructiva): borrar notas reales es lo
# que mas dano hizo en las mediciones.
CLEAN_MENOS_DESTRUCTIVA = ("ninguna", "suave", "normal", "agresiva")
CONSENSUS_KEYS = ("consensus_tol", "consensus_votes")
WEIGHTS = {"onset_f1": 0.35, "chroma": 0.35, "cqt": 0.15, "envelope": 0.15}


# ------------------------------------------------------------ sintesis
def tab_events(result):
    """[(inicio_s, fin_s, midi)] segun la rejilla de la tab (no segun el audio original)."""
    t0, step = result["t0"], result["step"]
    times = result.get("times") or []
    events = []
    for grid_name in ("measures", "extras"):
        grid = result.get(grid_name) or []
        for m, row in enumerate(grid):
            for k, note in enumerate(row or []):
                if not note:
                    continue
                start = pipeline.grid_time(m * pipeline.SLOTS + k, t0, step, result.get("barras"))
                real = times[m][k] if m < len(times) and times[m][k] else None
                dur = (real[1] - real[0]) if real else step
                dur = float(np.clip(dur, 0.5 * step, 8 * step))
                events.append((start, start + dur, pipeline.OPEN_MIDI[note[0]] + note[1]))
    return sorted(events)


def synth_events(events, n_samples, sr=SR):
    """Bajo sencillo: fundamental + 3 armonicos, ataque corto y caida exponencial."""
    out = np.zeros(n_samples, dtype=np.float32)
    for start, end, midi in events:
        a = int(start * sr)
        if a >= n_samples or a < 0:
            continue
        b = min(n_samples, int(end * sr) + int(0.05 * sr))
        n = b - a
        if n < 64:
            continue
        t = np.arange(n) / sr
        f0 = pipeline.midi_to_hz(midi)
        wave = sum(g * np.sin(2 * np.pi * f0 * h * t) for h, g in ((1, 1.0), (2, 0.5), (3, 0.25), (4, 0.12)))
        env = np.exp(-t / 0.6)
        env *= np.minimum(1.0, t / 0.005)
        rel = max(1, int(0.02 * sr))
        env[-rel:] *= np.linspace(1, 0, min(rel, n))
        out[a:b] += (wave * env).astype(np.float32)
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    return out / peak if peak > 0 else out


def synth_tab(result, n_samples, sr=SR):
    return synth_events(tab_events(result), n_samples, sr)


# ------------------------------------------------------------ comparacion
def _onset_f1(est_times, ref_times, tol=0.07):
    est, ref = sorted(est_times), sorted(ref_times)
    if not est or not ref:
        return 0.0
    used, hits = set(), 0
    for e in est:
        best, best_d = None, tol
        for j, r in enumerate(ref):
            d = abs(e - r)
            if j not in used and d <= best_d:
                best, best_d = j, d
        if best is not None:
            used.add(best)
            hits += 1
    p, r = hits / len(est), hits / len(ref)
    return 0.0 if p + r == 0 else 2 * p * r / (p + r)


def _frame_cosine(a, b, weights=None):
    num = np.sum(a * b, axis=0)
    den = np.linalg.norm(a, axis=0) * np.linalg.norm(b, axis=0) + 1e-9
    cos = num / den
    if weights is None:
        return float(np.mean(cos))
    w = weights / (weights.sum() + 1e-9)
    return float(np.sum(cos * w))


def reference_features(y_orig, sr=SR, hop=512):
    """Lo que score_audio mide del audio original. No depende de la tab, asi que la
    auto-mejora lo calcula una vez y lo reutiliza en todos los intentos."""
    import librosa

    kw = dict(sr=sr, hop_length=hop, fmin=librosa.note_to_hz("C1"), n_bins=48, bins_per_octave=12)
    return {
        "n": len(y_orig), "sr": sr, "hop": hop,
        "onsets": librosa.onset.onset_detect(y=y_orig, sr=sr, hop_length=hop, units="time"),
        "rms": librosa.feature.rms(y=y_orig, hop_length=hop)[0],
        "chroma": librosa.feature.chroma_cqt(y=y_orig, sr=sr, hop_length=hop, fmin=librosa.note_to_hz("C1")),
        "cqt": np.abs(librosa.cqt(y_orig, **kw)),
    }


def score_audio(y_orig, y_syn, est_onsets, sr=SR, ref=None):
    """Puntaje 0..1 y desglose. y_orig y y_syn: misma longitud y sr.
    ref: reference_features(y_orig) ya calculado; si no sirve para este caso se recalcula."""
    import librosa

    n = min(len(y_orig), len(y_syn))
    y_orig, y_syn = y_orig[:n], y_syn[:n]
    hop = 512
    if ref is None or (ref["n"], ref["sr"], ref["hop"]) != (n, sr, hop):
        ref = reference_features(y_orig, sr, hop)

    ref_onsets = ref["onsets"]
    onset = _onset_f1(est_onsets, ref_onsets)

    # peso por energia del original: los silencios no deben dominar la media
    rms_o = ref["rms"]
    rms_s = librosa.feature.rms(y=y_syn, hop_length=hop)[0]

    c_o = ref["chroma"]
    c_s = librosa.feature.chroma_cqt(y=y_syn, sr=sr, hop_length=hop, fmin=librosa.note_to_hz("C1"))
    m = min(c_o.shape[1], c_s.shape[1], len(rms_o))
    w = rms_o[:m] ** 2
    chroma = _frame_cosine(c_o[:, :m], c_s[:, :m], w)

    # CQT con octava (4 octavas desde E1): castiga los errores de octava que el chroma no ve
    kw = dict(sr=sr, hop_length=hop, fmin=librosa.note_to_hz("C1"), n_bins=48, bins_per_octave=12)
    q_o = ref["cqt"]
    q_s = np.abs(librosa.cqt(y_syn, **kw))
    m2 = min(q_o.shape[1], q_s.shape[1], len(rms_o))
    cqt = _frame_cosine(q_o[:, :m2], q_s[:, :m2], rms_o[:m2] ** 2)

    k = min(len(rms_o), len(rms_s))
    if k > 2 and np.std(rms_o[:k]) > 1e-9 and np.std(rms_s[:k]) > 1e-9:
        env = float(np.clip(np.corrcoef(rms_o[:k], rms_s[:k])[0, 1], 0, 1))
    else:
        env = 0.0

    parts = {"onset_f1": onset, "chroma": chroma, "cqt": cqt, "envelope": env}
    total = sum(WEIGHTS[key] * float(np.clip(v, 0, 1)) for key, v in parts.items())
    parts = {key: round(float(v), 4) for key, v in parts.items()}
    return round(total, 4), parts


def score_result(result, y_orig, sr=SR, ref=None):
    events = tab_events(result)
    syn = synth_events(events, len(y_orig), sr)
    return score_audio(y_orig, syn, [e[0] for e in events], sr, ref=ref)


# ------------------------------------------------------------ aprendizaje global
def load_learned():
    with _LOCK:
        try:
            return json.loads(LEARNED_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []


def save_learned(entry, keep=200):
    with _LOCK:
        try:
            data = json.loads(LEARNED_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = []
        data.append(entry)
        LEARNED_FILE.write_text(json.dumps(data[-keep:], ensure_ascii=False, indent=1), encoding="utf-8")


def _moda(key, vals):
    """Valor mas frecuente. Empate: gana el menos destructivo. `clean` sigue
    CLEAN_MENOS_DESTRUCTIVA (un valor desconocido va despues, ordenado por str); los demas
    (consensus_votes), el menor. No depende del orden de `vals` ni del de un set."""
    cuenta = {}
    for v in vals:
        cuenta[v] = cuenta.get(v, 0) + 1
    if key == "clean":
        def rango(v):
            if v in CLEAN_MENOS_DESTRUCTIVA:
                return (0, CLEAN_MENOS_DESTRUCTIVA.index(v), "")
            return (1, 0, str(v))
        return min(cuenta, key=lambda v: (-cuenta[v], rango(v)))
    return min(cuenta, key=lambda v: (-cuenta[v], v))


def prior_params(history=None, top=20):
    """Parametros de partida: mediana (o moda) del mejor intento de cada una de las `top`
    canciones mas recientes. En un empate de la moda gana el menos destructivo (ver _moda).

    El puntaje solo compara intentos de la MISMA cancion: por eso cada cancion aporta un voto
    (su mejor intento) y las canciones no se ordenan entre si por puntaje. Una entrada sin
    titulo cuenta como una cancion aparte."""
    history = load_learned() if history is None else history
    best, last_seen = {}, {}
    for i, h in enumerate(history):
        if not h.get("params") or h.get("score") is None:
            continue
        key = h.get("title") or f"#{i}"
        last_seen[key] = i
        if key not in best or h["score"] > best[key]["score"]:
            best[key] = h
    rows = [best[k] for k in sorted(best, key=last_seen.get)][-top:]
    if len(rows) < 3:
        return dict(BASE_PARAMS)
    out = dict(BASE_PARAMS)
    for key in ("min_amp", "legato_ratio", "min_len", "consensus_tol", "merge_window", "simul_min_rel"):
        vals = [h["params"][key] for h in rows if h["params"].get(key) is not None]
        if vals:
            out[key] = round(float(median(vals)), 3)
    for key in ("clean", "consensus_votes"):          # valores discretos: la moda
        vals = [h["params"].get(key) for h in rows if h["params"].get(key) is not None]
        if vals:
            out[key] = _moda(key, vals)
    return out


# ------------------------------------------------------------ bucle de mejora
def improve(bass, raw, y, sr, bpm=None, title="", max_evals=18, on_stage=lambda _t: None, runs=None,
            golpes=None):
    """Busca parametros que suban el puntaje. Devuelve (result, info).

    Reutiliza las notas crudas de Basic Pitch (lo caro): solo repite auditoria,
    rejilla y digitacion. No prueba x1/2 ni x2 del tempo: la octava la fija pipeline.grid_candidates
    (con el puntaje, Creep pasaba de 92.6 a 185 bpm; ver "Compases: pulso y primer tiempo" en
    mediciones/bucle/registro.md).
    runs: corridas de pipeline.detect_consensus(return_runs=True). Con ellas tambien prueba otra
    tolerancia y minimo de votos del consenso (repite solo la votacion). Sin ellas, raw se usa tal cual.
    Rejilla: sin bpm manual, el tempo se fija UNA vez por cancion con los ataques de raw
    (pipeline.grid_candidates: pulso amplio afinado) y todos los intentos usan la misma; el puntaje
    elige entre los dos mejores picos. Recalcularlo en cada intento hacia saltar el tempo segun los parametros (ver
    mediciones/bucle/registro.md, investigacion de 003).
    """
    history = []
    ref = None                       # rasgos del original: se calculan en el primer intento y se reutilizan
    beat_cache = {}                  # beat_track por bpm inicial: mismo audio en todos los intentos
    vote_cache = {}                  # (tol, votos) -> notas del consenso
    peaks = []                       # [(bpm, fase, coherencia)] de la rejilla, una vez por cancion
    if bpm is None:
        peaks = pipeline.grid_candidates([n[0] for n in raw])
        log.info("Auto-mejora: tempos candidatos de la rejilla %s", [round(p[0], 2) for p in peaks])
    # tempo por tramos: un mapa por pico, tambien una vez por cancion (golpes de bateria o notas de raw)
    maps = [pipeline.tempo_map([n[0] for n in raw], b, fase, golpes) for b, fase, _r in peaks]

    def raw_for(params):
        key = (params["consensus_tol"], params["consensus_votes"])
        if runs is None or key == (pipeline.CONSENSUS_TOL, pipeline.CONSENSUS_MIN_VOTES):
            return raw
        if key not in vote_cache:
            vote_cache[key] = pipeline.consensus_notes(runs, min_votes=key[1], tol=key[0])[0]
        return vote_cache[key]

    def grid_for(params):
        if params["bpm"] is not None or not peaks:
            return None
        b, fase, _r = peaks[params["tempo_pico"]]
        return b, fase

    def map_for(params):
        return maps[params["tempo_pico"]] if params["bpm"] is None and peaks else None

    def run(params):
        nonlocal ref
        res = pipeline.build_result(bass, raw_for(params), y, sr, bpm=params["bpm"], clean=params["clean"],
                                    min_amp=params["min_amp"], legato_ratio=params["legato_ratio"],
                                    min_len=params["min_len"], beat_cache=beat_cache,
                                    merge_window=params["merge_window"], simul_min_rel=params["simul_min_rel"],
                                    grid=grid_for(params), mapa=map_for(params), golpes=golpes)
        if ref is None:
            ref = reference_features(y, sr)
        total, parts = score_result(res, y, sr, ref=ref)
        history.append({"params": dict(params), "score": total, "parts": parts})
        log.info("Auto-mejora intento %d: %s -> %.4f", len(history), params, total)
        return res, total, parts

    start = prior_params()
    start["bpm"] = bpm
    start["tempo_pico"] = 0          # indice en peaks; no se aprende entre canciones
    if runs is None:                 # sin corridas no se puede repetir la votacion
        start["consensus_tol"], start["consensus_votes"] = pipeline.CONSENSUS_TOL, pipeline.CONSENSUS_MIN_VOTES
    on_stage("Auto-mejora: puntaje inicial")
    best_params = dict(start)
    best_res, best_score, best_parts = run(best_params)
    first_score = best_score
    evals = 1

    def try_candidate(key, value, ok=lambda _res: True):
        nonlocal best_params, best_res, best_score, best_parts, evals
        if evals >= max_evals or best_params.get(key) == value:
            return
        cand = dict(best_params)
        cand[key] = value
        try:
            res, total, parts = run(cand)
        except RuntimeError:        # p.ej. el filtro dejo 0 notas
            evals += 1
            return
        evals += 1
        if not ok(res):
            log.info("Auto-mejora: %s=%s descartado (pierde notas por choque de huecos)", key, value)
            return
        if total > best_score + 1e-4:
            best_params, best_res, best_score, best_parts = cand, res, total, parts

    if bpm is None:
        on_stage("Auto-mejora: probando tempo")
        # otro pico de la rejilla (tempo cercano). Con tempo por tramos no: el mapa ya sigue el tempo y
        # el segundo pico solo cambiaba la tab por ruido del puntaje (Odisseo: el mapa se resbalaba).
        for i in range(1, len(peaks) if maps and maps[0] is None else 1):
            try_candidate("tempo_pico", i)
        # Sin pruebas de doble/medio tempo: el puntaje no es verdad de terreno y elegia la octava mal
        # (Creep a 185 bpm). La octava sale del pulso (grid_candidates).
    for key, values in SEARCH.items():
        if key in CONSENSUS_KEYS and runs is None:
            continue
        on_stage(f"Auto-mejora: ajustando {key}")
        for v in values:
            if key == "consensus_votes" and v > len(runs):
                continue
            try_candidate(key, v)

    info = {
        "score": best_score, "score_inicial": first_score, "parts": best_parts,
        "params": best_params, "intentos": evals,
        "mejora": round(best_score - first_score, 4),
        "tempos_candidatos": [round(p[0], 2) for p in peaks],
    }
    save_learned({"title": title, "params": best_params, "score": best_score, "ts": int(time.time())})
    best_res["selfimprove"] = info
    return best_res, info
