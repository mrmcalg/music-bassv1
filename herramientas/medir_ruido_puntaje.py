"""Ruido del puntaje de auto-mejora frente al coste de un error de octava.

Fuera del flujo de la app. No modifica pipeline ni selfimprove: los importa y los usa
tal cual. Solo dentro de este proceso se anula selfimprove.save_learned, para no
escribir en learned_params.json y para que las dos ejecuciones partan del mismo historial.

Uso (desde la carpeta del proyecto):
    python herramientas/medir_ruido_puntaje.py "projects/La Pesca (Bajo)/stems/bass.mp3"

Mide:
  1. Si Basic Pitch da las mismas notas crudas dos veces seguidas.
  2. Los puntajes de todos los intentos de selfimprove.improve (min, max, desviacion,
     distancia del ganador al segundo) y si dos ejecuciones identicas coinciden.
  3. Sobre la tab ganadora: copias con ~10 % de notas movidas una octava y su bajada
     de puntaje, comparada con la distancia entre intentos.
"""
import argparse
import copy
import logging
import random
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
import selfimprove  # noqa: E402
from medir_auditoria import celda  # noqa: E402

INTENTO = re.compile(r"Auto-mejora intento (\d+): (.*) -> ([0-9.]+)")


class Captura(logging.Handler):
    def __init__(self):
        super().__init__(logging.INFO)
        self.intentos = []

    def emit(self, record):
        m = INTENTO.match(record.getMessage())
        if m:
            self.intentos.append((int(m.group(1)), m.group(2), float(m.group(3))))


def correr_improve(bass, raw, y, sr):
    cap = Captura()
    log = logging.getLogger("basstab")
    log.setLevel(logging.INFO)
    log.addHandler(cap)
    try:
        res, info = selfimprove.improve(bass, raw, y, sr)
    finally:
        log.removeHandler(cap)
    return res, info, cap.intentos


def corromper_octava(res, frac, rng):
    """Copia de la tab con round(frac*N) notas de `measures` movidas +-12."""
    celdas = [(m, k) for m, row in enumerate(res["measures"]) for k, c in enumerate(row) if c]
    n = max(1, int(round(frac * len(celdas))))
    out = copy.deepcopy(res)
    movidas = 0
    for m, k in rng.sample(celdas, len(celdas)):
        if movidas == n:
            break
        s, f = out["measures"][m][k]
        midi = pipeline.OPEN_MIDI[s] + f
        d = rng.choice((-12, 12))
        nueva = celda(midi + d) or celda(midi - d)
        if nueva is None:
            continue
        out["measures"][m][k] = nueva
        movidas += 1
    return out, movidas, len(celdas)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio", type=Path, help="stem de bajo (mp3 o wav)")
    ap.add_argument("--sorteos", type=int, default=30)
    ap.add_argument("--semilla", type=int, default=0)
    a = ap.parse_args(argv)

    selfimprove.save_learned = lambda *_a, **_k: None      # solo en este proceso
    work = Path(tempfile.mkdtemp(prefix="ruido_"))
    bass = pipeline.prepare_isolated_bass(a.audio, work)

    raw1 = pipeline.detect_notes(bass)
    raw2 = pipeline.detect_notes(bass)
    print(f"Basic Pitch: {len(raw1)} y {len(raw2)} notas crudas; identicas: {raw1 == raw2}")

    y, sr = pipeline.load_mono(bass)
    res1, info1, it1 = correr_improve(bass, raw1, y, sr)
    res2, info2, it2 = correr_improve(bass, raw1, y, sr)
    p1 = [p for *_x, p in it1]
    p2 = [p for *_x, p in it2]
    print(f"\nIntentos ejecucion 1 ({len(p1)}):")
    for n, params, p in it1:
        print(f"  {n:2d} {p:.4f} {params}")
    print(f"Ejecucion 2 identica a la 1 (puntaje por intento): {p1 == p2}")
    if p1 != p2:
        print("  diferencias:", [(i + 1, x, z) for i, (x, z) in enumerate(zip(p1, p2)) if x != z])
    print(f"Ganador: {info1['score']} (ejecucion 2: {info2['score']}), params {info1['params']}")

    arr = np.array(p1)
    orden = sorted(set(p1), reverse=True)
    gap = orden[0] - orden[1] if len(orden) > 1 else float("nan")
    print(f"\nPuntaje entre intentos: min {arr.min():.4f}, max {arr.max():.4f}, "
          f"rango {arr.max() - arr.min():.4f}, desviacion tipica {arr.std(ddof=1):.4f}")
    print(f"Distancia ganador - segundo mejor puntaje distinto: {gap:.4f}")
    difs = np.abs(np.diff(arr))
    print(f"Diferencia entre intentos consecutivos: mediana {np.median(difs):.4f}, max {difs.max():.4f}")

    ref = selfimprove.reference_features(y, sr)
    base, _parts = selfimprove.score_result(res1, y, sr, ref=ref)
    print(f"\nTab ganadora re-puntuada: {base} (improve dijo {info1['score']})")
    rng = random.Random(a.semilla)
    bajadas, movs = [], []
    for _ in range(a.sorteos):
        cor, movidas, total = corromper_octava(res1, 0.10, rng)
        p, _ = selfimprove.score_result(cor, y, sr, ref=ref)
        bajadas.append(base - p)
        movs.append(movidas)
    b = np.array(bajadas)
    print(f"Octava en {movs[0]} de {total} notas ({100 * movs[0] / total:.1f} %), {a.sorteos} sorteos:")
    print(f"  bajada media {b.mean():.4f}, min {b.min():.4f}, max {b.max():.4f}, desv {b.std(ddof=1):.4f}")
    print(f"  bajada media / desviacion entre intentos: {b.mean() / arr.std(ddof=1):.2f}")
    print(f"  bajada media / distancia ganador-segundo: {b.mean() / gap:.2f}")
    print(f"  sorteos con bajada > distancia ganador-segundo: {int((b > gap).sum())}/{a.sorteos}")
    dentro = [(n, p) for n, _pr, p in it1 if p != orden[0] and orden[0] - p < b.mean()]
    print(f"  intentos a menos de una bajada media del ganador: {len(dentro)} {dentro}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
