"""Lee la tab oficial renderizada (200 ppp): sistemas, barras, plicas y glifos (cifras, X) por cuerda."""
import json
import sys
import numpy as np
from PIL import Image
from scipy import ndimage

S = sys.argv[1]
LIGHT = 235


def clusters(idx, gap=1):
    out = []
    for v in idx:
        if out and v - out[-1][-1] <= gap:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def sistemas(g):
    frac = (g < LIGHT).mean(1)
    rows = [float(np.mean(c)) for c in clusters([y for y in range(len(frac)) if frac[y] > 0.5])]
    rows = [r for r in rows if True]
    out, i = [], 0
    while i + 3 < len(rows):
        d = np.diff(rows[i:i + 4])
        if all(17 <= x <= 23 for x in d):
            out.append([int(round(r)) for r in rows[i:i + 4]])
            i += 4
        else:
            i += 1
    return out


def analizar(g, lines):
    H, W = g.shape
    top, bot = lines[0], lines[3]
    dark = g < 200
    full = dark[top:bot + 1, :].mean(0)
    bars = [int(np.mean(c)) for c in clusters([x for x in range(W) if full[x] > 0.97])]
    zone = dark[bot + 14:bot + 44, :].mean(0)
    stems = [float(np.mean(c)) for c in clusters([x for x in range(W) if zone[x] > 0.8])]
    black = g < 110
    band = black[top - 12:bot + 12, :].copy()
    for b in bars:                                   # quitar barras
        band[:, max(0, b - 2):b + 3] = False
    lab, n = ndimage.label(band)
    glifos = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        ys, xs = sl
        h, w = ys.stop - ys.start, xs.stop - xs.start
        cy = ys.start + top - 12 + h / 2
        if h < 9 or h > 30:                          # ligaduras (planas) y ruido fuera
            continue
        s = int(np.argmin([abs(cy - L) for L in lines]))
        if abs(cy - lines[s]) > 7:
            continue
        crop = (lab[ys, xs] == i)
        glifos.append(dict(cuerda=3 - s, x0=int(xs.start), x1=int(xs.stop), y0=int(ys.start + top - 12),
                           y1=int(ys.stop + top - 12), area=int(crop.sum())))
    glifos.sort(key=lambda d: d["x0"])
    return dict(lines=lines, bars=bars, stems=stems, glifos=glifos)


def agrupar(gl):
    """Une componentes de la misma cuerda separados por <= 3 px (10, (1), X en dos trazos)."""
    out = []
    for d in gl:
        prev = next((o for o in reversed(out) if o["cuerda"] == d["cuerda"]), None)
        if prev and d["x0"] - prev["x1"] <= 3:
            prev["x1"] = max(prev["x1"], d["x1"]); prev["y0"] = min(prev["y0"], d["y0"])
            prev["y1"] = max(prev["y1"], d["y1"]); prev["area"] += d["area"]; prev["partes"] += 1
        else:
            out.append(dict(d, partes=1))
    return out


res = []
for pg in (1, 2, 3):
    g = np.array(Image.open(f"{S}/p-{pg}.png").convert("L")).astype(int)
    cand = sistemas(g)
    for lines in cand:
        a = analizar(g, lines)
        if not a["bars"]:
            alt = [l + (lines[1] - lines[0]) * 0 for l in lines]
            sh = lines[1] - lines[0]
            a = analizar(g, [l + sh for l in lines])     # grupo corrido una linea
        a["glifos"] = agrupar(a["glifos"])
        st = a["stems"]
        a["glifos"] = [d for d in a["glifos"] if st and min(abs((d["x0"] + d["x1"]) / 2 - x) for x in st) <= 14
                       or not st]
        a["page"] = pg
        res.append(a)
        print(pg, lines, "barras", len(a["bars"]), "plicas", len(a["stems"]), "glifos", len(a["glifos"]))
json.dump(res, open(f"{S}/sistemas.json", "w"))
