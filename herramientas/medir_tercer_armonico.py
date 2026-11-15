"""Hipotesis del tercer armonico: medir si distingue una nota grave de su octava de arriba.

Fuera del flujo de la app; no modifica la auditoria. Usa los cortes etiquetados por
medir_auditoria.py (mediciones/<cuerda>/manifiesto.json) y las funciones del pipeline
(_segment, _spectrum, _band, midi_to_hz), con la misma ventana que audit_notes.

Rasgo, para un corte y una altura propuesta p:
    R(corte, p) = 20*log10( pico en 1.5*f(p) / pico en f(p) )   [dB]
Si la nota real es p-12 (grave), 1.5*f(p) = 3*f(p-12) es su tercer armonico: R alto.
Si la nota real es p, 1.5*f(p) no es armonico suyo: R bajo.

Pares: todo par de cortes (grave G con midi m, aguda A con midi m+12), en cualquier cuerda.
Para cada par se mide R(G, m+12) y R(A, m+12); el par "separa" si R(G) > R(A).

Uso:  python herramientas/medir_tercer_armonico.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent / "mediciones"
CUERDAS = ["E", "A", "D", "G"]
# trastes donde la auditoria actual dejo pasar la octava arriba (medicion anterior)
FALLO = {"E": range(0, 9), "A": range(0, 8), "D": range(0, 10), "G": range(0, 6)}


def cargar():
    cortes = []
    for c in CUERDAS:
        man = json.loads((RAIZ / c / "manifiesto.json").read_text(encoding="utf-8"))
        for n in man["notas"]:
            y, sr = sf.read(RAIZ / c / "cortes" / n["archivo"], dtype="float32")
            assert sr == 22050, sr
            cortes.append({"cuerda": c, "traste": n["traste"], "midi": n["midi"], "y": y, "sr": sr})
    return cortes


def espectro(c):
    seg = pipeline._segment(c["y"], c["sr"], 0.0, len(c["y"]) / c["sr"])
    return pipeline._spectrum(seg, c["sr"])


def R(c, p):
    freqs, mag = c["spec"]
    f = pipeline.midi_to_hz(p)
    return 20 * np.log10(pipeline._band(freqs, mag, 1.5 * f) / pipeline._band(freqs, mag, f))


def vf_auditoria(c, p):
    """Lo que mira la auditoria hoy: pico en f(p)/2 frente a f(p). Corrige si > 1.5."""
    freqs, mag = c["spec"]
    f = pipeline.midi_to_hz(p)
    return pipeline._band(freqs, mag, f / 2) / pipeline._band(freqs, mag, f)


def nombre(c):
    return f"{c['cuerda']}{c['traste']}"


def mejor_umbral(pos, neg):
    """Umbral T (pos > T, neg <= T) con mayor exactitud equilibrada."""
    vals = np.sort(np.concatenate([pos, neg]))
    cands = np.concatenate([[vals[0] - 1], (vals[:-1] + vals[1:]) / 2, [vals[-1] + 1]])
    best = None
    for t in cands:
        tp, tn = np.mean(pos > t), np.mean(neg <= t)
        bal = (tp + tn) / 2
        if best is None or bal > best[0]:
            best = (bal, t, tp, tn)
    return best


def main():
    cortes = cargar()
    for c in cortes:
        c["spec"] = espectro(c)
    por_midi = {}
    for c in cortes:
        por_midi.setdefault(c["midi"], []).append(c)

    pares = [(g, a) for g in cortes for a in por_midi.get(g["midi"] + 12, [])]
    misma = sum(g["cuerda"] == a["cuerda"] for g, a in pares)
    print(f"Cortes: {len(cortes)}. Pares nota/octava: {len(pares)} "
          f"({misma} en la misma cuerda, {len(pares) - misma} entre cuerdas)\n")

    filas = []
    for g, a in pares:
        p = g["midi"] + 12
        rg, ra = R(g, p), R(a, p)
        filas.append((g, a, rg, ra, rg > ra))
    sep = np.mean([f[4] for f in filas])
    print(f"Pares en que R(grave) > R(aguda): {100 * sep:.1f}% ({sum(f[4] for f in filas)}/{len(filas)})")
    mis = [f for f in filas if f[0]["cuerda"] == f[1]["cuerda"]]
    print(f"  misma cuerda: {100 * np.mean([f[4] for f in mis]):.1f}% ({sum(f[4] for f in mis)}/{len(mis)})")
    otr = [f for f in filas if f[0]["cuerda"] != f[1]["cuerda"]]
    print(f"  entre cuerdas: {100 * np.mean([f[4] for f in otr]):.1f}% ({sum(f[4] for f in otr)}/{len(otr)})")

    # umbral por nota: positivos = graves propuestas una octava arriba; negativos = agudas en su altura
    graves = {id(g): g for g, _a, *_r in filas}
    agudas = {id(a): a for _g, a, *_r in filas}
    pos = np.array([R(g, g["midi"] + 12) for g in graves.values()])
    neg = np.array([R(a, a["midi"]) for a in agudas.values()])
    bal, t, tp, tn = mejor_umbral(pos, neg)
    print(f"\nPor nota ({len(pos)} graves propuestas +8va, {len(neg)} agudas en su altura):")
    print(f"  R graves:  min {pos.min():+.1f}, mediana {np.median(pos):+.1f}, max {pos.max():+.1f} dB")
    print(f"  R agudas:  min {neg.min():+.1f}, mediana {np.median(neg):+.1f}, max {neg.max():+.1f} dB")
    print(f"  separacion perfecta: {'si' if pos.min() > neg.max() else 'no'} "
          f"(min graves {pos.min():+.1f} vs max agudas {neg.max():+.1f})")
    print(f"  mejor umbral T = {t:+.1f} dB: graves detectadas {100 * tp:.0f}%, agudas respetadas "
          f"{100 * tn:.0f}%, exactitud equilibrada {100 * bal:.0f}%")
    malas_g = sorted((nombre(g), round(R(g, g['midi'] + 12), 1)) for g in graves.values()
                     if R(g, g["midi"] + 12) <= t)
    malas_a = sorted((nombre(a), round(R(a, a['midi']), 1)) for a in agudas.values() if R(a, a["midi"]) > t)
    print(f"  graves no detectadas con T: {malas_g}")
    print(f"  agudas que T bajaria por error: {malas_a}")

    print("\n## Detalle: trastes donde fallo la auditoria actual\n")
    print("| corte | nota | R grave (dB) | pares | separa en | R > T | V/F auditoria hoy | auditoria hoy |")
    print("|---|---|---|---|---|---|---|---|")
    tot = [0, 0, 0]
    for c in CUERDAS:
        for g in [x for x in cortes if x["cuerda"] == c and x["traste"] in FALLO[c]]:
            mios = [f for f in filas if f[0] is g]
            if not mios:
                continue
            rg = R(g, g["midi"] + 12)
            vf = vf_auditoria(g, g["midi"] + 12)
            gana = sum(f[4] for f in mios)
            tot[0] += 1
            tot[1] += rg > t
            tot[2] += vf > pipeline.AUDIT_LEVELS["normal"]["oct"]
            import librosa
            print(f"| {nombre(g)} | {librosa.midi_to_note(g['midi'], unicode=False)} | {rg:+.1f} | {len(mios)} | "
                  f"{gana}/{len(mios)} | {'si' if rg > t else 'NO'} | {vf:.2f} | "
                  f"{'corrige' if vf > 1.5 else 'deja'} |")
    print(f"\nEn esos trastes: {tot[0]} graves con par; R > T en {tot[1]}; la regla actual corrige {tot[2]}.")

    print("\n## Todos los pares\n")
    print("| grave | aguda | R grave | R aguda | separa |")
    print("|---|---|---|---|---|")
    for g, a, rg, ra, s in filas:
        print(f"| {nombre(g)} | {nombre(a)} | {rg:+.1f} | {ra:+.1f} | {'si' if s else 'NO'} |")


if __name__ == "__main__":
    main()
