"""Tab conocida -> audio sintetico -> el puntaje debe premiar la tab correcta y castigar la rota.

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import copy
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402
import selfimprove as si  # noqa: E402

STEP = 0.125  # 120 BPM, semicorchea


def make_result(frets):
    """frets: lista de (hueco, cuerda, traste)."""
    n_meas = max(k for k, *_ in frets) // pipeline.SLOTS + 1
    measures = [[None] * pipeline.SLOTS for _ in range(n_meas)]
    times = [[None] * pipeline.SLOTS for _ in range(n_meas)]
    for k, s, f in frets:
        measures[k // 16][k % 16] = [s, f]
        times[k // 16][k % 16] = [k * STEP, k * STEP + 2 * STEP]
    return {"measures": measures, "times": times, "t0": 0.0, "step": STEP, "extras": None}


NOTES = [(0, 0, 3), (2, 1, 0), (4, 1, 2), (6, 2, 0), (8, 0, 5), (10, 1, 3), (12, 2, 2), (14, 1, 0),
         (16, 0, 3), (18, 0, 3), (20, 1, 2), (22, 2, 0), (24, 0, 5), (26, 1, 3), (28, 2, 2), (30, 1, 0)]


def test_synth_has_energy_and_length():
    res = make_result(NOTES)
    y = si.synth_tab(res, int(4.5 * si.SR))
    assert y.shape[0] == int(4.5 * si.SR)
    assert float(np.max(np.abs(y))) > 0.5


def test_identical_tab_scores_high():
    res = make_result(NOTES)
    y = si.synth_tab(res, int(4.5 * si.SR))
    total, parts = si.score_result(res, y)
    assert total > 0.85, parts


def test_wrong_octave_scores_lower():
    res = make_result(NOTES)
    y = si.synth_tab(res, int(4.5 * si.SR))
    bad = copy.deepcopy(res)
    for row in bad["measures"]:
        for i, n in enumerate(row):
            if n:
                row[i] = [min(3, n[0] + 1), n[1] + 7]        # sube una quinta: otras alturas
    good_score, _ = si.score_result(res, y)
    bad_score, _ = si.score_result(bad, y)
    assert bad_score < good_score - 0.1


def test_wrong_rhythm_scores_lower():
    res = make_result(NOTES)
    y = si.synth_tab(res, int(4.5 * si.SR))
    bad = copy.deepcopy(res)
    bad["step"] = STEP * 2                                    # doble de lento: ritmo desalineado
    good_score, _ = si.score_result(res, y)
    bad_score, _ = si.score_result(bad, y)
    assert bad_score < good_score - 0.1


def test_prior_params_defaults_without_history():
    assert si.prior_params(history=[]) == si.BASE_PARAMS


def test_prior_params_follow_best_runs():
    hist = [{"params": {"clean": "suave", "min_amp": 0.15, "legato_ratio": 1.5, "min_len": 0.08}, "score": 0.9}] * 4 + \
           [{"params": {"clean": "agresiva", "min_amp": 0.4, "legato_ratio": 1.15, "min_len": 0.0}, "score": 0.3}] * 2
    p = si.prior_params(history=hist)
    assert p["clean"] == "suave" and p["min_amp"] == 0.15


def test_prior_params_one_vote_per_song():
    """El puntaje no se compara entre canciones: una cancion facil repetida no debe dominar.
    Cada cancion aporta solo su mejor intento."""
    facil = [{"title": "facil", "params": {"clean": "agresiva", "min_amp": 0.4, "legato_ratio": 1.15,
                                           "min_len": 0.0}, "score": 0.9 + i / 100} for i in range(3)]
    otras = [{"title": t, "params": {"clean": "suave", "min_amp": 0.15, "legato_ratio": 1.5,
                                     "min_len": 0.08}, "score": 0.6} for t in ("a", "b", "c")]
    p = si.prior_params(history=facil + otras)
    assert p["clean"] == "suave" and p["min_amp"] == 0.15


def test_consensus_keeps_only_notes_with_two_votes():
    r1 = [(0.0, 0.3, 40, 0.9), (1.0, 1.3, 43, 0.9), (2.0, 2.2, 47, 0.8)]
    r2 = [(0.03, 0.3, 40, 0.8), (1.02, 1.3, 43, 0.9), (2.5, 2.6, 50, 0.7)]
    r3 = [(0.05, 0.3, 40, 0.9), (1.5, 1.7, 44, 0.5)]
    out, st = pipeline.consensus_notes([r1, r2, r3])
    assert [n[2] for n in out] == [40, 43]
    assert st["candidatas"] == 5 and st["aceptadas"] == 2
