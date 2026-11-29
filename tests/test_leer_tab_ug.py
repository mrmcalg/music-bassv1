"""Lector de tabs oficiales de Ultimate Guitar: con el PDF de Odisseo debe dar los mismos ataques que la
referencia revisada a ojo (datos/validacion_Odisseo/referencia.json), sin nada escrito a mano.

El PDF esta en projects/ y la referencia en datos/ (datos locales, no van al repo): sin ellos, el test se salta.
Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import collections
import json
import shutil
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "herramientas"))

PDF = REPO / "projects" / "Odisseo NO (video con letra) (Bajo)" / "NO TAB by Odisseo @ Ultimate-Guitar.Com.pdf"
REF = REPO / "datos" / "validacion_Odisseo" / "referencia.json"


def ataques(eventos):
    return collections.Counter((round(e["pos"], 3), e.get("midi") if e.get("midi") is not None else "X")
                               for e in eventos if e["ataque"])


@pytest.mark.skipif(not PDF.exists() or not REF.exists() or not shutil.which("pdftoppm"),
                    reason="falta el PDF de Odisseo (projects/), su referencia (datos/) o pdftoppm")
def test_odisseo_matches_hand_checked_reference():
    import leer_tab_ug
    eventos, avisos, compases = leer_tab_ug.leer(PDF)
    assert compases == 142
    assert ataques(eventos) == ataques(json.loads(REF.read_text(encoding="utf-8")))
    # el unico aviso es el silencio de varios compases del final
    assert len(avisos) == 1 and "silencio de varios compases" in avisos[0]
