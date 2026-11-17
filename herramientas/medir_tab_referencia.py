"""Mide la tab de la app contra una tab oficial leida por posiciones (solo mide; no cambia nada).

    .venv\\Scripts\\python.exe herramientas/medir_tab_referencia.py <proyecto> <corridas.json> <referencia.json> <validacion.json> <salida.json>

<proyecto>: carpeta del proyecto (project.json: la tab que dio la app y sus parametros).
<corridas.json>: de herramientas/rastrear_notas.py corridas.
<referencia.json>: tab oficial por posiciones (formato de herramientas/validar_umbral_ataque.py).
<validacion.json>: de validar_umbral_ataque.py; de ahi sale la alineacion (bpm, T_compas1).

Variantes: la tab de project.json y build_result rehecho desde las corridas con los parametros de la
auto-mejora de ese proyecto, con y sin el arreglo del consenso (recorte de cola) y con min_len 0.04 y
0.08. "Sin arreglo" usa una copia de consensus_notes sin el bloque del recorte.

Emparejado uno a uno (+-70 ms) entre las notas de la tab (inicio real, de result["times"]) y los
ataques de la referencia, por orden: misma altura, otra octava, nota muerta X, otra nota.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
TOL = 0.07


def consenso_sin_arreglo(runs, min_votes=pipeline.CONSENSUS_MIN_VOTES, tol=pipeline.CONSENSUS_TOL):
    """consensus_notes sin el recorte de la cola (copia de la parte anterior al recorte)."""
    cands = sorted(((n[0], n[1], n[2], n[3], r) for r, notes in enumerate(runs) for n in notes),
                   key=lambda n: n[0])
    clusters = []
    for n in cands:
        for c in reversed(clusters[-60:]):
            if c[0][2] == n[2] and abs(n[0] - c[0][0]) <= tol and all(x[4] != n[4] for x in c):
                c.append(n)
                break
        else:
            clusters.append([n])
    out = []
    for c in clusters:
        if len({x[4] for x in c}) < min_votes:
            continue
        starts = sorted(x[0] for x in c)
        ends = sorted(x[1] for x in c)
        mid = len(c) // 2
        out.append((starts[mid], max(ends[mid], starts[mid]), c[0][2], float(np.mean([x[3] for x in c]))))
    out.sort(key=lambda n: n[0])
    return out


def notas_de_tab(r):
    """(inicio, midi) de cada nota de la tab final, con las dobles cuerdas."""
    out = []
    for mi, fila in enumerate(r["measures"]):
        for k, n in enumerate(fila):
            if not n:
                continue
            t = r["times"][mi][k][0] if r.get("times") and r["times"][mi][k] else None
            if t is None:
                continue
            out.append((t, pipeline.OPEN_MIDI[n[0]] + n[1]))
            ex = (r.get("extras") or [[None] * pipeline.SLOTS] * len(r["measures"]))[mi][k]
            if ex:
                out.append((t, pipeline.OPEN_MIDI[ex[0]] + ex[1]))
    return sorted(out)


def medir(notas, ref, T, P):
    ata = [e for e in ref if e["ataque"]]
    por_pos = {e["pos"]: e for e in ref}
    pares = []
    for a, e in enumerate(ata):
        te = T + e["pos"] * P
        for b, (t, m) in enumerate(notas):
            dt = t - te
            if abs(dt) > TOL:
                continue
            if e.get("midi") is None:
                clase = 2
            elif m == e["midi"]:
                clase = 0
            elif abs(m - e["midi"]) % 12 == 0:
                clase = 1
            else:
                clase = 3
            pares.append((clase, abs(dt), a, b))
    pares.sort()
    usa, usb, cuenta = set(), set(), {0: 0, 1: 0, 2: 0, 3: 0}
    for clase, _d, a, b in pares:
        if a in usa or b in usb:
            continue
        usa.add(a)
        usb.add(b)
        cuenta[clase] += 1
    con_altura = [a for a, e in enumerate(ata) if e.get("midi") is not None]
    x_idx = [a for a, e in enumerate(ata) if e.get("midi") is None]
    faltan = [ata[a] for a in con_altura if a not in usa]

    def sonando(p):
        q = p
        while q in por_pos and not por_pos[q]["ataque"]:
            if por_pos[q].get("silencio"):
                return None
            q = max((x for x in por_pos if x < q), default=None)
            if q is None:
                return None
        return por_pos.get(q)

    sobran = {"ligadura, misma altura (nota partida)": 0, "ligadura, otra altura": 0, "silencio": 0,
              "posicion ya ocupada (ataque doble)": 0, "fuera de la rejilla": 0, "fuera de la tab": 0}
    p_max = max(e["pos"] for e in ref)
    for b, (t, m) in enumerate(notas):
        if b in usb:
            continue
        p = (t - T) / P
        if p < -0.5 or p > p_max + 1:
            sobran["fuera de la tab"] += 1
            continue
        cerca = [q for q in por_pos if abs(T + q * P - t) <= TOL]
        if not cerca:
            sobran["fuera de la rejilla"] += 1
            continue
        q = min(cerca, key=lambda x: abs(T + x * P - t))
        e = por_pos[q]
        if e.get("silencio"):
            sobran["silencio"] += 1
        elif e["ataque"]:
            sobran["posicion ya ocupada (ataque doble)"] += 1
        else:
            s = sonando(q)
            sobran["ligadura, misma altura (nota partida)" if s and s.get("midi") == m else "ligadura, otra altura"] += 1
    fig = {"corchea": 0, "semicorchea": 0}
    for e in faltan:
        fig["semicorchea" if e.get("unidad") == 16 else "corchea"] += 1
    return dict(notas=len(notas), ref_con_altura=len(con_altura), coinciden=cuenta[0], otra_octava=cuenta[1],
                otra_nota=cuenta[3], faltan=len(faltan), faltan_por_figura=fig,
                x_total=len(x_idx), x_con_nota=cuenta[2], sobran=sum(sobran.values()), sobran_donde=sobran,
                faltan_lista=[(int(e["pos"] // 8) + 1, e["pos"] % 8, e["midi"]) for e in faltan])


def main(proyecto, ruta_corridas, ruta_ref, ruta_val, ruta_salida):
    proyecto = Path(proyecto)
    pj = json.loads((proyecto / "project.json").read_text(encoding="utf-8"))
    co = json.loads(Path(ruta_corridas).read_text(encoding="utf-8"))
    ref = json.loads(Path(ruta_ref).read_text(encoding="utf-8"))
    al = json.loads(Path(ruta_val).read_text(encoding="utf-8"))["alineacion"]
    T, P = al["T_compas1"], 60.0 / al["bpm"] / 2
    bass = Path(co["bass_wav"])
    if not bass.is_absolute():
        bass = REPO / bass
    y, sr = pipeline.load_mono(bass)
    runs = [[tuple(n) for n in co["corridas"][v]] for v in co["velocidades"]]
    p = dict(pj["result"]["selfimprove"]["params"])
    print("parametros de la auto-mejora:", p)

    res = {"app (project.json)": medir(notas_de_tab(pj["result"]), ref, T, P)}
    con_arreglo, _ = pipeline.consensus_notes(runs)
    sin_arreglo = consenso_sin_arreglo(runs)
    for nombre, cons in (("sin arreglo", sin_arreglo), ("con arreglo", con_arreglo)):
        for ml in (0.04, 0.08):
            r = pipeline.build_result(bass, cons, y, sr, bpm=p["bpm"], clean=p["clean"], min_amp=p["min_amp"],
                                      legato_ratio=p["legato_ratio"], min_len=ml)
            res[f"{nombre}, min_len {ml}"] = medir(notas_de_tab(r), ref, T, P)
            if nombre == "con arreglo" and ml == p["min_len"]:
                igual = notas_de_tab(r) == notas_de_tab(pj["result"])
                print(f"rehecho con arreglo y min_len {ml} igual a project.json: {igual}")
                res["_rehecho_igual_a_app"] = igual

    cols = ["notas", "coinciden", "otra_octava", "otra_nota", "faltan", "sobran", "x_con_nota"]
    print("variante".ljust(28), " ".join(c[:10].rjust(10) for c in cols))
    for k, v in res.items():
        if k.startswith("_"):
            continue
        print(k.ljust(28), " ".join(str(v[c]).rjust(10) for c in cols))
    for k, v in res.items():
        if not k.startswith("_"):
            print(k, "| sobran:", v["sobran_donde"], "| faltan:", v["faltan_por_figura"])
    Path(ruta_salida).write_text(json.dumps(dict(alineacion=al, parametros=p, variantes=res), ensure_ascii=False,
                                            indent=1), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 6:
        sys.exit(__doc__)
    main(*sys.argv[1:6])
