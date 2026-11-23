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
