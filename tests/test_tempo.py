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
                                                      sr=SR, grid=(160.0, 1.0), mapa=False)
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


def linea(bpm, compases, patron, offset=0.4, jitter=0.008, seed=0):
    """Linea de bajo en 4/4 a bpm: cada compas repite `patron` [(corchea, midi relativo)] sobre una raiz
    que cambia en cada compas. Devuelve notas (inicio, fin, midi, amp)."""
    rng = np.random.default_rng(seed)
    corchea = 60.0 / bpm / 2
    raices = [40, 45, 43, 38]
    out = []
    for c in range(compases):
        for k, rel in patron:
            t = offset + (c * 8 + k) * corchea + rng.uniform(-jitter, jitter)
            out.append((t, t + 0.8 * corchea, raices[c % 4] + rel, 0.8))
    return out


def test_pulse_tempo_far_from_any_guess():
    """El pulso sale en todo el rango, sin estimado de partida (beat_track caia en otra familia)."""
    notas = linea(92.0, 60, [(0, 0), (2, 0), (3, 0), (4, 0), (6, 7)])
    assert abs(pipeline.pulse_tempo([n[0] for n in notas]) - 92.0) < 0.3


def test_grid_candidates_refines_on_eighths():
    notas = linea(147.0, 80, [(k, 0) for k in range(8)], seed=1)
    bpm, fase, _r = pipeline.grid_candidates([n[0] for n in notas])[0]
    assert abs(bpm - 147.0) < 0.05
    corchea = 60.0 / 147.0 / 2
    d = (fase - 0.4) % corchea
    assert min(d, corchea - d) < 0.01


def test_downbeat_where_the_root_changes():
    """La raiz cambia en la corchea 0 del compas; la fase de la rejilla empieza 3 corcheas despues."""
    bpm = 120.0
    step = 60.0 / bpm / 4
    notas = linea(bpm, 32, [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (7, 0)], jitter=0.0)
    ref = 0.4 + 3 * 2 * step
    assert pipeline.downbeat_offset(notas, ref, step) == (16 - 6) % 16


def test_downbeat_needs_enough_changes():
    step = 60.0 / 120.0 / 4
    notas = [(1.0 + i * 2 * step, 1.1 + i * 2 * step, 40, 0.8) for i in range(40)]
    assert pipeline.downbeat_offset(notas, 1.0, step) is None


def test_quantize_starts_bar_on_downbeat_before_a_pickup():
    """Anacrusa: dos notas antes del primer compas. El compas 1 empieza antes de ellas, en un primer
    tiempo, y la primera raiz cae en el hueco 0 del compas 2."""
    bpm = 100.0
    corchea = 60.0 / bpm / 2
    notas = linea(bpm, 40, [(0, 0), (2, 0), (4, 0), (5, 2), (6, 0)], offset=2.0, jitter=0.0)
    notas = [(2.0 - 2 * corchea, 2.0 - 1.2 * corchea, 47, 0.8), (2.0 - corchea, 2.0 - 0.2 * corchea, 45, 0.8)] + notas
    est, slots, _x, t0, step = pipeline.quantize(None, notas, None, grid=(bpm, 2.0))
    assert est == bpm
    assert min(slots) == 12 and slots[16][2] == 40
    assert abs(t0 - (2.0 - 8 * corchea)) < 1e-9


def test_tempo_map_follows_a_slowing_band():
    """Golpes de bateria a un tempo que baja de 93 a 90.5 bpm (como Creep): el mapa los sigue y las corcheas del bajo
    (en los mismos tiempos) caen en huecos seguidos; a paso fijo la rejilla se corre."""
    t, b = [], 0.5
    for i in range(360):                                   # corcheas
        bpm = 93.0 - 2.5 * i / 360
        t.append(b)
        b += 60.0 / bpm / 2
    t = np.array(t)
    golpes = (t, np.ones(len(t)))
    notas = [(x, x + 0.1, 40 + (i // 8) % 3, 0.8) for i, x in enumerate(t)]   # corcheas del bajo
    bpm, fase, _r = pipeline.grid_candidates([n[0] for n in notas])[0]
    mapa = pipeline.tempo_map([n[0] for n in notas], bpm, fase, golpes)
    assert mapa is not None
    est, slots, _x, t0, step = pipeline.quantize(None, notas, None, grid=(bpm, fase), mapa=mapa)
    ks = sorted(slots)
    assert set(np.diff(ks)) == {2}                         # una corchea cada 2 semicorcheas, sin saltos
    fijo = pipeline.quantize(None, notas, None, grid=(bpm, fase), mapa=False)[1]
    assert set(np.diff(sorted(fijo))) != {2}


def test_build_result_barras_in_real_time():
    """Con mapa, las barras del resultado son instantes reales y grid_time de cada nota cae junto a ella."""
    t, b = [], 0.5
    for i in range(360):
        t.append(b)
        b += 60.0 / (93.0 - 2.5 * i / 360) / 2
    notas = [(x, x + 0.1, 40 + (i // 8) % 3, 0.8) for i, x in enumerate(t)]
    bpm, fase, _r = pipeline.grid_candidates([n[0] for n in notas])[0]
    mapa = pipeline.tempo_map([n[0] for n in notas], bpm, fase, (np.array(t), np.ones(len(t))))
    _e, slots, _x, t0, step = pipeline.quantize(None, notas, None, grid=(bpm, fase), mapa=mapa)
    n = max(slots) // 16 + 1
    barras = [pipeline.unwarp(t0 + m * 16 * step, mapa) for m in range(n + 1)]
    for k, nota in slots.items():
        assert abs(pipeline.grid_time(k, barras[0], step, barras) - nota[0]) < step / 2   # en su hueco


def test_downbeat_drums_break_an_anticipation_tie():
    """El bajo cambia de raiz una corchea antes de la barra (anticipacion) en 3 de cada 5 compases y en
    la barra en los otros: sin bateria gana la corchea anterior; con bombo y caja en los tiempos, la barra."""
    step = 60.0 / 120.0 / 4
    corchea = 2 * step
    raiz = [40, 45, 43, 38]
    altura = {}
    for c in range(40):
        for k in range(8):
            altura[c * 8 + k] = raiz[c % 4]
        if c % 5 < 3 and c > 0:
            altura[c * 8 - 1] = raiz[c % 4]                # adelanta la raiz del compas c
    notas = [(1.0 + i * corchea, 1.0 + i * corchea + 0.2, altura[i], 0.8) for i in sorted(altura)]
    golpes = (np.array([1.0 + i * 2 * corchea for i in range(160)]), np.ones(160))   # en los tiempos
    assert pipeline.downbeat_offset(notas, 1.0, step) == 14
    assert pipeline.downbeat_offset(notas, 1.0, step, golpes=golpes) == 0
