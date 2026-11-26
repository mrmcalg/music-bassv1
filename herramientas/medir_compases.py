"""Mide donde pone la app sus barras de compas frente a las de la tab oficial alineada (solo mide).

    .venv\\Scripts\\python.exe herramientas/medir_compases.py <resultado> <calidad.json> [--todas]

<resultado>: project.json de la app (usa "result") o la salida de evaluar_a_ciegas.py (usa "tab"): t0
    (instante del hueco 0), step (s por semicorchea) y measures (compases de pipeline.SLOTS huecos).
    Con "barras" (tempo por tramos), las barras de la app son esas.
<calidad.json>: de construir_dataset.py; "compases" trae el instante de cada barra de la tab segun la
    alineacion por secciones. Por defecto solo las secciones que entran (--todas: todas las colocadas).

Metricas:
- tempo: negra de la app (4 * step) / negra de la tab (mediana entre barras seguidas). 1 = igual;
  0.5 = la app va al doble; 2 = a la mitad.
- largo de compas: compas de la app (SLOTS * step) / compas de la tab. 1 = mismo largo.
- barras de la tab con una barra de la app a <= TOL (aciertos de barra, "recall") y barras de la app
  con una de la tab a <= TOL ("precision"), solo dentro de los tramos medidos.
- compases exactos: compases de la tab cuyas dos barras tienen barra de la app y ninguna barra de la
  app en medio.
- rejilla de corcheas: corcheas de la tab con un hueco par de la app (t0 + 2k*step) a <= TOL: dice si
  el pulso va bien aunque las barras caigan en otro sitio.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

TOL = 0.07


def cerca(a, b, tol=TOL):
    """Para cada instante de a: hay alguno de b a <= tol."""
    b = np.sort(np.asarray(b))
    if not len(b):
        return np.zeros(len(a), dtype=bool)
    i = np.searchsorted(b, a)
    d = np.minimum(np.abs(b[np.minimum(i, len(b) - 1)] - a), np.abs(a - b[np.maximum(i - 1, 0)]))
    return d <= tol


def medir(res, comp):
    t0, step, n = res["t0"], res["step"], len(res["measures"])
    if res.get("barras"):                     # tempo por tramos: instante real de cada barra
        app = np.asarray(res["barras"], dtype=float)
    else:
        app = t0 + np.arange(n + 1) * pipeline.SLOTS * step
    tab = sorted(comp, key=lambda c: c["compas"])
    t_tab = np.array([c["t"] for c in tab])
    # negra de la tab: barras seguidas (compases seguidos de la tab)
    neg = [(b["t"] - a["t"]) / (a["largo"] / 2) for a, b in zip(tab, tab[1:]) if b["compas"] == a["compas"] + 1]
    negra_tab = float(np.median(neg)) if neg else None
    largo_tab = float(np.median([c["largo"] for c in tab])) * negra_tab / 2 if neg else None
    # tramos medidos: entre la primera y la ultima barra de cada bloque de compases seguidos
    tramos, ini = [], 0
    for k in range(1, len(tab) + 1):
        if k == len(tab) or tab[k]["compas"] != tab[k - 1]["compas"] + 1:
            tramos.append((tab[ini]["t"], tab[k - 1]["t"] + (tab[k - 1]["largo"] / 2) * (negra_tab or 0)))
            ini = k
    dentro = np.array([any(a - TOL <= x <= b + TOL for a, b in tramos) for x in app])
    rec = cerca(t_tab, app)
    prec = cerca(app[dentro], t_tab)
    exactos = 0
    for a, b in zip(tab, tab[1:]):
        if b["compas"] != a["compas"] + 1:
            continue
        ok_bordes = cerca(np.array([a["t"], b["t"]]), app).all()
        medio = ((app > a["t"] + TOL) & (app < b["t"] - TOL)).any()
        exactos += ok_bordes and not medio
    pares = sum(1 for a, b in zip(tab, tab[1:]) if b["compas"] == a["compas"] + 1)
    corcheas = np.concatenate([a["t"] + np.arange(int(round(a["largo"]))) * (b["t"] - a["t"]) / a["largo"]
                               for a, b in zip(tab, tab[1:]) if b["compas"] == a["compas"] + 1]) if pares else []
    rej = np.array([pipeline.grid_time(2 * k, t0, step, res.get("barras"))
                    for k in range(int((max(t_tab) - t0) / (2 * step)) + 2)])
    return dict(
        compases_tab=len(tab), bpm_app=round(60 / (4 * step), 2),
        bpm_tab=round(60 / negra_tab, 2) if negra_tab else None,
        tempo=round(4 * step / negra_tab, 3) if negra_tab else None,
        largo_compas=round(pipeline.SLOTS * step / largo_tab, 3) if largo_tab else None,
        barras_tab_con_app_pct=round(100 * rec.mean(), 1),
        barras_app_con_tab_pct=round(100 * prec.mean(), 1) if len(prec) else None,
        compases_exactos_pct=round(100 * exactos / pares, 1) if pares else None,
        corcheas_en_rejilla_pct=round(100 * cerca(np.asarray(corcheas), rej).mean(), 1) if pares else None,
    )


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    res = d.get("result") or d.get("tab")
    q = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    comp = [c for c in q["compases"] if "--todas" in sys.argv or (c["entra"] and c["fiable"])]
    print(json.dumps(medir(res, comp), ensure_ascii=False))


if __name__ == "__main__":
    main()
