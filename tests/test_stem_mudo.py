"""Evaluador a ciegas: las `faltan` que caen donde el stem calla se cuentan aparte (stem_mudo).

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "herramientas"))

from evaluar_a_ciegas import faltan_stem_mudo  # noqa: E402

SR = 22050
P = 0.25  # s por corchea
T = 0.0


def stem(segundos_sonando, segundos_callado):
    """Seno de 55 Hz y luego silencio (con un ruido muy bajo, como un stem real)."""
    t = np.arange(int(segundos_sonando * SR)) / SR
    son = 0.5 * np.sin(2 * np.pi * 55 * t)
    rng = np.random.default_rng(0)
    calla = 1e-4 * rng.standard_normal(int(segundos_callado * SR))
    return np.concatenate([son, calla]).astype(np.float32)


def falta(segundo):
    """Entrada de faltan_lista (compas, corchea en el compas, midi) que cae en `segundo`."""
    pos = (segundo - T) / P
    return (int(pos // 8) + 1, pos % 8, 33)


def test_cuenta_solo_las_que_caen_donde_el_stem_calla():
    y = stem(20, 10)
    lista = [falta(1), falta(5.5), falta(19), falta(22), falta(27.5)]
    assert faltan_stem_mudo(lista, y, SR, T, P) == 2


def test_stem_que_suena_entero_no_tiene_mudas():
    y = stem(30, 0)
    assert faltan_stem_mudo([falta(s) for s in (1, 10, 20, 29)], y, SR, T, P) == 0


def test_sin_faltan_da_cero():
    assert faltan_stem_mudo([], stem(5, 5), SR, T, P) == 0
