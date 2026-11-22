"""consensus_notes: la cola de una nota no debe pisar el ataque siguiente de la misma altura.

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

TOL = pipeline.CONSENSUS_TOL


def tres_corridas(notas):
    """Las tres corridas dan las mismas notas: el consenso las acepta todas."""
    return [list(notas) for _ in range(3)]


def test_recorta_cola_que_pisa_poco_el_ataque_siguiente():
    # la primera termina 50 ms despues de que empiece la segunda (misma altura)
    out, _ = pipeline.consensus_notes(tres_corridas([(0.0, 0.55, 40, 0.5), (0.5, 1.0, 40, 0.5)]))
    assert len(out) == 2
    assert out[0][1] == out[1][0] == 0.5
    assert out[1] == (0.5, 1.0, 40, 0.5)


def test_no_quedan_solapes_pequenos_de_la_misma_altura():
    notas = [(0.0, 0.40, 40, 0.5), (0.36, 0.80, 40, 0.5), (0.78, 1.2, 40, 0.5), (1.15, 1.5, 40, 0.5)]
    out, _ = pipeline.consensus_notes(tres_corridas(notas))
    assert len(out) == 4
    for a, b in zip(out, out[1:]):
        assert a[1] <= b[0]


def test_deja_solapes_grandes_para_la_auditoria():
    # pisa 200 ms (> tol): puede ser un duplicado de verdad, no se toca
    out, _ = pipeline.consensus_notes(tres_corridas([(0.0, 0.7, 40, 0.5), (0.5, 1.0, 40, 0.5)]))
    assert out[0] == (0.0, 0.7, 40, 0.5)


def test_no_toca_notas_de_otra_altura():
    out, _ = pipeline.consensus_notes(tres_corridas([(0.0, 0.55, 40, 0.5), (0.5, 1.0, 43, 0.5)]))
    assert out[0] == (0.0, 0.55, 40, 0.5)


def test_no_recorta_si_la_siguiente_no_es_otro_ataque():
    # dos ataques a menos de tol: no se recorta (la auditoria decide)
    out, _ = pipeline.consensus_notes(tres_corridas([(0.0, 0.3, 40, 0.5), (TOL / 2, 0.3, 40, 0.5)]))
    assert out[0][1] == 0.3


def test_no_borra_ninguna_nota():
    notas = [(i * 0.18, i * 0.18 + 0.2, 40 + (i % 3 == 0), 0.5) for i in range(30)]
    out, stats = pipeline.consensus_notes(tres_corridas(notas))
    assert len(out) == len(notas) == stats["aceptadas"]
    assert [n[0] for n in out] == [n[0] for n in sorted(notas)]


def test_to_voices_simul_min_rel_controls_second_voice():
    """La segunda voz entra solo si suena al menos simul_min_rel veces la primera."""
    notas = [(1.0, 1.5, 40, 1.0), (1.0, 1.5, 45, 0.4)]   # 45 - 40 = 5: no es armonico
    assert len(pipeline.to_voices(notas, min_amp=0.1)) == 1                       # 0.4 < 0.5 (defecto)
    assert len(pipeline.to_voices(notas, min_amp=0.1, simul_min_rel=0.35)) == 2
