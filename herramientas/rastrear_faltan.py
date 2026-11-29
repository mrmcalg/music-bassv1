"""Rastrea cada `faltan` de una evaluacion a ciegas hasta la PRIMERA etapa de la app donde se perdio la nota.
Solo mide; no cambia la app (instrumenta por monkeypatch sin alterar el comportamiento).

    PYTHONHASHSEED=0 .venv\\Scripts\\python.exe herramientas/rastrear_faltan.py <stem> <referencia.json> --excluir TEXTO
        --bateria <drums.mp3> --learned <learned_params.json congelado> --agregado <json en mediciones/> --detalle <json en datos/>

Corre la app igual que evaluar_a_ciegas.main (carpeta temporal, nombres neutros, learned = copia de --learned sin
las entradas con TEXTO). La referencia solo se lee DESPUES de que la app termino.

Categorias (la primera que cumple; "presente" = nota a <= TOL del instante de la faltante, misma altura o +-12):
stem_mudo, ninguna_corrida, una_corrida, consenso_otro, min_len, auditoria_<regla>, voces (min_amp | mismo_instante),
cuantizacion (movida | perdida), auto_mejora, otra (en_tab_final_emparejada_con_otro_ataque | sin_explicar).
P0 = primera llamada a build_result (parametros de partida de la auto-mejora); FINAL = la que devuelve transcribe.
`agregado` lleva solo conteos (sin alturas ni lista de notas); `detalle` (a datos/) lleva cada faltante y la tab final.
"""
import argparse
import datetime
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
import selfimprove  # noqa: E402
import evaluar_a_ciegas as eva  # noqa: E402
from evaluar_a_ciegas import BPM_MIN, BPM_MAX, faltan_stem_mudo, historial_sin, sha256  # noqa: E402
from medir_tab_referencia import TOL, medir, notas_de_tab  # noqa: E402
from validar_umbral_ataque import ajustar  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
PARAMS_ESCALARES = ("bpm", "clean", "min_amp", "legato_ratio", "min_len", "merge_window", "simul_min_rel")


# ------------------------------------------------------------ copia instrumentada de audit_notes
def audit_notes_razones(y, sr, notes, level="normal"):
    """Copia de pipeline.audit_notes (mismo (out, stats)) que ademas dice por nota de entrada que regla la quito
    {"fuera_de_rango", "armonico", "duplicada", "floja", None} y si se le corrigio la octava."""
    p = pipeline
    cfg = p.AUDIT_LEVELS.get(level, p.AUDIT_LEVELS["normal"])
    stats = {"entraron": len(notes), "octava": 0, "fuera_de_rango": 0,
             "armonico": 0, "duplicadas": 0, "flojas": 0}
    razon = [None] * len(notes)
    octava = [False] * len(notes)
    cand = []
    for idx, (start, end, midi, amp) in enumerate(notes):
        seg = p._segment(y, sr, start, end)
        if seg is None:
            cand.append({"s": start, "e": end, "m": midi, "a": amp, "ener": None, "i": idx})
            continue
        freqs, mag = p._spectrum(seg, sr)
        banda = (freqs >= 40) & (freqs <= 400)
        piso = 0.05 * float(np.max(mag[banda])) if banda.any() else 0.0
        m = midi
        for _ in range(2):
            if m - 12 < p.BASS_MIN_MIDI:
                break
            f = p.midi_to_hz(m)
            abajo = p._band(freqs, mag, f / 2.0)
            if abajo > piso and abajo > cfg["oct"] * p._band(freqs, mag, f):
                m -= 12
                stats["octava"] += 1
                octava[idx] = True
            else:
                break
        if m > p.BASS_MAX_MIDI and m - 12 >= p.BASS_MIN_MIDI:
            m -= 12
            stats["octava"] += 1
            octava[idx] = True
        if not p.BASS_MIN_MIDI <= m <= p.BASS_MAX_MIDI:
            stats["fuera_de_rango"] += 1
            razon[idx] = "fuera_de_rango"
            continue
        cand.append({"s": start, "e": end, "m": m, "a": amp, "i": idx,
                     "ener": p._band(freqs, mag, p.midi_to_hz(m)) / seg.size})

    vivas = [i for i, c in enumerate(cand) if c["ener"] is not None]
    ini = np.array([cand[i]["s"] for i in vivas], dtype=float)
    fin = np.array([cand[i]["e"] for i in vivas], dtype=float)
    a_la_vez = {}
    for k, i in enumerate(vivas):
        c = cand[i]
        sel = np.nonzero(~((fin <= c["s"]) | (ini >= c["e"])))[0]
        a_la_vez[i] = [cand[vivas[j]] for j in sel if j != k]

    for i, c in enumerate(cand):
        if c["ener"] is None:
            continue
        for o in a_la_vez[i]:
            if o.get("fuera"):
                continue
            if c["m"] - o["m"] in (12, 19, 24) and c["ener"] < cfg["arm"] * o["ener"]:
                c["fuera"] = "armonico"
                stats["armonico"] += 1
                break

    for i, c in enumerate(cand):
        if c["ener"] is None or c.get("fuera"):
            continue
        for o in a_la_vez[i]:
            if o.get("fuera"):
                continue
            if o["m"] != c["m"]:
                continue
            if (c["ener"], c["s"]) < (o["ener"], o["s"]):
                c["fuera"] = "duplicada"
                stats["duplicadas"] += 1
                break

    vivos = [c for c in cand if not c.get("fuera") and c["ener"] is not None]
    if vivos:
        tipico = float(np.median([c["ener"] for c in vivos]))
        for c in vivos:
            if c["ener"] < cfg["flojas"] * tipico:
                c["fuera"] = "floja"
                stats["flojas"] += 1

    for c in cand:
        if c.get("fuera"):
            razon[c["i"]] = c["fuera"]
    out = [(c["s"], c["e"], c["m"], c["a"]) for c in cand if not c.get("fuera")]
    stats["salieron"] = len(out)
    return out, stats, razon, octava


# ------------------------------------------------------------ instrumentacion
class Traza:
    def __init__(self):
        self.consenso = None          # (raw, stats, runs)
        self.llamadas = []            # una por build_result: dict
        self.actual = None
        self.audit_ok = 0


def instrumentar(tr: Traza):
    real_dc, real_br = pipeline.detect_consensus, pipeline.build_result
    real_audit, real_voices, real_quant = pipeline.audit_notes, pipeline.to_voices, pipeline.quantize

    def dc(*a, **k):
        r = real_dc(*a, **k)
        if tr.consenso is None:
            tr.consenso = r
        return r

    def audit(y, sr, notes, level="normal"):
        real = real_audit(y, sr, notes, level)
        if tr.actual is None:
            return real
        out, stats, razon, octava = audit_notes_razones(y, sr, notes, level)
        if out != real[0] or stats != real[1]:
            raise SystemExit("ERROR: la copia instrumentada de audit_notes no coincide con pipeline.audit_notes")
        tr.audit_ok += 1
        tr.actual.update(audit_in=list(notes), audit_out=list(real[0]), audit_razon=razon, audit_octava=octava)
        return real

    def voices(notes, *a, **k):
        out = real_voices(notes, *a, **k)
        if tr.actual is not None:
            tr.actual.update(voces_in=list(notes), voces_out=list(out))
        return out

    def quant(*a, **k):
        r = real_quant(*a, **k)
        if tr.actual is not None:
            tr.actual["quantize"] = True
        return r

    def br(bass, raw, y, sr, *a, **k):
        # kwargs de nombre: build_result se llama con keywords (selfimprove.run); los posicionales extra no se esperan
        if a:
            raise SystemExit("ERROR: build_result llamado con posicionales extra")
        d = {"raw": list(raw), "kwargs": {n: k.get(n) for n in PARAMS_ESCALARES}, "grid": k.get("grid")}
        tr.actual = d
        try:
            res = real_br(bass, raw, y, sr, **k)
        finally:
            tr.actual = None
        d["result"] = res
        tr.llamadas.append(d)
        return res

    pipeline.detect_consensus, pipeline.build_result = dc, br
    pipeline.audit_notes, pipeline.to_voices, pipeline.quantize = audit, voices, quant


# ------------------------------------------------------------ clasificacion
def lista(notas):
    """Normaliza a [(t, midi, amp)]; acepta (s,e,m,a) o (t,m)."""
    return [(n[0], n[2], n[3]) if len(n) == 4 else (n[0], n[1], None) for n in notas]


def coincide(nt, te, m):
    return abs(nt[0] - te) <= TOL and (nt[1] == m or abs(nt[1] - m) == 12)


def presente(notas, te, m):
    return any(coincide(n, te, m) for n in notas)


def cercana(notas, te, m=None):
    c = [n for n in notas if m is None or n[1] == m or abs(n[1] - m) == 12]
    return min(c, key=lambda n: abs(n[0] - te)) if c else None


def clasificar(te, m, ctx):
    """Devuelve (categoria, subrazon, lista de notas de la etapa donde se perdio)."""
    if ctx["mudo"]:
        return "stem_mudo", "", None
    runs = [lista(r) for r in ctx["runs"]]
    n_run = sum(presente(r, te, m) for r in runs)
    union = [n for r in runs for n in r]
    if n_run == 0:
        return "ninguna_corrida", "", union
    if n_run == 1:
        return "una_corrida", "", union
    raw = lista(ctx["raw"])
    if not presente(raw, te, m):
        return "consenso_otro", "", raw
    filt = lista(ctx["raw_filtrado"])
    if not presente(filt, te, m):
        return "min_len", "", filt
    if ctx["clean"] != "ninguna":
        ain = lista(ctx["audit_in"])
        aout = lista(ctx["audit_out"])
        if presente(ain, te, m) and not presente(aout, te, m):
            cands = [i for i, n in enumerate(ain) if coincide(n, te, m)]
            con = [i for i in cands if ctx["razon"][i]] or cands
            i = min(con, key=lambda j: abs(ain[j][0] - te))
            return "auditoria_" + (ctx["razon"][i] or "otra_regla"), "", aout
    aout = lista(ctx["audit_out"])
    vout = lista(ctx["voces_out"])
    if presente(aout, te, m) and not presente(vout, te, m):
        c = cercana([n for n in aout if coincide(n, te, m)], te)
        sub = "min_amp" if c[2] < ctx["min_amp"] else "mismo_instante"
        return "voces", sub, vout
    tab0 = ctx["tab0"]
    if presente(vout, te, m) and not presente(tab0, te, m):
        movida = any(abs(n[0] - te) <= 0.15 and (n[1] == m or abs(n[1] - m) == 12) for n in tab0)
        return "cuantizacion", "movida" if movida else "perdida", tab0
    tabf = ctx["tabf"]
    if presente(tab0, te, m) and not presente(tabf, te, m):
        return "auto_mejora", "", tabf
    sub = "en_tab_final_emparejada_con_otro_ataque" if presente(tabf, te, m) else "sin_explicar"
    return "otra", sub, tabf


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("audio", type=Path)
    ap.add_argument("referencia", type=Path)
    ap.add_argument("--excluir", required=True)
    ap.add_argument("--bateria", type=Path)
    ap.add_argument("--learned", type=Path, required=True)
    ap.add_argument("--agregado", type=Path, required=True)
    ap.add_argument("--detalle", type=Path, required=True)
    a = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)

    tr = Traza()
    instrumentar(tr)
    t_inicio = time.time()
    eva.LEARNED_REAL = a.learned          # historial_sin lee de aqui
    with tempfile.TemporaryDirectory(prefix="ciegas_") as tmp:
        tmp = Path(tmp)
        src = tmp / ("entrada" + a.audio.suffix.lower())
        shutil.copyfile(a.audio, src)
        drums = None
        if a.bateria:
            drums = tmp / ("bateria" + a.bateria.suffix.lower())
            shutil.copyfile(a.bateria, drums)
        work = tmp / "work"
        work.mkdir()
        selfimprove.LEARNED_FILE = tmp / "learned_params.json"
        quitadas = historial_sin(a.excluir, selfimprove.LEARNED_FILE)
        print(f"historial: {quitadas} entradas con '{a.excluir}' fuera (copia temporal)")
        result = pipeline.transcribe(src, work, None, already_bass=True, clean="normal", auto_improve=True,
                                     title="entrada", consensus=True, drums=drums)
        y, sr = pipeline.load_mono(src)
        dur = len(y) / sr
    t_app = time.time() - t_inicio

    # --- la app termino: recien ahora se lee la referencia
    ref = json.loads(a.referencia.read_text(encoding="utf-8"))
    if not tr.llamadas or tr.consenso is None:
        raise SystemExit("ERROR: no se capturo build_result o detect_consensus")
    p0 = tr.llamadas[0]
    fin = [d for d in tr.llamadas if d["result"] is result]
    if len(fin) != 1:
        raise SystemExit("ERROR: no se halla la llamada FINAL por identidad")
    fin = fin[0]
    raw_c, cstats, runs = tr.consenso
    if runs is None:
        raise SystemExit("ERROR: detect_consensus sin corridas")

    notas = notas_de_tab(result)
    votos, bpm, T = ajustar(ref, [(t, None, m) for t, m in notas], dur, BPM_MIN, BPM_MAX)[0]
    P = 60.0 / bpm / 2
    met = medir(notas, ref, T, P)
    faltan = met["faltan_lista"]

    kw0 = p0["kwargs"]
    ml = kw0["min_len"] or 0.0
    tab0 = lista(notas_de_tab(p0["result"]))
    tabf = lista(notas)
    ctx_base = dict(runs=runs, raw=p0["raw"], raw_filtrado=[n for n in p0["raw"] if not ml or n[1] - n[0] >= ml],
                    clean=kw0["clean"], audit_in=p0.get("audit_in", []), audit_out=p0.get("audit_out", []),
                    razon=p0.get("audit_razon", []), voces_out=p0.get("voces_out", []),
                    min_amp=kw0["min_amp"], tab0=tab0, tabf=tabf)

    filas = []
    for comp, r, midi in faltan:
        te = T + ((comp - 1) * 8 + r) * P
        ctx = dict(ctx_base, mudo=faltan_stem_mudo([(comp, r, midi)], y, sr, T, P) == 1)
        cat, sub, etapa = clasificar(te, midi, ctx)
        cer = cercana(etapa, te) if etapa else None
        filas.append({"compas": comp, "instante": round(te, 3), "categoria": cat, "subrazon": sub, "midi": midi,
                      "cercana_en_etapa": {"t": round(cer[0], 3), "midi": cer[1]} if cer else None})
    if len(filas) != len(faltan):
        raise SystemExit("ERROR: cuentas no suman")

    n = len(filas)
    cats = Counter(f["categoria"] for f in filas)
    subs = Counter(f"{f['categoria']}/{f['subrazon']}" for f in filas if f["subrazon"])
    pct = lambda c: round(100.0 * c / n, 1) if n else 0.0  # noqa: E731

    def git(*args):
        try:
            return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True).stdout.strip()
        except Exception:
            return None

    def params_de(d):
        return {k: d["kwargs"][k] for k in PARAMS_ESCALARES}

    agregado = {
        "cancion": a.excluir, "faltan_total": n, "faltan_medir": met["faltan"],
        "por_categoria": {k: {"n": v, "pct": pct(v)} for k, v in sorted(cats.items())},
        "por_subrazon": {k: {"n": v, "pct": pct(v)} for k, v in sorted(subs.items())},
        "params_P0": params_de(p0), "params_FINAL": params_de(fin),
        "params_auto_mejora": (result.get("selfimprove") or {}).get("params"),
        "llamadas_build_result": len(tr.llamadas), "llamadas_audit_verificadas": tr.audit_ok,
        "alineacion": {"bpm": bpm, "votos": votos},
        "procedencia": {"fecha": datetime.date.today().isoformat(), "commit": git("rev-parse", "HEAD"),
                        "sha256_stem": sha256(a.audio), "sha256_referencia": sha256(a.referencia),
                        "sha256_learned": sha256(a.learned), "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED"),
                        "segundos_app": round(t_app, 1)},
    }
    a.agregado.parent.mkdir(parents=True, exist_ok=True)
    a.agregado.write_text(json.dumps(agregado, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    a.detalle.parent.mkdir(parents=True, exist_ok=True)
    a.detalle.write_text(json.dumps({"faltan": filas, "tab_final": result}, ensure_ascii=False, sort_keys=True),
                         encoding="utf-8")

    print(f"alineacion {bpm:.2f} bpm | faltan {n} | build_result: {len(tr.llamadas)} llamadas, "
          f"audit verificado en {tr.audit_ok} | app {t_app:.0f} s")
    print(f"{'categoria/subrazon':44s} {'n':>5s} {'%':>6s}")
    claves = sorted(cats, key=lambda k: -cats[k])
    for k in claves:
        print(f"{k:44s} {cats[k]:5d} {pct(cats[k]):6.1f}")
        for s, v in sorted(subs.items()):
            if s.startswith(k + "/"):
                print(f"  {s.split('/', 1)[1]:42s} {v:5d} {pct(v):6.1f}")
    print(f"{'total':44s} {n:5d} {100.0 if n else 0:6.1f}")
    for k in claves:
        ej = sorted((f for f in filas if f["categoria"] == k), key=lambda f: f["instante"])[:3]
        print(f"{k}: " + "; ".join(f"c{f['compas']} @{f['instante']:.3f}s" for f in ej))


if __name__ == "__main__":
    main()
