"""render_text: tablatura en texto ASCII (barras |, lineas de 60 caracteres como maximo, leyenda).

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

E, A, D, G = 0, 1, 2, 3


def compas(notas):
    """notas: {hueco: [cuerda, traste]} -> compas de 16 huecos."""
    m = [None] * pipeline.SLOTS
    for k, n in notas.items():
        m[k] = n
    return m


def sistemas(texto):
    """Bloques de 4 lineas G, D, A, E (en ese orden) de la tab."""
    lineas = texto.splitlines()
    out = []
    for i, ln in enumerate(lineas):
        if ln.startswith("G|"):
            out.append(lineas[i:i + 4])
    return out


def test_cuatro_cuerdas_alineadas_y_ancho_maximo():
    medidas = [compas({0: [A, 8], 2: [A, 8], 4: [D, 10], 6: [E, 3]}) for _ in range(9)]
    txt = pipeline.render_text(medidas, "Prueba", 120)
    bloques = sistemas(txt)
    assert len(bloques) > 1                       # 9 compases no caben en una linea de 60
    for b in bloques:
        assert [ln[0] for ln in b] == ["G", "D", "A", "E"]
        assert len({len(ln) for ln in b}) == 1
        assert all(len(ln) <= 60 for ln in b)
    assert sum(ln.count("|") - 1 for b in bloques for ln in b[:1]) == 9


def test_una_columna_por_semicorchea():
    txt = pipeline.render_text([compas({0: [A, 8], 2: [A, 5], 15: [E, 0]})])
    g, d, a, e = sistemas(txt)[0]
    assert a == "A|8-5-------------|"
    assert e == "E|---------------0|"
    assert g == "G|----------------|"
    assert d == "D|----------------|"


def test_traste_de_dos_cifras_ensancha_la_columna_en_todas_las_cuerdas():
    txt = pipeline.render_text([compas({0: [D, 12], 2: [D, 3]})])
    g, d, a, e = sistemas(txt)[0]
    assert d.startswith("D|12-3")
    assert a.startswith("A|----")
    assert len({len(g), len(d), len(a), len(e)}) == 1


def test_notas_seguidas_en_la_misma_cuerda_no_se_juntan():
    # 3 y 3 en huecos contiguos no deben leerse "33"; tampoco 10 10 como "1010"
    txt = pipeline.render_text([compas({0: [D, 3], 1: [D, 3], 2: [D, 10], 3: [D, 10]})])
    d = sistemas(txt)[0][1]
    assert d.startswith("D|3-3-10-10")


def test_notas_seguidas_en_cuerdas_distintas_no_llevan_separador():
    txt = pipeline.render_text([compas({0: [D, 3], 1: [G, 5]})])
    g, d = sistemas(txt)[0][:2]
    assert d.startswith("D|3-")
    assert g.startswith("G|-5")


def test_marca_de_ligado_antes_de_la_nota(monkeypatch):
    monkeypatch.setattr(pipeline, "MARCAR_LIGADOS", True)
    medida = compas({0: [A, 5], 1: [A, 7]})
    arts = [[None] * pipeline.SLOTS]
    arts[0][1] = "h"
    txt = pipeline.render_text([medida], arts=arts)
    a = sistemas(txt)[0][2]
    assert a.startswith("A|5h7-")
    assert "h = hammer-on" in txt.split("G|")[0]


def test_sin_marcas_de_ligado_por_defecto(monkeypatch):
    from reportlab import rl_config
    monkeypatch.setattr(rl_config, "invariant", 1)   # PDF sin fecha ni id: se puede comparar byte a byte
    # Las h/p de legato_flags eran casi todas falsas (registro, "Slides: detector validado en Metric"):
    # no se dibujan, ni siquiera las de proyectos guardados con arts.
    assert pipeline.MARCAR_LIGADOS is False
    medida = compas({0: [A, 5], 1: [A, 7]})
    arts = [[None] * pipeline.SLOTS]
    arts[0][1] = "h"
    txt = pipeline.render_text([medida], arts=arts)
    assert sistemas(txt)[0][2].startswith("A|5-7-")
    assert "hammer-on" not in txt
    assert pipeline.render_pdf([medida], arts=arts) == pipeline.render_pdf([medida])


def test_doble_cuerda_en_la_misma_columna():
    medida = compas({0: [E, 3]})
    extras = [[None] * pipeline.SLOTS]
    extras[0][0] = [D, 5]
    g, d, a, e = sistemas(pipeline.render_text([medida], extras=extras))[0]
    assert e.startswith("E|3")
    assert d.startswith("D|5")


def test_cabecera_y_leyenda():
    txt = pipeline.render_text([compas({0: [A, 8]})], "Mi cancion", 165.4)
    cab = txt.split("G|")[0]
    assert "Mi cancion" in cab
    assert "E A D G" in cab
    assert "4/4" in cab
    assert "165 BPM" in cab
    assert "semicorchea" in cab
    assert all(len(ln) <= 60 for ln in cab.splitlines()[1:])   # el titulo es del usuario


def test_numero_de_compas_sobre_su_comienzo():
    medidas = [compas({0: [A, 8]}), compas({0: [A, 5]})]
    lineas = pipeline.render_text(medidas).splitlines()
    i = next(i for i, ln in enumerate(lineas) if ln.startswith("G|"))
    nums, a = lineas[i - 1], lineas[i + 2]
    assert nums[2] == "1" and a[2] == "8"
    j = a.index("|", 2) + 1                        # comienzo del compas 2
    assert nums[j] == "2" and a[j] == "5"


def test_compas_vacio_y_sin_notas():
    txt = pipeline.render_text([compas({})])
    assert sistemas(txt)[0][0] == "G|----------------|"
    assert "G|" not in pipeline.render_text([])
