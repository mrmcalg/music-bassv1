"""Mide la fiabilidad de la auditoria con grabaciones cuya nota se conoce de antemano.

Fuera del flujo normal de la app: no modifica el detector, la auditoria ni la digitacion,
solo las importa y las usa tal cual.

Uso (desde la carpeta del proyecto):
    python herramientas/medir_auditoria.py toma.wav --cuerda E --traste-inicial 0 --traste-final 12

Pasos:
  1. Carga el audio igual que la app (pipeline.load_mono) y lo corta por silencios.
  2. Etiqueta cada corte por orden (traste inicial, +1, +2, ...).
  3. VERIFICA el etiquetado: numero de cortes y f0 de cada corte (librosa.pyin, ajeno a la
     auditoria). Si algo no cuadra, imprime la lista y sale con codigo 2 SIN medir nada
     y sin guardar cortes etiquetados.
  4. Guarda los cortes etiquetados (wav + manifiesto.json) para reutilizarlos.
  5. Mide:
     M1  evidencia de la auditoria (pico espectral en la fundamental, como en audit_notes)
         para la altura verdadera frente a +-1 semitono y +-1 octava, y la DECISION real
         de audit_notes cuando recibe cada altura falsa.
     M2  puntaje de auto-mejora (selfimprove.score_result) de la tab verdadera frente a
         copias con un 10 % de notas movidas un semitono / una octava; separacion.
     M3  relacion fundamental / segundo armonico por traste.
"""
import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402
import selfimprove  # noqa: E402

ALTERNATIVAS = {"+1 st": 1, "-1 st": -1, "+8va": 12, "-8va": -12}


# ------------------------------------------------------------------ cortes
def cortar(y, sr, top_db, min_hueco, min_dur, ataque_db=20.0, min_nivel_db=25.0):
    """Tramos con sonido separados por silencio. Une huecos cortos y descarta tramos cortos."""
    import librosa

    tramos = [list(t) for t in librosa.effects.split(y, top_db=top_db, frame_length=2048, hop_length=256)]
    unidos = []
    for a, b in tramos:
        if unidos and (a - unidos[-1][1]) / sr < min_hueco:
            unidos[-1][1] = b
        else:
            unidos.append([a, b])
    unidos = [(a, b) for a, b in unidos if (b - a) / sr >= min_dur]
    # inicio = ataque: primer cuadro a menos de `ataque_db` del pico del tramo. Sin esto, un
    # ruido previo apenas sobre el umbral desplaza el inicio y la ventana de la auditoria
    # (primeros 0.4 s) mira ruido en vez de la nota.
    hop = 256
    out, picos = [], []
    for a, b in unidos:
        rms = librosa.feature.rms(y=y[a:b], frame_length=1024, hop_length=hop, center=False)[0]
        if rms.size == 0:
            continue
        pico = float(rms.max())
        k = int(np.argmax(rms >= pico * 10 ** (-ataque_db / 20)))
        out.append((a + max(0, k - 1) * hop, b))
        picos.append(pico)
    # tramos mucho mas flojos que la nota mas fuerte: ruido, no notas tocadas
    if picos:
        ref = max(picos)
        out = [t for t, p in zip(out, picos) if p >= ref * 10 ** (-min_nivel_db / 20)]
    return [(a, b) for a, b in out if (b - a) / sr >= min_dur]


def f0_medida(seg, sr):
    """Mediana de f0 (pyin) en los cuadros con voz. Devuelve (hz o None, fraccion con voz)."""
    import librosa

    f0, voiced, _p = librosa.pyin(seg, fmin=30.0, fmax=400.0, sr=sr, frame_length=4096, hop_length=256)
    ok = voiced & np.isfinite(f0)
    if ok.sum() < 3:
        return None, float(ok.mean()) if ok.size else 0.0
    return float(np.median(f0[ok])), float(ok.mean())


def cents(f, f_ref):
    return 1200.0 * np.log2(f / f_ref)


def nombre(midi):
    import librosa

    return librosa.midi_to_note(midi, unicode=False)


# ------------------------------------------------------------------ M1
def evidencia(y, sr, start, end, midi):
    """Lo que audit_notes usa para decidir: pico en la fundamental / tamano del trozo."""
    seg = pipeline._segment(y, sr, start, end)
    if seg is None:
        return None
    freqs, mag = pipeline._spectrum(seg, sr)
    return pipeline._band(freqs, mag, pipeline.midi_to_hz(midi)) / seg.size


def decision_auditoria(y, sr, start, end, midi, level):
    """audit_notes con una sola nota: que altura sale, o None si la descarta."""
    out, _stats = pipeline.audit_notes(y, sr, [(start, end, midi, 1.0)], level)
    return out[0][2] if out else None


# ------------------------------------------------------------------ M2
def celda(midi):
    """[cuerda, traste] valido para midi en afinacion estandar (la cuerda mas grave posible)."""
    for s, o in enumerate(pipeline.OPEN_MIDI):
        if 0 <= midi - o <= pipeline.MAX_FRET:
            return [s, midi - o]
    return None


def tab_desde_notas(notas, step):
    """Resultado con la forma de build_result, con las notas en sus tiempos reales.
    notas: [(inicio, fin, midi)]. Rejilla t0=0 y paso `step`."""
    huecos = {}
    for s, e, m in notas:
        k = int(round(s / step))
        while k in huecos:          # dos notas no caben en el mismo hueco
            k += 1
        huecos[k] = (s, e, m)
    n_meas = max(huecos) // pipeline.SLOTS + 1
    measures = [[None] * pipeline.SLOTS for _ in range(n_meas)]
    times = [[None] * pipeline.SLOTS for _ in range(n_meas)]
    for k, (s, e, m) in huecos.items():
        c = celda(m)
        if c is None:
            raise ValueError(f"midi {m} no cabe en el bajo")
        measures[k // pipeline.SLOTS][k % pipeline.SLOTS] = c
        times[k // pipeline.SLOTS][k % pipeline.SLOTS] = [s, e]
    return {"measures": measures, "times": times, "t0": 0.0, "step": step, "extras": None}


def corromper(notas, frac, tipo, rng):
    """Copia con round(frac*N) notas movidas (al menos 1). Devuelve (copia, indices movidos)."""
    n = max(1, int(round(frac * len(notas))))
    idx = sorted(rng.sample(range(len(notas)), n))
    out = list(notas)
    for i in idx:
        s, e, m = out[i]
        if tipo == "semitono":
            d = rng.choice((-1, 1))
        else:
            d = rng.choice((-12, 12))
        if celda(m + d) is None:     # no existe en el bajo: se usa la otra direccion
            d = -d
        out[i] = (s, e, m + d)
    return out, idx


# ------------------------------------------------------------------ M3
def relacion_h1_h2(y, sr, start, end, midi):
    """Pico en f0 y en 2*f0 sobre el mismo trozo que mira la auditoria (primeros 0.4 s)."""
    seg = pipeline._segment(y, sr, start, end)
    freqs, mag = pipeline._spectrum(seg, sr)
    f = pipeline.midi_to_hz(midi)
    h1, h2 = pipeline._band(freqs, mag, f), pipeline._band(freqs, mag, 2 * f)
    return h1, h2


# ------------------------------------------------------------------ main
def tabla(cab, filas):
    w = [max(len(str(x)) for x in col) for col in zip(cab, *filas)]
    lin = lambda r: "| " + " | ".join(str(x).ljust(n) for x, n in zip(r, w)) + " |"
    return "\n".join([lin(cab), "|" + "|".join("-" * (n + 2) for n in w) + "|"] + [lin(r) for r in filas])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio", type=Path)
    ap.add_argument("--cuerda", default="E", choices=pipeline.STRING_NAMES)
    ap.add_argument("--traste-inicial", type=int, default=0)
    ap.add_argument("--traste-final", type=int, required=True,
                    help="ultimo traste tocado; fija cuantas notas se esperan")
    ap.add_argument("--salida", type=Path, default=None,
                    help="carpeta de resultados (por defecto mediciones/<nombre del audio>)")
    ap.add_argument("--top-db", type=float, default=35.0, help="umbral de silencio bajo el pico (dB)")
    ap.add_argument("--min-hueco", type=float, default=0.15, help="huecos mas cortos (s) no separan notas")
    ap.add_argument("--min-dur", type=float, default=0.10, help="tramos mas cortos (s) se descartan")
    ap.add_argument("--ataque-db", type=float, default=20.0,
                    help="el corte empieza en el primer cuadro a menos de esto (dB) de su pico")
    ap.add_argument("--min-nivel-db", type=float, default=25.0,
                    help="se descartan tramos con pico mas de esto (dB) bajo la nota mas fuerte")
    ap.add_argument("--tol-cents", type=float, default=40.0, help="tolerancia de f0 frente a la esperada")
    ap.add_argument("--nivel", default="normal", choices=list(pipeline.AUDIT_LEVELS))
    ap.add_argument("--paso", type=float, default=0.05, help="paso de rejilla (s) de la tab de M2")
    ap.add_argument("--sorteos", type=int, default=30, help="copias corrompidas por tipo en M2")
    ap.add_argument("--semilla", type=int, default=0)
    ap.add_argument("--hasta", type=float, default=None,
                    help="ignorar el audio a partir de este segundo (p. ej. notas que no se miden)")
    a = ap.parse_args(argv)

    y, sr = pipeline.load_mono(a.audio)
    if a.hasta is not None:
        y = y[: int(a.hasta * sr)]
    abierta = pipeline.OPEN_MIDI[pipeline.STRING_NAMES.index(a.cuerda)]
    trastes = list(range(a.traste_inicial, a.traste_final + 1))
    esperadas = [abierta + t for t in trastes]

    # 1-3. cortar, etiquetar, verificar
    tramos = cortar(y, sr, a.top_db, a.min_hueco, a.min_dur, a.ataque_db, a.min_nivel_db)
    filas, fallos = [], []
    for i, (s0, s1) in enumerate(tramos):
        hz, voz = f0_medida(y[s0:s1], sr)
        if i < len(esperadas):
            m = esperadas[i]
            c = cents(hz, pipeline.midi_to_hz(m)) if hz else None
            ok = c is not None and abs(c) <= a.tol_cents
            filas.append([i + 1, f"{s0 / sr:.2f}-{s1 / sr:.2f}", trastes[i], nombre(m),
                          f"{hz:.1f}" if hz else "-", f"{c:+.0f}" if c is not None else "-",
                          f"{voz:.2f}", "ok" if ok else "NO CUADRA"])
            if not ok:
                fallos.append(i + 1)
        else:
            filas.append([i + 1, f"{s0 / sr:.2f}-{s1 / sr:.2f}", "-", "(sobra)",
                          f"{hz:.1f}" if hz else "-", "-", f"{voz:.2f}", "SOBRA"])
    cab = ["corte", "tiempo (s)", "traste", "esperada", "f0 medida (Hz)", "cents", "voz", "estado"]
    print(f"\n## Verificacion del etiquetado ({a.audio.name})\n")
    print(tabla(cab, filas))
    if len(tramos) != len(esperadas) or fallos:
        print(f"\nPARADO: cortes={len(tramos)}, esperados={len(esperadas)}; "
              f"cortes que no cuadran: {fallos or 'ninguno'}.")
        print("No se reetiqueta ni se mide. Revisa la toma o los parametros de corte "
              "(--top-db, --min-hueco, --min-dur).")
        return 2

    notas = [(s0 / sr, s1 / sr, m) for (s0, s1), m in zip(tramos, esperadas)]

    # 4. guardar cortes etiquetados
    import soundfile as sf

    out = a.salida or Path(__file__).resolve().parent.parent / "mediciones" / a.audio.stem
    (out / "cortes").mkdir(parents=True, exist_ok=True)
    manif = {"fuente": str(a.audio.resolve()), "sr": sr, "cuerda": a.cuerda, "afinacion": "estandar",
             "parametros_corte": {"top_db": a.top_db, "min_hueco": a.min_hueco, "min_dur": a.min_dur,
                                  "ataque_db": a.ataque_db, "min_nivel_db": a.min_nivel_db,
                                  "hasta_s": a.hasta},
             "notas": []}
    for (s0, s1), t, m, fila in zip(tramos, trastes, esperadas, filas):
        f = f"{a.cuerda}_t{t:02d}_{nombre(m)}.wav"
        sf.write(out / "cortes" / f, y[s0:s1], sr)
        manif["notas"].append({"archivo": f, "traste": t, "midi": m, "inicio_s": round(s0 / sr, 4),
                               "fin_s": round(s1 / sr, 4), "f0_hz": float(fila[4]), "cents": float(fila[5])})
    (out / "manifiesto.json").write_text(json.dumps(manif, indent=2, ensure_ascii=False), encoding="utf-8")

    informe = [f"# Medicion de la auditoria: {a.audio.name}", "",
               f"Cuerda {a.cuerda}, trastes {trastes[0]}-{trastes[-1]}, nivel de auditoria '{a.nivel}'.", "",
               "## Verificacion del etiquetado", "", tabla(cab, filas), ""]

    # 5. M1
    filas1, gana = [], {k: [] for k in ALTERNATIVAS}
    dec = {k: [] for k in ALTERNATIVAS}
    for (s, e, m), t in zip(notas, trastes):
        ev_v = evidencia(y, sr, s, e, m)
        fila = [t, nombre(m), f"{ev_v:.3g}"]
        for k, d in ALTERNATIVAS.items():
            ev_f = evidencia(y, sr, s, e, m + d)
            g = ev_v > ev_f
            gana[k].append(g)
            r = decision_auditoria(y, sr, s, e, m + d, a.nivel)
            dec[k].append(r)
            res = "corrige" if r == m else ("descarta" if r is None else ("deja" if r == m + d else nombre(r)))
            fila += [f"{ev_v / ev_f:.2f}" if ev_f > 0 else "inf", res]
        r_v = decision_auditoria(y, sr, s, e, m, a.nivel)
        fila.append("mantiene" if r_v == m else ("descarta" if r_v is None else f"-> {nombre(r_v)}"))
        filas1.append(fila)
    cab1 = ["traste", "nota", "evid. verdadera"]
    for k in ALTERNATIVAS:
        cab1 += [f"V/F {k}", f"decision {k}"]
    cab1.append("decision verdadera")
    n = len(notas)
    pct = lambda xs: 100.0 * sum(xs) / len(xs)
    resumen1 = []
    for k in ALTERNATIVAS:
        d = ALTERNATIVAS[k]
        corr = sum(r == notas[i][2] for i, r in enumerate(dec[k]))
        resumen1.append([k, f"{pct(gana[k]):.0f}% ({sum(gana[k])}/{n})", f"{corr}/{n}",
                         f"{sum(r is None for r in dec[k])}/{n}",
                         f"{sum(r == notas[i][2] + d for i, r in enumerate(dec[k]))}/{n}"])
    todas = [all(gana[k][i] for k in ALTERNATIVAS) for i in range(n)]
    s1 = ["## M1. Evidencia de la auditoria: verdadera frente a falsas", "",
          "Evidencia = pico espectral en la fundamental / tamano del trozo (lo que audit_notes usa).",
          "V/F > 1: la verdadera gana. 'decision' = salida real de audit_notes si recibe la altura falsa.", "",
          tabla(cab1, filas1), "",
          tabla(["falsa", "verdadera gana (evidencia)", "audit corrige", "audit descarta", "audit deja la falsa"],
                resumen1), "",
          f"Verdadera gana a las 4 falsas a la vez: {pct(todas):.0f}% ({sum(todas)}/{n}).", ""]

    # M2
    ref = selfimprove.reference_features(y, sr)
    tab_ok = tab_desde_notas(notas, a.paso)
    p_ok, parts_ok = selfimprove.score_result(tab_ok, y, sr, ref=ref)
    rng = random.Random(a.semilla)
    filas2 = []
    for tipo in ("semitono", "octava"):
        seps, partes = [], []
        for _ in range(a.sorteos):
            cor, idx = corromper(notas, 0.10, tipo, rng)
            p, parts = selfimprove.score_result(tab_desde_notas(cor, a.paso), y, sr, ref=ref)
            seps.append(p_ok - p)
            partes.append({k: parts_ok[k] - parts[k] for k in parts})
        seps = np.array(seps)
        n_mov = max(1, int(round(0.10 * n)))
        filas2.append([tipo, n_mov, f"{p_ok:.4f}", f"{p_ok - seps.mean():.4f}", f"{seps.mean():+.4f}",
                       f"{seps.min():+.4f}", f"{seps.max():+.4f}", f"{100 * np.mean(seps > 0):.0f}%",
                       ", ".join(f"{k} {np.mean([q[k] for q in partes]):+.4f}" for k in parts_ok)])
    s2 = ["## M2. Puntaje de auto-mejora: correcta frente a corrompidas", "",
          f"{a.sorteos} sorteos por tipo, semilla {a.semilla}, rejilla de {a.paso} s. "
          f"Separacion = puntaje correcta - puntaje corrompida (>0: la correcta gana).", "",
          tabla(["corrupcion", "notas movidas", "correcta", "corrompida (media)", "separacion media",
                 "sep. min", "sep. max", "correcta gana", "separacion por parte (media)"], filas2),
          "", f"Desglose de la correcta: {parts_ok}", ""]

    # M3
    filas3 = []
    for (s, e, m), t in zip(notas, trastes):
        h1, h2 = relacion_h1_h2(y, sr, s, e, m)
        db = 20 * np.log10(h1 / h2) if h1 > 0 and h2 > 0 else float("nan")
        filas3.append([t, nombre(m), f"{pipeline.midi_to_hz(m):.1f}", f"{h1:.3g}", f"{h2:.3g}",
                       f"{(h1 / h2) ** 2:.2f}" if h2 > 0 else "inf", f"{db:+.1f}",
                       "f0 domina" if h1 > h2 else "2o armonico domina"])
    s3 = ["## M3. Fundamental frente a segundo armonico", "",
          "Picos con la misma ventana que la auditoria (primeros 0.4 s del corte). "
          "Energia = magnitud al cuadrado.", "",
          tabla(["traste", "nota", "f0 (Hz)", "pico f0", "pico 2f0", "energia f0/2f0", "dB", "domina"], filas3), ""]

    informe += s1 + s2 + s3
    texto = "\n".join(informe)
    (out / "informe.md").write_text(texto, encoding="utf-8")
    print("\n" + "\n".join(s1 + s2 + s3))
    print(f"\nCortes e informe en: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
