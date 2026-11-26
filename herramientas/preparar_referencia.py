"""Prepara la referencia de una tab leida con leer_tab_ug.py para el conjunto de datos (solo mide).

    .venv\\Scripts\\python.exe herramientas/preparar_referencia.py <referencia_lector.json> <lectura.txt> <referencia.json> [--silencio COMPAS=N ...]

<lectura.txt>: lo que imprimio leer_tab_ug.py (de ahi salen los avisos por compas).
--silencio COMPAS=N: el silencio de varios compases que el lector cuenta como el compas COMPAS dura en
    realidad N compases (el numero de encima, que el lector no lee: se mira en el PDF). Los compases
    siguientes se corren N-1 compases. Solo hace falta si el silencio cae entre notas; uno anterior a la
    primera nota lo absorbe la alineacion.

Cada evento lleva `compas_fiable`: False si su compas tiene un aviso del lector que afecta a las notas o
al ritmo (no suma 8 corcheas, glifo no reconocido, nota sin plica). Esos compases no se inventan ni se
arreglan a mano: el conjunto de datos los deja fuera.
"""
import argparse
import json
import re
from pathlib import Path

AVISOS_MALOS = ("suma", "glifo no reconocido", "sin plica")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("lector", type=Path)
    ap.add_argument("lectura", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--silencio", action="append", default=[], help="COMPAS=N")
    a = ap.parse_args()

    ev = json.loads(a.lector.read_text(encoding="utf-8"))
    texto = a.lectura.read_text(encoding="utf-8")
    malos = {int(c) for c, t in re.findall(r"aviso: c\.(\d+): (.*)", texto) if any(m in t for m in AVISOS_MALOS)}
    for e in ev:
        e["compas_fiable"] = e["compas"] not in malos

    # silencios largos: de atras adelante, para que cada COMPAS siga siendo el del lector
    for s in sorted((tuple(map(int, x.split("="))) for x in a.silencio), reverse=True):
        c, n = s
        extra = n - 1
        # largo del compas del silencio (8 corcheas en 4/4; leer_tab_ug pone largo_compas fuera de 4/4)
        del_silencio = [e for e in ev if e["compas"] == c]
        largo = next((e["largo_compas"] for e in del_silencio if "largo_compas" in e), 8.0)
        ini = min(e["pos"] for e in del_silencio)
        nuevos = []
        for e in ev:
            if e["compas"] > c:
                e["compas"] += extra
                e["pos"] += largo * extra
            nuevos.append(e)
            if e["compas"] == c and e.get("silencio") and e["pos"] == ini:
                for k in range(1, n):
                    x = dict(compas=c + k, pos=ini + k * largo, dur=largo, ataque=False, silencio=True,
                             compas_fiable=True)
                    if largo != 8.0:
                        x["largo_compas"] = largo
                    nuevos.append(x)
        ev = nuevos                                       # el orden no cambia: solo se corre lo de detras
        malos = {m + extra if m > c else m for m in malos}

    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(ev, ensure_ascii=False), encoding="utf-8")
    n = max(e["compas"] for e in ev)
    print(f"compases {n}, no fiables {len(malos)} ({100 * len(malos) / n:.1f} %), ataques "
          f"{sum(e['ataque'] for e in ev)}, en compases fiables {sum(e['ataque'] and e['compas_fiable'] for e in ev)}")


if __name__ == "__main__":
    main()
