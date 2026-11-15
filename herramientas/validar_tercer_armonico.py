"""Validacion dejando una cuerda fuera de la regla del tercer armonico.

Mismo rasgo y mismos conjuntos que medir_tercer_armonico.py:
  graves  = cortes de midi m con algun corte de m+12 grabado; se evalua R(corte, m+12)
  agudas  = cortes de midi m con algun corte de m-12 grabado; se evalua R(corte, m)
El umbral se elige solo con las otras tres cuerdas y se evalua en la que queda fuera.
Margen: distancia en dB al umbral de la nota de la cuerda de prueba mas cercana a el
(positivo = queda del lado correcto).

Uso:  .venv\\Scripts\\python.exe herramientas/validar_tercer_armonico.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from medir_tercer_armonico import CUERDAS, R, cargar, espectro, mejor_umbral  # noqa: E402


def main():
    cortes = cargar()
    midis = {c["midi"] for c in cortes}
    for c in cortes:
        c["spec"] = espectro(c)
    graves = [(c, R(c, c["midi"] + 12)) for c in cortes if c["midi"] + 12 in midis]
    agudas = [(c, R(c, c["midi"])) for c in cortes if c["midi"] - 12 in midis]
    print(f"graves: {len(graves)}, agudas: {len(agudas)}\n")
    print("| fuera | T elegido (dB) | graves detectadas | agudas respetadas | margen grave mas cercana | "
          "margen aguda mas cercana |")
    print("|---|---|---|---|---|---|")
    todo_ok = True
    for fuera in CUERDAS:
        pos = np.array([r for c, r in graves if c["cuerda"] != fuera])
        neg = np.array([r for c, r in agudas if c["cuerda"] != fuera])
        _bal, t, _tp, _tn = mejor_umbral(pos, neg)
        tp = [r for c, r in graves if c["cuerda"] == fuera]
        tn = [r for c, r in agudas if c["cuerda"] == fuera]
        det = sum(r > t for r in tp)
        res = sum(r <= t for r in tn)
        mg = min(r - t for r in tp) if tp else float("nan")
        ma = min(t - r for r in tn) if tn else float("nan")
        cg = min(((c, r) for c, r in graves if c["cuerda"] == fuera), key=lambda x: x[1])[0] if tp else None
        ca = max(((c, r) for c, r in agudas if c["cuerda"] == fuera), key=lambda x: x[1])[0] if tn else None
        print(f"| {fuera} | {t:+.1f} | {det}/{len(tp)} ({100 * det / len(tp):.0f}%) | "
              f"{res}/{len(tn)} ({100 * res / len(tn):.0f}%) | {mg:+.1f} ({cg['cuerda']}{cg['traste']}) | "
              f"{ma:+.1f} ({ca['cuerda']}{ca['traste']}) |")
        todo_ok &= det == len(tp) and res == len(tn)
    print(f"\nSepara en todas las rotaciones: {'si' if todo_ok else 'NO'}")
    return 0 if todo_ok else 1


if __name__ == "__main__":
    sys.exit(main())
