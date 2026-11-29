"""Estribillos de cuerda D de The Adults Are Talking frente a la tab oficial (solo mide).

    python herramientas/medir_estribillos.py <resultado.json> ...

<resultado.json>: un resultado de build_result / improve (o un project.json con clave "result").

Ritmo leido del PDF de la tab oficial (paginas 2 y 3), en corcheas del compas:
  compas impar {0,2,3,4,6,7}; compas par {0,2,3,5,6,7}.
Alturas: ciclo de 8 compases en cuerda D, trastes 5 5 10 10 3 3 8 8 (empieza en c. 57 y c. 113).
Fragmentos: c. 58-71 (estribillo 1) y c. 113-127 (estribillo 2); quedan fuera los compases con
otra nota al final (c. 72, 128). Alineacion: la de medir_otras_notas (165 bpm, c. 17 en 24.515 s).
"""
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
import medir_otras_notas as mon  # noqa: E402

BPM, T17 = 165.0, 24.515
P = 60.0 / BPM / 2
# ciclo de trastes y ritmo de la tab: dato local (datos/), el mismo JSON que carga medir_otras_notas
_EST = mon._TAB["estribillos"]
CICLO = list(_EST["ciclo"])
RITMO = {int(k): tuple(v) for k, v in _EST["ritmo"].items()}
FRAG = {"estribillo 1 (c. 58-71)": (57, range(58, 72)),
        "estribillo 2 (c. 113-127)": (113, range(113, 128))}


def eventos():
    ev = []
    for frag, (inicio, compases) in FRAG.items():
        for b in compases:
            m = mon.D + CICLO[(b - inicio) % 8]
            for j in RITMO[b % 2]:
                ev.append(dict(frag=frag, compas=b, j=j, i=(b - mon.COMPAS_ANCLA) * mon.CORCHEAS + j, m=m))
    return ev


def notas_de(res):
    out = []
    t0, step = res["t0"], res["step"]
    for mi, fila in enumerate(res["measures"]):
        for k, n in enumerate(fila):
            if n:
                tm = res["times"][mi][k]
                out.append(dict(s=tm[0] if tm else t0 + (mi * 16 + k) * step, m=pipeline.OPEN_MIDI[n[0]] + n[1]))
    for mi, fila in enumerate(res.get("extras") or []):
        for k, n in enumerate(fila or []):
            if n:
                out.append(dict(s=t0 + (mi * 16 + k) * step, m=pipeline.OPEN_MIDI[n[0]] + n[1]))
    return sorted(out, key=lambda n: n["s"])


def clasificar(emp):
    """Donde caen sobrantes y faltantes frente al ritmo de la tab."""
    c = Counter()
    for d in emp.values():
        refm = {(e["compas"], e["j"]): e["m"] for e in d["eventos"]}
        for n in d["sobran"]:
            x = (n["s"] - T17) / P                   # posicion en corcheas desde el c. 17
            k = round(x)
            b, j, off = 17 + k // 8, k % 8, (x - k) * P
            if abs(off) > mon.TOL:
                tipo = "sobra: fuera de la rejilla de corcheas"
            elif (b, j) in refm:
                tipo = ("sobra: corchea de la tab ya ocupada, misma altura (ataque doble)"
                        if refm[(b, j)] == n["m"] else "sobra: corchea de la tab, otra altura")
            elif refm.get((b, j - 1)) == n["m"]:
                tipo = "sobra: hueco de negra, misma altura que la nota anterior"
            elif (b, j - 1) in refm:
                tipo = "sobra: hueco de negra, otra altura"
            else:
                tipo = "sobra: otro hueco"
            c[tipo] += 1
        for e in d["faltan"]:
            c[f"falta: corchea {e['j']}"] += 1
    return c


def main(rutas):
    mon.REF_FRAGMENTOS = {k: None for k in FRAG}   # emparejar recorre estas claves
    ev = eventos()
    for f in rutas:
        res = json.loads(Path(f).read_text(encoding="utf-8"))
        res = res.get("result", res)
        emp = mon.emparejar(ev, notas_de(res), T17, P)
        tot = dict(ref=0, coinciden=0, octava=0, otra=0, sobran=0, faltan=0)
        print(Path(f).name)
        for frag, d in emp.items():
            cl = [p[2] for p in d["pares"]]
            r = dict(ref=len(d["eventos"]), coinciden=cl.count(0), octava=cl.count(1), otra=cl.count(2),
                     sobran=len(d["sobran"]), faltan=len(d["faltan"]))
            for k in tot:
                tot[k] += r[k]
            dts = [p[3] for p in d["pares"] if p[2] == 0]
            desfase = " | desfase mediano %+.0f ms" % (1000 * statistics.median(dts)) if dts else ""
            print("   ", frag, r, desfase)
        print("    total", tot)
        for tipo, v in sorted(clasificar(emp).items(), key=lambda kv: (-kv[1], kv[0])):
            print("     ", v, tipo)


if __name__ == "__main__":
    main(sys.argv[1:])
