"""Ritmo de la tab: duracion de cada nota y silencios por compas (build_rhythm) y su escritura en
figuras de la notacion habitual (split_figures). Unidad: semicorchea (16 por compas de 4/4).

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

T0, STEP = 1.0, 0.1   # hueco 0 en 1.0 s; semicorchea de 0.1 s


def nota(hueco, dur, midi=40):
    """Nota de la rejilla que empieza en `hueco` y suena `dur` semicorcheas."""
    ini = T0 + hueco * STEP
    return (ini, ini + dur * STEP, midi, 0.8)


def ritmo(notas, n_compases=1):
    return pipeline.build_rhythm({k: nota(k, d) for k, d in notas.items()}, n_compases, T0, STEP)


# --------------------------------------------------------------- build_rhythm

def test_notas_seguidas_sin_silencios():
    assert ritmo({0: 4, 4: 4, 8: 4, 12: 4}) == [[[0, 4, "nota"], [4, 4, "nota"], [8, 4, "nota"],
                                                 [12, 4, "nota"]]]


def test_hueco_entre_notas_es_silencio():
    assert ritmo({0: 2, 4: 12}) == [[[0, 2, "nota"], [2, 2, "silencio"], [4, 12, "nota"]]]


def test_final_del_compas_sin_nota_es_silencio():
    assert ritmo({0: 4}) == [[[0, 4, "nota"], [4, 12, "silencio"]]]


def test_la_nota_se_corta_en_el_ataque_siguiente():
    # suena 6 semicorcheas, pero la siguiente ataca a las 4: el bajo es una sola voz
    assert ritmo({0: 6, 4: 12}) == [[[0, 4, "nota"], [4, 12, "nota"]]]


def test_el_fin_se_redondea_al_hueco_mas_cercano():
    notas = {0: (T0, T0 + 2.2 * STEP, 40, 0.8), 8: (T0 + 8 * STEP, T0 + 15.6 * STEP, 40, 0.8)}
    assert pipeline.build_rhythm(notas, 1, T0, STEP) == [[[0, 2, "nota"], [2, 6, "silencio"],
                                                          [8, 8, "nota"]]]


def test_el_fin_se_corre_un_cuarto_de_semicorchea_antes_de_redondear():
    # Basic Pitch cierra la nota un poco antes de que se suelte (registro, "Duraciones", 2026-11-25)
    assert pipeline.FIN_ADELANTO == 0.25
    notas = {0: (T0, T0 + 2.3 * STEP, 40, 0.8), 8: (T0 + 8 * STEP, T0 + 10.2 * STEP, 40, 0.8)}
    assert pipeline.build_rhythm(notas, 1, T0, STEP) == [[[0, 3, "nota"], [3, 5, "silencio"],
                                                          [8, 2, "nota"], [10, 6, "silencio"]]]


def test_una_nota_dura_al_menos_una_semicorchea():
    notas = {0: (T0, T0 + 0.2 * STEP, 40, 0.8), 1: (T0 + STEP, T0 + 16 * STEP, 40, 0.8)}
    assert pipeline.build_rhythm(notas, 1, T0, STEP) == [[[0, 1, "nota"], [1, 15, "nota"]]]


def test_nota_que_cruza_la_barra_sigue_ligada_en_el_compas_siguiente():
    assert ritmo({12: 8}, 2) == [[[0, 12, "silencio"], [12, 4, "nota"]],
                                 [[0, 4, "liga"], [4, 12, "silencio"]]]


def test_compas_vacio_es_un_silencio_entero():
    assert ritmo({0: 16}, 2) == [[[0, 16, "nota"]], [[0, 16, "silencio"]]]


# --------------------------------------------------------------- rhythm_from_tab

def test_ritmo_desde_la_tab_guardada():
    medidas = [[None] * pipeline.SLOTS]
    tiempos = [[None] * pipeline.SLOTS]
    medidas[0][0], tiempos[0][0] = [1, 5], [T0, T0 + 2 * STEP]
    medidas[0][4], tiempos[0][4] = [1, 7], [T0 + 4 * STEP, T0 + 8 * STEP]
    assert pipeline.rhythm_from_tab(medidas, tiempos, T0, STEP) == [
        [[0, 2, "nota"], [2, 2, "silencio"], [4, 4, "nota"], [8, 8, "silencio"]]]


def test_nota_editada_sin_tiempo_real_dura_hasta_la_siguiente():
    # el editor web deja times = null en las notas que cambia: se supone que suena hasta el ataque siguiente
    medidas = [[None] * pipeline.SLOTS]
    medidas[0][0], medidas[0][6] = [1, 5], [1, 7]
    tiempos = [[None] * pipeline.SLOTS]
    tiempos[0][6] = [T0 + 6 * STEP, T0 + 8 * STEP]
    assert pipeline.rhythm_from_tab(medidas, tiempos, T0, STEP) == [
        [[0, 6, "nota"], [6, 2, "nota"], [8, 8, "silencio"]]]
    assert pipeline.rhythm_from_tab(medidas, None, None, None) == [[[0, 6, "nota"], [6, 10, "nota"]]]


# --------------------------------------------------------------- split_figures

def test_figuras_que_caben_enteras():
    assert pipeline.split_figures(0, 16) == [16]          # redonda
    assert pipeline.split_figures(0, 12) == [12]          # blanca con puntillo
    assert pipeline.split_figures(8, 8) == [8]            # blanca en la segunda mitad
    assert pipeline.split_figures(4, 4) == [4]            # negra en el tiempo 2
    assert pipeline.split_figures(0, 6) == [6]            # negra con puntillo
    assert pipeline.split_figures(0, 3) == [3]            # corchea con puntillo
    assert pipeline.split_figures(1, 2) == [2]            # corchea dentro del tiempo


def test_una_figura_no_tapa_el_tiempo_ni_la_mitad_del_compas():
    assert pipeline.split_figures(2, 4) == [2, 2]         # negra a contratiempo: dos corcheas ligadas
    assert pipeline.split_figures(3, 2) == [1, 1]
    assert pipeline.split_figures(4, 8) == [4, 4]         # blanca desde el tiempo 2
    assert pipeline.split_figures(4, 6) == [4, 2]
    assert pipeline.split_figures(10, 6) == [2, 4]
    assert pipeline.split_figures(2, 3) == [2, 1]


def test_las_figuras_suman_la_duracion():
    for ini in range(16):
        for dur in range(1, 17 - ini):
            assert sum(pipeline.split_figures(ini, dur)) == dur
