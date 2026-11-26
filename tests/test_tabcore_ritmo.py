"""El ritmo que dibuja la web (static/tabcore.js) es el mismo que el del PDF (pipeline.py):
buildRhythm, splitFigures, rhythmFigures y beamGroups dan lo mismo que sus pares en Python.
Necesita node en el PATH; si no esta, se salta.

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

import pipeline  # noqa: E402

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node no esta en el PATH")

E, A, D, G = 0, 1, 2, 3
T0, STEP = 0.5, 0.1


def js(expr, data):
    """Evalua `expr` con TabCore cargado y `data` como variable; devuelve el JSON del resultado."""
    prog = ("const fs = require('fs');"
            "const window = { matchMedia: () => ({ matches: false }) };"
            f"const TabCore = new Function('window', fs.readFileSync({json.dumps(str(RAIZ / 'static' / 'tabcore.js'))}, 'utf8') + '; return TabCore;')(window);"
            f"const data = {json.dumps(data)};"
            f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run([NODE, "-e", prog], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def tab():
    medidas = [[None] * 16 for _ in range(3)]
    tiempos = [[None] * 16 for _ in range(3)]
    notas = {(0, 0): ([A, 3], 1.6), (0, 2): ([A, 3], 2.3), (0, 4): ([D, 10], 2.9), (0, 7): ([D, 12], 0.4),
             (0, 12): ([E, 5], 7.7), (1, 4): ([A, 3], 1.2), (1, 5): ([A, 5], 0.8), (1, 6): ([A, 7], 1.1),
             (1, 7): ([A, 5], 5.6)}
    for (m, k), (n, dur) in notas.items():
        medidas[m][k] = n
        ini = T0 + (m * 16 + k) * STEP
        tiempos[m][k] = [ini, ini + dur * STEP]
    medidas[1][13] = [G, 2]                                # nota editada a mano: sin tiempo real
    return {"measures": medidas, "times": tiempos, "t0": T0, "step": STEP}


def test_build_rhythm_igual_que_python():
    d = tab()
    esperado = pipeline.rhythm_from_tab(d["measures"], d["times"], d["t0"], d["step"])
    assert js("TabCore.buildRhythm(data)", d) == esperado


def test_sin_tiempos_igual_que_python():
    d = tab()
    esperado = pipeline.rhythm_from_tab(d["measures"], None, None, None)
    assert js("TabCore.buildRhythm({measures: data.measures})", d) == esperado


def test_split_figures_igual_que_python():
    casos = [[i, n] for i in range(16) for n in range(1, 17 - i)]
    got = js("data.map(([i, n]) => TabCore.splitFigures(i, n))", casos)
    assert got == [pipeline.split_figures(i, n) for i, n in casos]


def test_figuras_y_barras_igual_que_python():
    d = tab()
    ritmo = pipeline.rhythm_from_tab(d["measures"], d["times"], d["t0"], d["step"])
    figs = [pipeline.rhythm_figures(ev) for ev in ritmo]
    got = js("TabCore.buildRhythm(data).map((ev) => { const f = TabCore.rhythmFigures(ev); "
             "return { figs: f, beams: TabCore.beamGroups(f) }; })", d)
    assert [g["figs"] for g in got] == figs
    assert [g["beams"] for g in got] == [pipeline.beam_groups(f) for f in figs]


def tab_con_barras():
    """La misma tab con tempo por tramos: el compas 1 dura 1.8 s y el 2, 1.4 s (la media sigue en STEP)."""
    d = tab()
    barras = [T0, T0 + 1.8, T0 + 3.2, T0 + 4.8]
    for m in range(3):
        for k in range(16):
            if d["times"][m][k]:
                ini = barras[m] + k / 16 * (barras[m + 1] - barras[m])
                dur = d["times"][m][k][1] - d["times"][m][k][0]
                d["times"][m][k] = [ini, ini + dur * (barras[m + 1] - barras[m]) / 1.6]
    d["barras"] = barras
    return d


def test_build_rhythm_con_barras_igual_que_python():
    d = tab_con_barras()
    esperado = pipeline.rhythm_from_tab(d["measures"], d["times"], d["t0"], d["step"], d["barras"])
    assert js("TabCore.buildRhythm(data)", d) == esperado
    # sin barras, la rejilla fija lee mal las duraciones del compas rapido
    assert pipeline.rhythm_from_tab(d["measures"], d["times"], d["t0"], d["step"]) != esperado


def test_grid_pos_y_time_igual_que_python():
    d = tab_con_barras()
    ts = [0.2, 0.5, 1.0, 2.3, 3.2, 4.0, 4.8, 6.0]
    hs = [-3, 0, 5.5, 16, 23, 40, 48, 60]
    got = js("[data.ts.map((t) => TabCore.gridPos(data, t)), data.hs.map((h) => TabCore.gridTime(data, h))]",
             dict(d, ts=ts, hs=hs))
    py_pos = [pipeline.grid_pos(t, d["t0"], d["step"], d["barras"]) for t in ts]
    py_time = [pipeline.grid_time(h, d["t0"], d["step"], d["barras"]) for h in hs]
    assert got[0] == pytest.approx(py_pos) and got[1] == pytest.approx(py_time)
    assert all(abs(pipeline.grid_time(pipeline.grid_pos(t, d["t0"], d["step"], d["barras"]), d["t0"], d["step"],
                                      d["barras"]) - t) < 1e-9 for t in ts)
