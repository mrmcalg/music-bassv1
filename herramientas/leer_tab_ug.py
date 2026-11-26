"""Lee una tab oficial de Ultimate Guitar (PDF exportado, sin capa de texto) y la pasa al formato de
referencia de las mediciones (`referencia.json`). Solo lee; no usa nada de la app.

    .venv\\Scripts\\python.exe herramientas/leer_tab_ug.py <tab.pdf> <salida.json> [--afinacion E A D G]

Sin nada escrito a mano para una cancion: ni etiquetas de cifras, ni compases por sistema, ni compases
leidos a mano. Lo que no sabe leer lo deja en "avisos" (y no lo inventa).

Notacion que entiende (ver `recursos online/recursos tab teoria.md` y `como leer un tab.md`):
- Cifras (trastes 0-24), X (nota muerta) y numeros entre parentesis (nota ligada: suena, sin ataque).
- Notas apiladas en la misma plica: suenan a la vez (dobles cuerdas): una entrada por nota.
- Ritmo bajo la tab: plica alta = negra; con 1 barra o bandera = corchea; con 2 = semicorchea;
  plica corta = blanca; sin plica = redonda; punto a la derecha = puntillo (x1.5).
- Plica sin cifra encima: continuacion ligada de la nota anterior (ataque False).
- Silencios dentro de la tab: de negra, de corchea y de semicorchea (dos puntos apilados), con
  puntillo (x1.5).
- Rayas diagonales entre dos notas: slide (`tecnica: "slide"` en la nota de llegada).
Compas: el de la indicacion de la tab (cifras grandes sobre el pentagrama, `ug_compases.npz`); 4/4 hasta
la primera. `pos` cuenta corcheas desde el principio con el largo real de cada compas; fuera de 4/4 cada
evento lleva `largo_compas`. Si un compas no suma su largo, va a "avisos".

Salida: lista de eventos {compas, pos (corcheas desde el compas 1), dur (corcheas), ataque, cuerda,
traste, midi, silencio, tecnica}. `cuerda` 0 = la mas grave. Compatible con
herramientas/medir_tab_referencia.py y herramientas/evaluar_a_ciegas.py.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

PPP = 200                         # el banco de plantillas esta hecho a esta resolucion
PLANTILLAS = Path(__file__).parent / "ug_plantillas.npz"
PLANTILLAS_COMPAS = Path(__file__).parent / "ug_compases.npz"   # cifras de la indicacion de compas
DENOMINADORES = {"1", "2", "4", "8", "16", "32"}
NOTAS = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
OCTAVA_BAJO = {"E": 1, "F": 1, "F#": 1, "G": 1, "D": 1, "D#": 1, "C": 1, "C#": 1, "B": 0, "A": 1, "A#": 1, "G#": 1}
NEGRO, TINTA = 110, 200           # umbrales de gris: cifras (negro) y trazos del ritmo (una plica
                                  # entre dos columnas de pixeles queda gris claro en las dos)
SILENCIOS = {"r4": 2.0, "r8": 1.0, "r16": 0.5}   # silencios dentro de la tab y su duracion en corcheas
DIST_MAX = 0.45                   # distancia maxima a una plantilla; mas lejos: glifo desconocido


# ---------------------------------------------------------------- imagen
def render(pdf: Path, carpeta: Path):
    exe = shutil.which("pdftoppm")
    if not exe:
        sys.exit("Falta pdftoppm (poppler) en el PATH.")
    subprocess.run([exe, "-r", str(PPP), "-png", str(pdf), str(carpeta / "p")], check=True)
    return sorted(carpeta.glob("p-*.png"), key=lambda p: int(p.stem.split("-")[1]))


def _grupos(idx, gap=1):
    out = []
    for v in idx:
        if out and v - out[-1][-1] <= gap:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def sistemas(g):
    """Pentagramas de tab de 4 lineas: [y de cada linea], de arriba abajo."""
    frac = (g < 235).mean(1)
    filas = [float(np.mean(c)) for c in _grupos([y for y in range(len(frac)) if frac[y] > 0.5])]
    out, i = [], 0
    while i + 3 < len(filas):
        d = np.diff(filas[i:i + 4])
        L = [int(round(f)) for f in filas[i:i + 4]]
        # una fila de barras del ritmo puede caer justo antes de la tab, al mismo paso que sus lineas:
        # el grupo de 4 solo vale si tiene barras de compas (columnas oscuras de la 1a a la 4a linea)
        if all(17 <= x <= 23 for x in d) and ((g[L[0]:L[3] + 1, :] < 200).mean(0) > 0.9).any():
            out.append(L)
            i += 4
        else:
            i += 1
    return out


def barras(g, L):
    """x de las barras de compas: columnas oscuras de la primera a la ultima linea, mas el principio y
    el final de las lineas (el principio de un sistema no siempre lleva barra)."""
    full = (g[L[0]:L[3] + 1, :] < 200).mean(0)
    xs = [int(np.mean(c)) for c in _grupos([x for x in range(g.shape[1]) if full[x] > 0.9])]
    if not xs:                    # sin ninguna barra: no es una tab (p. ej. las barras del ritmo)
        return []
    xs = [x for i, x in enumerate(xs) if i == 0 or x - xs[i - 1] > 15]     # doble barra = una
    linea = np.where((g[L[1] - 1:L[1] + 2, :] < 235).any(0) & (g[L[2] - 1:L[2] + 2, :] < 235).any(0))[0]
    if len(linea):
        ini, fin = int(linea.min()), int(linea.max())
        if not xs or xs[0] - ini > 25:
            xs.insert(0, ini)
        if fin - xs[-1] > 25:
            xs.append(fin)
    return xs


# ---------------------------------------------------------------- glifos dentro de la tab
class Clasificador:
    def __init__(self, ruta=PLANTILLAS):
        z = np.load(ruta)
        m, e, hw = z["masks"], z["etiquetas"], z["hw"]
        clave = np.concatenate([m.reshape(len(m), -1), hw], axis=1)
        _u, idx = np.unique(clave, axis=0, return_index=True)       # plantillas repetidas fuera
        self.m, self.e, self.hw = m[idx].astype(float), e[idx], hw[idx]
        self.suma = np.maximum(1.0, self.m.sum((1, 2)))

    @staticmethod
    def _norm(mask):
        T = np.zeros((32, 40))
        T[:min(32, mask.shape[0]), :min(40, mask.shape[1])] = mask[:32, :40]
        return T

    def __call__(self, mask):
        """(etiqueta, distancia): la plantilla mas parecida (desplazando +-1 px). '?' si ninguna se parece."""
        t = self._norm(mask.astype(float))
        h, w = mask.shape
        cand = np.where((np.abs(self.hw[:, 0] - h) <= 2) & (np.abs(self.hw[:, 1] - w) <= 3))[0]
        if not len(cand):
            return "?", 9.0
        movs = np.stack([np.roll(np.roll(t, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
        d = np.abs(self.m[cand][:, None] - movs[None]).sum((2, 3)).min(1) / self.suma[cand]
        i = int(np.argmin(d))
        return (str(self.e[cand[i]]), float(d[i])) if d[i] <= DIST_MAX else ("?", float(d[i]))


def glifos(g, L, xbarras, clasif):
    """Componentes negros en la banda de la tab, clasificados. Une cifras contiguas (10, 15...) y
    parentesis con su cifra. Devuelve [{x, linea, traste | silencio | desconocido, ...}] y los trazos
    largos (arcos y slides)."""
    top, bot = L[0], L[3]
    y0 = top - 14
    banda = (g[y0:bot + 14, :] < NEGRO)
    for x in xbarras:
        banda[:, max(0, x - 1):x + 2] = False
    lab, _n = ndimage.label(banda)
    simbolos, trazos, finos, puntos, pequenos = [], [], [], [], []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        ys, xs = sl
        h, w = ys.stop - ys.start, xs.stop - xs.start
        m = lab[ys, xs] == i
        cy = ys.start + y0 + h / 2
        caja = dict(x0=int(xs.start), x1=int(xs.stop), y0=int(ys.start + y0), y1=int(ys.stop + y0), cy=float(cy))
        if 11 <= h <= 34 and w <= 24:
            etq, d = clasif(m)
            if etq in ("clave", "otro"):
                continue
            s = int(np.argmin([abs(cy - l) for l in L]))
            simbolos.append(dict(caja, linea=s, etq=etq, dist=d))
        elif 8 <= h <= 20 and w <= 3:
            finos.append(caja)                         # parentesis finos (gris: solo el centro pasa)
        elif 5 <= h <= 9 and 6 <= w <= 14 and m[:, :8].mean() >= 0.55:
            puntos.append(caja)                        # punto de un silencio de corchea
        elif 3 <= h <= 6 and 3 <= w <= 6 and m.mean() >= 0.6:
            pequenos.append(caja)                      # puntillo de un silencio (Hotel California: 4x4 px)
        elif w > 18 and h >= 3:
            trazos.append(dict(caja, relleno=float(m.mean()), fila_max=float(m.mean(1).max()),
                               grueso=int((m.mean(1) > 0.9).sum())))
    # silencio de corchea: el palo inclinado es gris y se parte con la linea de la tab; el punto (una
    # mancha de ~7x8 px dentro de la tab, mas baja que una cifra) queda entero. Si la plantilla ya vio
    # el silencio entero, no se cuenta dos veces.
    for q in puntos:
        if not any(o["etq"] == "r8" and o["x0"] - 4 <= q["x0"] <= o["x1"] for o in simbolos):
            s = int(np.argmin([abs(q["cy"] - l) for l in L]))
            simbolos.append(dict(q, x1=q["x1"] + 5, linea=s, etq="r8", dist=0.0, punto=True))
    # silencio de semicorchea: como el de corchea pero con dos puntos, uno debajo y algo a la izquierda
    # del otro (Hotel California: 12-13 px de alto entre puntos, 3 px a la izquierda). Un silencio con
    # dos puntos a 9-18 px en vertical es de semicorchea. El punto de arriba puede quedar pegado al palo:
    # entonces la plantilla ve un r8 entero y su punto esta arriba de la caja (y0 + 4).
    for o in simbolos:
        if o["etq"] != "r8":
            continue
        cerca = [q["cy"] for q in puntos if o["x0"] - 8 <= q["x0"] <= o["x1"] + 4]
        if not o.get("punto"):
            cerca.append(o["y0"] + 4)
        if any(9 <= abs(a - b) <= 18 for i, a in enumerate(cerca) for b in cerca[i + 1:]):
            o["etq"] = "r16"
    simbolos.sort(key=lambda s: s["x0"])
    # unir piezas de la misma linea separadas por <= 7 px: "1"+"0" = 10, "(" + "5" + ")" = (5)
    out = []
    for s in simbolos:
        if s["etq"] in SILENCIOS:
            if out and out[-1]["etq"] in SILENCIOS and s["x0"] - out[-1]["x1"] <= 6:
                out[-1]["x1"] = max(out[-1]["x1"], s["x1"])   # silencio partido en dos trozos
                # un trozo visto como r8 (el palo) y otro como r16 (los dos puntos): vale el mas corto
                if SILENCIOS[s["etq"]] < SILENCIOS[out[-1]["etq"]]:
                    out[-1]["etq"] = s["etq"]
                    out[-1]["partes"] = [s["etq"]]
                continue
            out.append(dict(s, partes=[s["etq"]]))
            continue
        prev = next((o for o in reversed(out) if o["linea"] == s["linea"] and o["etq"] not in SILENCIOS), None)
        if prev and s["x0"] - prev["x1"] <= 7:
            prev["x1"] = s["x1"]
            prev["partes"].append(s["etq"])
            prev["dist"] = max(prev["dist"], s["dist"])
        else:
            out.append(dict(s, partes=[s["etq"]]))
    notas, parentesis = [], []
    for o in out:
        p = o["partes"]
        x = (o["x0"] + o["x1"]) / 2
        if p[0] in SILENCIOS:
            # puntillo: mancha pequena a 3-12 px a la derecha del silencio, a su altura
            pt = any(3 <= q["x0"] - o["x1"] <= 12 and o["y0"] - 4 <= q["cy"] <= o["y1"] + 4 for q in pequenos)
            notas.append(dict(x=x, silencio=p[0], linea=o["linea"], puntillo=pt))
            continue
        cuerpo = [c for c in p if c not in "()"]
        if not cuerpo:                                 # parentesis alto que abarca un acorde ligado
            parentesis.append(o)
            continue
        if "?" in cuerpo or ("X" in cuerpo and len(cuerpo) > 1) or                 (cuerpo != ["X"] and not all(c.isdigit() for c in cuerpo)):
            notas.append(dict(x=x, desconocido="".join(p), linea=o["linea"]))
            continue
        # nota ligada: entre parentesis (gruesos, ya en p, o finos a los dos lados)
        par = "(" in p or ")" in p or (
            any(0 <= o["x0"] - f["x1"] <= 8 and f["y0"] <= o["cy"] <= f["y1"] for f in finos)
            and any(0 <= f["x0"] - o["x1"] <= 8 and f["y0"] <= o["cy"] <= f["y1"] for f in finos))
        notas.append(dict(x=x, x0=o["x0"], x1=o["x1"], cy=o["cy"], linea=o["linea"], traste="".join(cuerpo),
                          ligada=par, dist=o["dist"]))
    for o in parentesis:
        for n in notas:
            if "traste" in n and (0 <= o["x0"] - n["x1"] <= 8 or 0 <= n["x0"] - o["x1"] <= 8):
                n["ligada"] = True
    _arcos(notas, trazos, xbarras)
    _slides(g, L, xbarras, notas)
    return notas, trazos


def _slides(g, L, xbarras, notas):
    """Slide: raya diagonal entre dos notas seguidas de la misma cuerda, que cruza la linea. Entre las
    dos notas, en la franja de la linea (sin las filas de la linea ni las barras de compas), una linea
    vacia no tiene tinta y un arco de ligadura va por encima de la franja; una raya diagonal deja
    tinta en al menos 8 filas distintas. La nota de llegada lleva tecnica "slide"."""
    con = sorted((n for n in notas if "traste" in n), key=lambda n: n["x"])
    for i, b in enumerate(con):
        a = next((a for a in reversed(con[:i]) if a["linea"] == b["linea"]), None)
        if a is None or not 0 < b["x0"] - a["x1"] <= 160:
            continue
        x0, x1 = a["x1"] + 3, b["x0"] - 3
        ly = L[b["linea"]]
        y0, y1 = ly - 11, ly + 12
        zona = g[y0:y1, x0:x1] < 150
        zona[ly - y0 - 1:ly - y0 + 2, :] = False
        for xb in xbarras:
            if x0 <= xb < x1:
                zona[:, max(0, xb - x0 - 2):xb - x0 + 3] = False
        filas = np.where(zona.any(1))[0]
        if len(filas) < 8 or zona.sum() < 15:
            continue
        # la raya atraviesa la linea: tinta justo encima y justo debajo, en columnas vecinas (dos arcos,
        # uno encima y otro debajo, no se tocan en la linea)
        c = ly - y0
        enc = np.where(zona[c - 5:c - 1].any(0))[0]
        deb = np.where(zona[c + 2:c + 6].any(0))[0]
        # 16: el cruce puede caer sobre una barra de compas, que se tapa (5 columnas) y la raya es tendida
        if not len(enc) or not len(deb) or np.abs(enc[:, None] - deb[None, :]).min() > 16:
            continue
        # y es recta: filas y columnas de la tinta muy correlacionadas. Columnas por fila: un arco plano
        # tiene muchas; una raya, las de su pendiente (crece con la distancia entre las notas) mas el trazo
        ys, xs = np.where(zona)
        ancho = np.median([np.ptp(xs[ys == y]) + 1 for y in np.unique(ys)])
        if len(set(xs)) > 1 and abs(np.corrcoef(ys, xs)[0, 1]) >= 0.8 and ancho <= max(9, 3 + (x1 - x0) / 8):
            b["tecnica"] = "slide"                         # una raya recta manda sobre un arco leido como h/p


def _raya_al_final(g, L, xbarras, notas):
    """Cuerdas cuyo renglon termina en un trozo de raya de slide ("10\\" y el salto de linea): entre la
    ultima nota y el final del renglon, poco hueco y un trazo corto y recto. La nota de llegada es la
    primera de esa cuerda en el renglon siguiente. Umbrales vistos en The Strokes (trozos de 16-28 px,
    5-6 filas, corr >= 0.89; el resto, corr <= 0.32); en Odisseo no hay ninguno."""
    out = set()
    con = sorted((n for n in notas if "traste" in n), key=lambda n: n["x"])
    for li, ly in enumerate(L):
        b = next((n for n in reversed(con) if n["linea"] == li), None)
        if b is None:
            continue
        x0, x1 = b["x1"] + 3, xbarras[-1] - 3
        if not 4 <= x1 - x0 <= 40:
            continue
        y0 = ly - 11
        zona = g[y0:ly + 12, x0:x1] < 150
        zona[ly - y0 - 1:ly - y0 + 2, :] = False
        ys, xs = np.where(zona)
        if len(np.unique(ys)) >= 5 and len(set(xs)) > 1 and abs(np.corrcoef(ys, xs)[0, 1]) >= 0.85:
            out.add(li)
    return out


def _arcos(notas, trazos, xbarras):
    """Arcos sobre la tab (trazos anchos y bajos). Un arco que une dos notas de la misma cuerda:
    mismo traste = ligadura (la segunda no se ataca); otro traste = ligado (hammer-on si sube,
    pull-off si baja). La barra de compas corta el arco en dos: se vuelven a unir."""
    arcos = sorted((dict(t) for t in trazos if t["y1"] - t["y0"] <= 14), key=lambda t: t["x0"])
    unidos = []
    for t in arcos:
        u = unidos[-1] if unidos else None
        if u and any(abs(u["x1"] - xb) <= 4 and abs(t["x0"] - xb) <= 6 for xb in xbarras)                 and abs(t["y0"] - u["y0"]) <= 8:
            u["x1"] = t["x1"]
            u["y1"] = max(u["y1"], t["y1"])
            continue
        unidos.append(t)
    con = [n for n in notas if "traste" in n]
    for t in unidos:
        if t["x1"] - t["x0"] < 20:
            continue
        ini = [n for n in con if -16 <= t["x0"] - n["x1"] <= 26]      # el arco sale un poco despues de la cifra
        # si el arco acaba en una barra, el trozo de despues es demasiado corto para verlo: la nota de
        # llegada puede estar hasta 40 px mas alla
        corte = any(abs(t["x1"] - xb) <= 4 for xb in xbarras)
        fin = [n for n in con if -16 <= n["x0"] - t["x1"] <= (40 if corte else 16)]
        for a in ini:
            b = next((b for b in fin if b["linea"] == a["linea"] and b["x"] > a["x"]), None)
            if b is None or not (t["y0"] - 12 <= max(a["cy"], b["cy"]) and min(a["cy"], b["cy"]) <= t["y1"] + 26):
                continue
            if b["traste"] == a["traste"]:
                b["ligada"] = True
            elif b["traste"] != "X" and a["traste"] != "X":
                b["tecnica"] = "hammer-on" if int(b["traste"]) > int(a["traste"]) else "pull-off"


# ---------------------------------------------------------------- ritmo bajo la tab
def plicas(g, L):
    """Plicas bajo la tab: [{x, alta, corcheas}] con la duracion en corcheas."""
    bot = L[3]
    za, zb = bot + 5, bot + 58          # debajo queda la letra
    z = g[za:zb, :] < TINTA
    H, W = z.shape
    corridas = []
    for x in range(W):
        col = z[:, x]
        mejor, s = (0, 0, 0), None
        for y in range(H + 1):
            v = col[y] if y < H else False
            if v and s is None:
                s = y
            if not v and s is not None:
                if y - s > mejor[0]:
                    mejor = (y - s, s, y)
                s = None
        if mejor[0] >= 12:
            corridas.append((x, mejor[1], mejor[2]))
    cols = []
    for r in corridas:
        if cols and r[0] - cols[-1][-1][0] <= 1:
            cols[-1].append(r)
        else:
            cols.append([r])
    crudas = [dict(x=float(np.mean([r[0] for r in c])), top=min(r[1] for r in c), bot=max(r[2] for r in c))
              for c in cols]
    if not crudas:
        return []
    alto = max(c["bot"] - c["top"] for c in crudas)
    out = []
    for c in crudas:
        largo = c["bot"] - c["top"]
        # trozo de bandera (arriba o abajo): trazo corto pegado a la derecha de una plica alta
        madre = next((o for o in reversed(out) if o["alta"] and 4 <= c["x"] - o["x"] <= 18), None)
        if madre and largo < 0.75 * alto:
            continue
        alta = largo >= 0.75 * alto
        # nota de adorno (Sparks): plica corta cruzada por una raya diagonal que la parte en dos trozos.
        # Fila con un tramo seguido de >= 8 px que toca la plica, lejos de su final (no es una barra).
        # El adorno no dura nada en el compas: su plica no cuenta.
        if not alta:
            x = int(round(c["x"]))
            for y in range(max(0, c["top"]), max(0, c["bot"] - 6)):
                fila = z[y, max(0, x - 12):min(W, x + 13)]
                xs_ = np.where(fila)[0]
                if len(xs_) and any(len(r) >= 8 and r[0] <= 12 + 2 and r[-1] >= 12 - 2
                                    for r in _grupos(list(xs_))):
                    c["adorno"] = True
                    break
            if c.get("adorno") or any(o.get("adorno") and abs(o["x"] - c["x"]) <= 12 for o in out):
                out.append(dict(x=c["x"], top=c["top"], bot=c["bot"], alta=False, adorno=True))
                continue
        out.append(dict(x=c["x"], top=c["top"], bot=c["bot"], alta=alta))
    for p in out:
        x, b, t = int(round(p["x"])), p["bot"], p["top"]
        # barras de agrupacion: bandas abajo que siguen al menos 16 px hacia otra plica
        barr = 0
        for a, c in ((max(0, x - 24), max(0, x - 4)), (min(W, x + 4), min(W, x + 24))):
            filas = [y for y in range(max(0, b - 16), min(H, b + 1)) if z[y, a:c].sum() >= 16]
            barr = max(barr, len(_grupos(filas)))
        # barra corta de semicorchea pegada a esta plica (Scar Tissue: 14 px, 10 px encima de la barra
        # principal): tramo seguido de >= 8 px que sale de la plica. Solo suma un nivel si la plica ya
        # tiene la barra principal.
        if barr == 1:
            def tramo(y, paso):
                n, xx = 0, x + 3 * paso
                while 0 <= xx < W and z[y, xx]:
                    n += 1
                    xx += paso
                return n
            filas = [y for y in range(max(0, b - 16), min(H, b + 1)) if max(tramo(y, -1), tramo(y, 1)) >= 8]
            barr = max(barr, len(_grupos(filas)))
        p["barras"] = barr
        # banderas (sin barras): cada una cruza una vez la columna a 5 px de la plica (ni la curva de
        # la bandera ni el puntillo la cruzan dos veces)
        col = [y for y in range(max(0, t), min(H, b + 1)) if z[y, min(x + 5, W - 1)]]
        p["banderas"] = 0 if barr or not p["alta"] else min(2, len(_grupos(col, gap=3)))
        # puntillo: mancha pequena a la derecha, sin tocar la plica
        zona = z[max(0, p["top"]):min(H, b + 1), x + 4:x + 22]
        lab, n = ndimage.label(zona)
        def es_punto(i):
            m = lab == i
            return (12 <= m.sum() <= 45 and not m[:, -2:].any()
                    and 4 <= m.any(1).sum() <= 8 and 4 <= m.any(0).sum() <= 8)
        # con barras, el punto va encima de ellas (Scar Tissue: 25 px por encima de la barra principal):
        # solo vale una mancha que acaba antes de la zona de las barras (16 px sobre el final de la plica)
        fin_zona = b - 16 - max(0, p["top"])
        p["puntillo"] = any(es_punto(i) and (not barr or np.where((lab == i).any(1))[0].max() < fin_zona)
                            for i in range(1, n + 1)) and not p["banderas"]
        if not p["alta"]:
            d = 4.0
        else:
            k = max(p["banderas"], barr)
            d = {0: 2.0, 1: 1.0, 2: 0.5}.get(k, 0.25)
        p["corcheas"] = d * (1.5 if p["puntillo"] else 1.0)
    return [p for p in out if not p.get("adorno")]          # los adornos no duran nada


# ---------------------------------------------------------------- indicacion de compas
class CifrasCompas:
    """Cifras grandes de la indicacion de compas (otra fuente que los trastes). Banco hecho a ojo con las
    tabs de 2026-11-25 (1, 2, 4, 6, 8); una cifra que no se parece a ninguna no se adivina."""
    def __init__(self, ruta=PLANTILLAS_COMPAS):
        z = np.load(ruta)
        self.m, self.e, self.w = z["masks"], z["etiquetas"], z["anchos"]

    def __call__(self, mask):
        r, c = np.where(mask.any(1))[0], np.where(mask.any(0))[0]
        if not len(r):
            return None
        mask = mask[r[0]:r[-1] + 1, c[0]:c[-1] + 1]
        t = np.array(Image.fromarray((mask * 255).astype(np.uint8)).resize((16, 24))) > 127
        cand = np.abs(self.w - mask.shape[1]) <= 4
        if not cand.any():
            return None
        d = (self.m[cand] != t[None]).mean((1, 2))
        i = int(np.argmin(d))
        return str(self.e[cand][i]) if d[i] <= 0.15 else None


def indicaciones(g, L, xbarras, cifras):
    """Indicaciones de compas del renglon: [(x, num, den)] (num/den None si no se reconocen). Son cifras
    que ocupan todo el pentagrama (40-60 px de alto) justo despues de una barra (o de la clave TAB al
    empezar el renglon): numerador arriba, denominador abajo; "11/16" son dos columnas."""
    y0 = L[0] - 6
    banda = g[y0:L[3] + 6, :] < NEGRO
    lab, _n = ndimage.label(banda)
    mid = (L[0] + L[3]) / 2 - y0
    cols = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        ys, xs = sl
        h, w = ys.stop - ys.start, xs.stop - xs.start
        if not (40 <= h <= 60 and 8 <= w <= 30):
            continue
        if not any(4 <= xs.start - xb <= 50 for xb in xbarras):
            continue
        m = lab[ys, xs] == i
        filas = m.sum(1)
        c = int(mid - ys.start)
        lo, hi = max(1, c - 6), min(h - 1, c + 6)
        corte = lo + int(np.argmin(filas[lo:hi]))
        cols.append(dict(x0=xs.start, x1=xs.stop, num=cifras(m[:corte]), den=cifras(m[corte:])))
    cols.sort(key=lambda c: c["x0"])
    out = []
    for c in cols:
        if out and c["x0"] - out[-1]["x1"] <= 8:
            out[-1]["cols"].append(c)
            out[-1]["x1"] = c["x1"]
        else:
            out.append(dict(x0=c["x0"], x1=c["x1"], cols=[c]))
    res = []
    for o in out:
        num = [c["num"] for c in o["cols"]]
        den = [c["den"] for c in o["cols"]]
        ok = all(num) and all(den) and "".join(den) in DENOMINADORES
        res.append((o["x0"], int("".join(num)) if ok else None, int("".join(den)) if ok else None))
    return res


# ---------------------------------------------------------------- compases
def leer(pdf: Path, afinacion=("E", "A", "D", "G")):
    abiertas = []
    for i, n in enumerate(afinacion):
        base = 12 * (OCTAVA_BAJO.get(n, 1) + 1) + NOTAS[n]
        while abiertas and base <= abiertas[-1]:
            base += 12
        abiertas.append(base)
    clasif = Clasificador()
    cifras = CifrasCompas()
    eventos, avisos, compas = [], [], 1
    largo, inicio = 8.0, 0.0               # corcheas por compas (4/4 hasta que la tab diga otra cosa)
    metros = {}
    pendientes = set()                     # cuerdas con un slide que sigue en el renglon siguiente
    with tempfile.TemporaryDirectory(prefix="ug_") as tmp:
        for pag in render(pdf, Path(tmp)):
            g = np.array(Image.open(pag).convert("L")).astype(int)
            for L in sistemas(g):
                xb = barras(g, L)
                if len(xb) < 2:
                    continue
                notas, trazos = glifos(g, L, xb, clasif)
                for li in pendientes:
                    b = min((n for n in notas if "traste" in n and n["linea"] == li), key=lambda n: n["x"],
                            default=None)
                    if b is not None:
                        b["tecnica"] = "slide"
                pendientes = _raya_al_final(g, L, xb, notas)
                pls = plicas(g, L)
                ind = indicaciones(g, L, xb, cifras)
                for a, b in zip(xb[:-1], xb[1:]):
                    for x, num, den in ind:
                        if a <= x < b:
                            if num is None:
                                avisos.append(f"c.{compas}: indicacion de compas no reconocida; sigue {largo:g} corcheas")
                            else:
                                largo = num * 8.0 / den
                    ev, av = _compas(compas, a, b, notas, pls, trazos, L, abiertas, inicio, largo)
                    eventos += ev
                    avisos += av
                    metros[largo] = metros.get(largo, 0) + 1
                    compas += 1
                    inicio += largo
    leer.metros = metros
    return eventos, avisos, compas - 1


def _compas(compas, xa, xb, notas, pls, trazos, L, abiertas, inicio=None, largo=8.0):
    """Eventos de un compas que empieza en la corchea `inicio` y dura `largo` corcheas."""
    if inicio is None:
        inicio = (compas - 1) * 8.0
    avisos = []
    ns = [n for n in notas if xa < n["x"] < xb]
    ps = [p for p in pls if xa < p["x"] < xb]
    # instantes del compas: plicas y silencios, por x
    tiempos = [dict(x=p["x"], dur=p["corcheas"], notas=[], plica=True) for p in ps]
    for n in ns:
        if "silencio" in n:
            tiempos.append(dict(x=n["x"], dur=SILENCIOS[n["silencio"]] * (1.5 if n.get("puntillo") else 1.0),
                                notas=[], plica=False,
                                silencio=True))
    tiempos.sort(key=lambda t: t["x"])
    for n in ns:
        if "silencio" in n:
            continue
        if "desconocido" in n:
            avisos.append(f"c.{compas}: glifo no reconocido '{n['desconocido']}' en la cuerda {3 - n['linea']}")
            continue
        cerca = [t for t in tiempos if t["plica"]]
        if cerca:
            t = min(cerca, key=lambda t: abs(t["x"] - n["x"]))
            if abs(t["x"] - n["x"]) > 14:
                avisos.append(f"c.{compas}: nota {n['traste']} sin plica debajo (se pega a la mas cercana)")
            t["notas"].append(n)
        else:                                            # compas sin plicas: redonda
            t = next((t for t in tiempos if not t["plica"] and not t.get("silencio") and abs(t["x"] - n["x"]) <= 14), None)
            if t is None:
                t = dict(x=n["x"], dur=largo, notas=[], plica=False)
                tiempos.append(t)
                tiempos.sort(key=lambda t: t["x"])
            t["notas"].append(n)
    total = sum(t["dur"] for t in tiempos)
    if any(xa < tr["x0"] and tr["x1"] < xb and tr["grueso"] >= 5 and tr["x1"] - tr["x0"] >= 40 for tr in trazos):
        avisos.append(f"c.{compas}: silencio de varios compases (barra gruesa); el numero de encima no se lee "
                      f"y cuenta como 1 compas: los siguientes quedan corridos")
    if not tiempos:
        ev = dict(compas=compas, pos=inicio, dur=largo, ataque=False, silencio=True)
        if largo != 8.0:
            ev["largo_compas"] = largo
        return [ev], avisos
    if abs(total - largo) > 1e-6:
        avisos.append(f"c.{compas}: suma {total:g} corcheas en vez de {largo:g} ({len(tiempos)} tiempos)")
    eventos, pos = [], inicio
    for t in tiempos:
        if t.get("silencio"):
            eventos.append(dict(compas=compas, pos=pos, dur=t["dur"], ataque=False, silencio=True))
        elif not t["notas"]:                             # plica sin cifra: sigue sonando la anterior
            eventos.append(dict(compas=compas, pos=pos, dur=t["dur"], ataque=False))
        else:
            for n in sorted(t["notas"], key=lambda n: -n["linea"]):
                cuerda = 3 - n["linea"]
                e = dict(compas=compas, pos=pos, dur=t["dur"], ataque=not n["ligada"], cuerda=cuerda,
                         traste=n["traste"],
                         midi=None if n["traste"] == "X" else abiertas[cuerda] + int(n["traste"]))
                if n.get("tecnica"):
                    e["tecnica"] = n["tecnica"]
                eventos.append(e)
        # relleno por corchea dentro de las notas largas: la medicion busca la posicion mas cercana
        for k in range(1, int(np.ceil(t["dur"] - 1e-9))):
            eventos.append(dict(compas=compas, pos=pos + k, dur=0.0, ataque=False, silencio=bool(t.get("silencio"))))
        pos += t["dur"]
    if largo != 8.0:                     # solo fuera de 4/4: las tabs en 4/4 salen igual que antes
        for e in eventos:
            e["largo_compas"] = largo
    return eventos, avisos


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pdf", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--afinacion", nargs=4, default=["E", "A", "D", "G"])
    a = ap.parse_args()
    eventos, avisos, n = leer(a.pdf, a.afinacion)
    a.salida.write_text(json.dumps(eventos, ensure_ascii=False, indent=0), encoding="utf-8")
    at = [e for e in eventos if e["ataque"]]
    print(f"compases {n}, eventos {len(eventos)}, ataques {len(at)} (X {sum(e.get('traste') == 'X' for e in at)}), "
          f"posiciones con dobles cuerdas {sum(1 for v in np.unique([e['pos'] for e in at], return_counts=True)[1] if v > 1)}, "
          f"slides {sum(e.get('tecnica') == 'slide' for e in eventos)}, avisos {len(avisos)}")
    print("  compases por largo (corcheas):", {f"{k:g}": v for k, v in sorted(leer.metros.items())})
    for x in avisos:
        print("  aviso:", x)


if __name__ == "__main__":
    main()
