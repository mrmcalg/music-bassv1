"""PDF con ritmo: figuras de cada compas (rhythm_figures), barras de corcheas y semicorcheas
(beam_groups), espaciado de los compases sin cifras encimadas (layout_rows) y render_pdf completo.

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

E, A, D, G = 0, 1, 2, 3


def resumen(figs):
    """(hueco, duracion, silencio, ataque, ligada) de cada figura."""
    return [(f["slot"], f["len"], f["rest"], f["attack"], f["tie"]) for f in figs]


# --------------------------------------------------------------- rhythm_figures

def test_figuras_de_notas_y_silencios():
    ev = [[0, 4, "nota"], [4, 2, "nota"], [6, 2, "silencio"], [8, 6, "nota"], [14, 2, "nota"]]
    assert resumen(pipeline.rhythm_figures(ev)) == [
        (0, 4, False, True, False), (4, 2, False, True, False), (6, 2, True, False, False),
        (8, 6, False, True, False), (14, 2, False, True, False)]


def test_figura_partida_queda_ligada_a_la_anterior():
    ev = [[0, 2, "silencio"], [2, 4, "nota"], [6, 10, "silencio"]]
    figs = pipeline.rhythm_figures(ev)
    assert resumen(figs)[1:3] == [(2, 2, False, True, False), (4, 2, False, False, True)]


def test_nota_que_viene_del_compas_anterior_empieza_ligada():
    figs = pipeline.rhythm_figures([[0, 4, "liga"], [4, 12, "silencio"]])
    assert resumen(figs)[0] == (0, 4, False, False, True)


def test_figura_base_y_puntillo():
    figs = pipeline.rhythm_figures([[0, 6, "nota"], [6, 2, "nota"], [8, 3, "nota"], [11, 1, "nota"],
                                    [12, 4, "silencio"]])
    assert [(f["base"], f["dot"]) for f in figs] == [(4, True), (2, False), (2, True), (1, False),
                                                     (4, False)]


# --------------------------------------------------------------- beam_groups

def test_corcheas_del_mismo_tiempo_van_unidas():
    figs = pipeline.rhythm_figures([[0, 2, "nota"], [2, 2, "nota"], [4, 2, "nota"], [6, 2, "silencio"],
                                    [8, 1, "nota"], [9, 1, "nota"], [10, 1, "nota"], [11, 1, "nota"],
                                    [12, 4, "nota"]])
    # tiempo 1: dos corcheas unidas; tiempo 2: corchea suelta (bandera) y silencio; tiempo 3: cuatro
    # semicorcheas unidas; tiempo 4: negra
    assert pipeline.beam_groups(figs) == [[0, 1], [4, 5, 6, 7]]


def test_un_silencio_corta_la_barra():
    figs = pipeline.rhythm_figures([[0, 1, "nota"], [1, 1, "silencio"], [2, 2, "nota"], [4, 12, "silencio"]])
    assert pipeline.beam_groups(figs) == []


# --------------------------------------------------------------- layout_rows

def compas(notas):
    m = [None] * pipeline.SLOTS
    for k, n in notas.items():
        m[k] = n
    return m


def test_cifras_de_dos_digitos_no_se_pisan():
    medidas = [compas({k: [D, 10] for k in range(16)}) for _ in range(6)]
    filas = pipeline.layout_rows(medidas, None, None, 480)
    assert [i for fila in filas for i, _x0, _xs, _w in fila] == list(range(6))
    for fila in filas:
        for _i, _x0, xs, _w in fila:
            ancho = pipeline._label_w("10")
            assert all(b - a >= ancho for a, b in zip(xs, xs[1:]))


def test_cada_fila_ocupa_el_ancho_disponible():
    medidas = [compas({0: [A, 3], 8: [A, 5]}) for _ in range(9)]
    filas = pipeline.layout_rows(medidas, None, None, 480)
    assert len(filas) > 1
    for n, fila in enumerate(filas):
        total = sum(w for _i, _x0, _xs, w in fila)
        if n < len(filas) - 1:
            assert abs(total - 480) < 1.0
        else:                                         # la ultima no se estira: no deforma un compas suelto
            assert total <= 480 + 1.0
        for _i, x0, xs, w in fila:
            assert x0 < xs[0] and xs[-1] < x0 + w


# --------------------------------------------------------------- render_pdf

def test_pdf_con_ritmo_silencios_ligaduras_y_dobles_cuerdas():
    t0, step = 0.5, 0.09
    medidas = [compas({0: [A, 3], 2: [A, 3], 4: [D, 10], 7: [D, 12], 12: [E, 5]}),
               compas({4: [A, 3], 5: [A, 5], 6: [A, 7], 7: [A, 5]}),
               compas({})]
    tiempos = [[None] * 16 for _ in medidas]
    for m, fila in enumerate(medidas):
        for k, n in enumerate(fila):
            if n:
                ini = t0 + (m * 16 + k) * step
                tiempos[m][k] = [ini, ini + 1.6 * step]
    tiempos[0][12][1] = t0 + 20 * step                     # cruza la barra: ligadura
    extras = [compas({12: [A, 7]}), compas({}), compas({})]
    pdf = pipeline.render_pdf(medidas, "Prueba", 165, extras, None, times=tiempos, t0=t0, step=step)
    assert pdf.startswith(b"%PDF")
    sin_tiempos = pipeline.render_pdf(medidas, "Prueba", 165, extras, None)
    assert sin_tiempos.startswith(b"%PDF")
