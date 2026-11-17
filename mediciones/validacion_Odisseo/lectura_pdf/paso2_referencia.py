"""Paso 2: clasifica glifos y arma la referencia por compas y corchea/semicorchea."""
import json
import sys
import numpy as np
from PIL import Image

S = sys.argv[1]
res = json.load(open(f"{S}/sistemas.json"))
gr = json.load(open(f"{S}/grupos.json"))
NOMBRES = "5 X X 5 3 3 5 5 4 3 X 5 X 5 X 7 7 7 3 3 5 4 3 3 3 X 7 7 5 5 5 2 3 X 5 7 7 8 8 7 8 8 8 1 0".split()
pages = {pg: np.array(Image.open(f"{S}/p-{pg}.png").convert("L")) for pg in (1, 2, 3)}


def crop(r, d):
    g = pages[r["page"]]
    c = (g[d["y0"]:d["y1"], d["x0"]:d["x1"]] < 110).astype(float)
    T = np.zeros((24, 24))
    h, w = min(24, c.shape[0]), min(24, c.shape[1])
    T[:h, :w] = c[:h, :w]
    return T


glifos = [(si, gi) for si, r in enumerate(res) for gi in range(len(r["glifos"]))]
assert len(glifos) == len(gr["lab"])
C = [crop(res[si], res[si]["glifos"][gi]) for si, gi in glifos]
# plantillas: media de los miembros de cada grupo, agrupadas por nombre
temps = {}
for (c, k) in zip(C, gr["lab"]):
    temps.setdefault(NOMBRES[k], []).append(c)


def dist(a, b):
    best = 1e9
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            best = min(best, np.abs(np.roll(np.roll(a, dy, 0), dx, 1) - b).sum())
    return best


etiqueta, margen = [], []
for c in C:
    d = {n: min(dist(c, t) for t in ts[:40]) for n, ts in temps.items()}
    o = sorted(d.items(), key=lambda kv: kv[1])
    etiqueta.append(o[0][0]); margen.append((o[1][1] - o[0][1]) / max(1, o[0][1] + 1))
dis = sum(1 for e, k in zip(etiqueta, gr["lab"]) if e != NOMBRES[k])
print("glifos", len(C), "distintos del grupo voraz:", dis, "margen minimo", round(min(margen), 2))

CUENTA = [5] * 19 + [9, 3, 3, 6, 5] + [5, 5, 5, 6]
assert len(CUENTA) == len(res), (len(CUENTA), len(res))
OPEN = [28, 33, 38, 43]
eventos, avisos, compas = [], [], 1
for si, r in enumerate(res):
    n = CUENTA[si]
    bars = r["bars"][:n] + [10 ** 6]
    for m in range(n):
        xa, xb = bars[m], bars[m + 1]
        st = [x for x in r["stems"] if xa < x < xb]
        gl = [(gi, d) for gi, d in enumerate(r["glifos"]) if xa < (d["x0"] + d["x1"]) / 2 < xb]
        if len(st) not in (8, 16):
            avisos.append(f"c.{compas}: {len(st)} plicas, {len(gl)} glifos (revisar a mano)")
            compas += 1
            continue
        unidad = 8 if len(st) == 8 else 16
        ocup = {}
        for gi, d in gl:
            cx = (d["x0"] + d["x1"]) / 2
            j = int(np.argmin([abs(cx - x) for x in st]))
            e = etiqueta[glifos.index((si, gi))]
            if j in ocup:
                avisos.append(f"c.{compas} pos {j}: dos glifos")
            ocup[j] = (d["cuerda"], e)
        for j in range(len(st)):
            if j in ocup:
                s, e = ocup[j]
                midi = None if e == "X" else OPEN[s] + int(e)
                eventos.append(dict(compas=compas, j=j, unidad=unidad, cuerda=s, traste=e, midi=midi, ataque=True))
            else:
                eventos.append(dict(compas=compas, j=j, unidad=unidad, ataque=False))   # ligadura
        compas += 1
print("compases", compas - 1, "eventos", len(eventos))
print("\n".join(avisos))
json.dump(eventos, open(f"{S}/referencia_auto.json", "w"))

# ---- compases leidos a mano (sin plicas o con silencios): ver informe.md
MANUAL = {   # compas: (cuerda, traste) en la corchea 0; None = compas de silencio
    97: (0, "1"), 98: "lig", 99: (0, "0"), 100: "lig", 101: (0, "1"), 102: "lig", 103: (0, "0"), 104: "lig",
    111: (1, "10"), 112: None, 141: (0, "5"), 142: None,
}
eventos = [e for e in eventos if e["compas"] not in MANUAL]
for c, v in MANUAL.items():
    for j in range(8):
        if v is None or (isinstance(v, tuple) and j > 0 and c in (111, 141)):
            eventos.append(dict(compas=c, j=j, unidad=8, silencio=True, ataque=False))
        elif v == "lig" or j > 0:
            eventos.append(dict(compas=c, j=j, unidad=8, ataque=False))
        else:
            s, e = v
            eventos.append(dict(compas=c, j=0, unidad=8, cuerda=s, traste=e, midi=OPEN[s] + int(e), ataque=True))
eventos.sort(key=lambda e: (e["compas"], e["j"] / e["unidad"]))
for e in eventos:
    e["pos"] = (e["compas"] - 1) * 8 + e["j"] * 8 / e["unidad"]     # en corcheas desde el compas 1
print("eventos finales", len(eventos), "ataques", sum(e["ataque"] for e in eventos),
      "ligaduras", sum(1 for e in eventos if not e["ataque"] and not e.get("silencio")),
      "X", sum(1 for e in eventos if e.get("traste") == "X"))
json.dump(eventos, open(sys.argv[2], "w", encoding="utf-8"), indent=0)
