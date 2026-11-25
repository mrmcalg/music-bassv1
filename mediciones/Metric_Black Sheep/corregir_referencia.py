"""Correcciones a mano de la lectura de herramientas/leer_tab_ug.py para Metric - Black Sheep.

    .venv\\Scripts\\python.exe "mediciones/Metric_Black Sheep/corregir_referencia.py"

Entrada: referencia_lector.json (salida tal cual del lector). Salida: referencia.json.
Revisado contra el PDF oficial de UG (projects/Metric - Black Sheep (bass tab) (Bajo)/). Numeracion del
lector = compas del PDF - 6 desde el compas 12 (Intro 2 = compas 18 del PDF).

1. Intro 1 (compases 1-11 del lector, 1-17 del PDF): silencio de 2 compases y un "(0)" entre parentesis
   ligado durante 15 compases. El lector lee cada "(0)" como un ataque y junta compases (los suyos no
   suman 8 corcheas). Se quita: no hay una lectura fiable de cuantos ataques tiene. Lo que la app toque
   ahi cuenta como `sobran` "fuera de la tab".
2. Compases 36 y 40 (42 y 46 del PDF): la ultima corchea es un 10 en la cuerda A que sale con slide; el
   lector no reconoce el glifo ("10?") y la deja como ligadura. Se pone el ataque.
3. Compases 133 y 134 (139 y 140 del PDF): "(3)" ligado a la redonda anterior, despues de la barra. El
   lector lo lee como ataque; es ligadura.
4. Los 12 "hammer-on" del lector (5->7 en la cuerda D y 3->5 en la E, p. ej. compases 45, 49, 50 del
   PDF) son slides ligados: el PDF dibuja arco Y raya diagonal ("5/7" bajo el arco). El lector ve el arco
   y no la raya corta. El mismo 3->5 lo lee como slide en los compases 130 y 134 del PDF. La tab de
   Metric no tiene hammer-on ni pull-off (confirmado por el usuario). Se pasan a slide.
"""
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent
OPEN_MIDI = [28, 33, 38, 43]

ref = json.loads((AQUI / "referencia_lector.json").read_text(encoding="utf-8"))
out = [e for e in ref if e["compas"] >= 12]                      # 1. sin Intro 1

for c in (36, 40):                                               # 2. 10 en la cuerda A, ultima corchea
    ev = [e for e in out if e["compas"] == c]
    ult = ev[-1]
    assert not ult["ataque"] and ult["dur"] == 1.0, (c, ult)
    ult.update({"ataque": True, "cuerda": 1, "traste": "10", "midi": OPEN_MIDI[1] + 10, "silencio": False})
    ult.pop("silencio")

for c in (133, 134):                                             # 3. "(3)" ligado
    ev = [e for e in out if e["compas"] == c]
    pri = ev[0]
    assert pri["ataque"] and pri["traste"] == "3", (c, pri)
    for k in ("cuerda", "traste", "midi", "tecnica"):
        pri.pop(k, None)
    pri.update({"ataque": False, "silencio": False})

hp = [e for e in out if e.get("tecnica") in ("hammer-on", "pull-off")]   # 4. son slides
assert len(hp) == 12, len(hp)
for e in hp:
    e["tecnica"] = "slide"

(AQUI / "referencia.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(ref)} -> {len(out)} eventos, {sum(e['ataque'] for e in out)} ataques "
      f"({sum(e['ataque'] and e.get('midi') is None for e in out)} X)")
