"""Tempo de la rejilla afinado con los ataques detectados (sin referencia).

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

SR = 22050


def ataques(bpm, n=600, dur=200.0, offset=0.3, jitter=0.01, seed=0):
    """n ataques en huecos de semicorchea al azar de una rejilla a bpm, con algo de imprecision."""
    rng = np.random.default_rng(seed)
    step = 60.0 / bpm / 4
    huecos = np.sort(rng.choice(int(dur / step), size=n, replace=False))
    return offset + huecos * step + rng.uniform(-jitter, jitter, size=n)


def test_refine_tempo_corrects_small_error():
    """beat_track se equivoca un 1 %: el afinado vuelve al tempo de la rejilla real."""
    bpm, _fase = pipeline.refine_tempo(ataques(160.0), 161.5)
    assert abs(bpm - 160.0) < 0.05


def test_refine_tempo_keeps_a_correct_estimate():
    bpm, _fase = pipeline.refine_tempo(ataques(97.3, seed=1), 97.3)
    assert abs(bpm - 97.3) < 0.05


def test_refine_tempo_phase_is_on_the_grid():
    """La fase devuelta cae en una linea de la rejilla real (modulo una semicorchea)."""
    bpm, fase = pipeline.refine_tempo(ataques(160.0, offset=0.3), 161.5)
    step = 60.0 / 160.0 / 4
    d = (fase - 0.3) % step
    assert min(d, step - d) < 0.005


def test_refine_tempo_needs_enough_notes():
    """Con pocas notas no hay con que afinar: devuelve el estimado tal cual."""
    bpm, fase = pipeline.refine_tempo(np.array([1.0, 2.0]), 150.0)
    assert bpm == 150.0 and fase is None


def test_tempo_peaks_finds_two_competing_tempos():
    """Una cancion que encaja en dos tempos cercanos (p. ej. un tramo algo mas rapido): salen los
    dos picos, el que tiene mas notas primero."""
    a = ataques(160.0, n=500, dur=120.0, offset=0.3, seed=2)
    b = 120.0 + ataques(160.65, n=300, dur=90.0, offset=0.1, seed=3)
    picos = pipeline.tempo_peaks(np.concatenate([a, b]), 161.0)
    assert len(picos) == 2
    assert abs(picos[0][0] - 160.0) < 0.05 and abs(picos[1][0] - 160.65) < 0.05


def test_quantize_uses_the_given_grid():
    """Con grid=(bpm, fase) la rejilla es esa, aunque beat_track diga otra cosa."""
    step = 60.0 / 160.0 / 4
    notas = [(1.0 + i * step, 1.0 + (i + 0.6) * step, 40, 1.0) for i in range(64)]
    est, slots, extras, _t0, paso = pipeline.quantize(None, notas, None, y=np.zeros(SR * 12, np.float32),
                                                      sr=SR, grid=(160.0, 1.0))
    assert est == 160.0 and abs(paso - step) < 1e-9
    assert pipeline.grid_losses(notas, slots, extras) == 0


def test_half_tempo_loses_notes_to_shared_slots():
    """A medio tempo dos semicorcheas seguidas caen en el mismo hueco: grid_losses lo cuenta."""
    y = np.zeros(SR * 12, dtype=np.float32)
    step = 60.0 / 160.0 / 4
    # las impares, flojas (al chocar no pasan por doble cuerda y se pierden) y un poco antes de su
    # hueco: a medio tempo caen sin ambiguedad en el hueco de la par anterior
    notas = [(1.0 + (i - 0.3 * (i % 2)) * step, 1.0 + (i + 0.6) * step, 40 + (i % 2) * 2,
              0.3 if i % 2 else 1.0) for i in range(64)]
    _e, slots, extras, _t0, _s = pipeline.quantize(None, notas, 160.0, y=y, sr=SR)
    assert pipeline.grid_losses(notas, slots, extras) == 0
    _e, slots, extras, _t0, _s = pipeline.quantize(None, notas, 80.0, y=y, sr=SR)
    assert pipeline.grid_losses(notas, slots, extras) == 32
