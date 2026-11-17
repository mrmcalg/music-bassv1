"""Prueba, sin tocar pipeline.py, la regla "unir una nota corta con la siguiente de la misma altura"
antes del filtro min_len, en Odisseo y en The Strokes (solo mide).

    .venv\\Scripts\\python.exe herramientas/probar_unir_cortas.py <salida.json>

Base: build_result(consenso, min_len=p) como la app. Regla: unir_cortas(consenso, p) y despues
build_result(..., min_len=p); build_result aplica min_len lo primero, asi que el resultado es el
mismo que si la regla estuviera dentro de build_result antes de ese filtro.
Criterio (fijado antes de medir, ver mediciones/validacion_Odisseo/informe.md, quinta parte).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
import medir_tab_referencia as mtr  # noqa: E402
import medir_otras_notas as mon  # noqa: E402
import medir_estribillos as me  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
HUECO = 0.015

ODISSEO = dict(proyecto=REPO / "projects/Odisseo NO (video con letra) (Bajo)",
               dir=REPO / "mediciones/validacion_Odisseo")
STROKES = dict(proyecto=REPO / "projects/The Strokes - The Adults Are Talking (Official Audio) (Bajo)",
               dir=REPO / "mediciones/otras_notas_The Strokes")
PARAMS_STROKES = {"clean": "suave", "bpm": None, "min_amp": 0.25, "legato_ratio": 1.3, "min_len": 0.08}


def unir_cortas(notas, min_len, hueco=HUECO):
    """Una nota mas corta que min_len seguida (hueco <= `hueco`, o solapada) de la siguiente nota de la
    misma altura se une con ella: inicio de la corta, final de la siguiente, amplitud mayor."""
    por = {}
    for n in sorted(notas):
        por.setdefault(n[2], []).append(list(n))
    out, unidas = [], 0
    for lista in por.values():
        i = 0
        while i < len(lista):
            a = lista[i]
            while (a[1] - a[0] < min_len and i + 1 < len(lista) and lista[i + 1][0] - a[1] <= hueco
                   and lista[i + 1][0] > a[0]):
                b = lista[i + 1]
                a = [a[0], max(a[1], b[1]), a[2], max(a[3], b[3])]
                i += 1
                unidas += 1
            out.append(tuple(a))
            i += 1
    out.sort(key=lambda n: n[0])
    return out, unidas


def cargar(d):
    co = json.loads((d["dir"] / "corridas.json").read_text(encoding="utf-8"))
    bass = Path(co["bass_wav"])
    if not bass.is_absolute():
        bass = REPO / bass
    y, sr = pipeline.load_mono(bass)
    runs = [[tuple(n) for n in co["corridas"][v]] for v in co["velocidades"]]
    cons, _ = pipeline.consensus_notes(runs)
    return bass, y, sr, cons


def construir(bass, y, sr, cons, p, regla):
    unidas = 0
    if regla:
        cons, unidas = unir_cortas(cons, p["min_len"])
    r = pipeline.build_result(bass, cons, y, sr, bpm=p["bpm"], clean=p["clean"], min_amp=p["min_amp"],
                              legato_ratio=p["legato_ratio"], min_len=p["min_len"])
    return r, unidas


def odisseo():
    d = ODISSEO
    pj = json.loads((d["proyecto"] / "project.json").read_text(encoding="utf-8"))
    p = pj["result"]["selfimprove"]["params"]
    ref = json.loads((d["dir"] / "referencia.json").read_text(encoding="utf-8"))
    al = json.loads((d["dir"] / "validacion.json").read_text(encoding="utf-8"))["alineacion"]
    T, P = al["T_compas1"], 60.0 / al["bpm"] / 2
    bass, y, sr, cons = cargar(d)
    out = {}
    for regla in (False, True):
        r, unidas = construir(bass, y, sr, cons, p, regla)
        notas = mtr.notas_de_tab(r)
        if not regla:
            assert notas == mtr.notas_de_tab(pj["result"]), "la base no reproduce project.json"
        m = mtr.medir(notas, ref, T, P)
        out["regla" if regla else "base"] = dict(unidas=unidas, notas=m["notas"], faltan=m["faltan"],
                                                 sobran=m["sobran"], sobran_donde=m["sobran_donde"],
                                                 coinciden_altura=m["coinciden"])
    return out


def strokes():
    d = STROKES
    p = PARAMS_STROKES
    bass, y, sr, cons = cargar(d)
    ev_versos = mon.eventos_ref()
    frag_versos = dict(mon.REF_FRAGMENTOS)
    ev_estr = me.eventos()
    out = {}
    for regla in (False, True):
        r, unidas = construir(bass, y, sr, cons, p, regla)
        notas = me.notas_de(r)
        fila = dict(unidas=unidas, notas=len(notas))
        for nombre, ev, frags in (("versos", ev_versos, frag_versos), ("estribillos", ev_estr, {k: None for k in me.FRAG})):
            mon.REF_FRAGMENTOS = frags
            emp = mon.emparejar(ev, notas, me.T17, me.P)
            fila[nombre] = dict(coinciden=sum(1 for x in emp.values() for q in x["pares"] if q[2] == 0),
                                sobran=sum(len(x["sobran"]) for x in emp.values()),
                                faltan=sum(len(x["faltan"]) for x in emp.values()))
        mon.REF_FRAGMENTOS = frag_versos
        fila["faltan"] = fila["versos"]["faltan"] + fila["estribillos"]["faltan"]
        fila["sobran"] = fila["versos"]["sobran"] + fila["estribillos"]["sobran"]
        out["regla" if regla else "base"] = fila
    return out


def veredicto(res):
    b, r = res["base"], res["regla"]
    baja = (r["faltan"] + r["sobran"]) < (b["faltan"] + b["sobran"])
    faltan_ok = r["faltan"] - b["faltan"] <= 2
    return dict(baja_error=baja, faltan_no_sube_mas_de_2=faltan_ok, cumple=baja and faltan_ok)


def main(salida):
    res = {"Odisseo": odisseo(), "The Strokes": strokes()}
    for k, v in res.items():
        v["veredicto"] = veredicto(v)
        b, r = v["base"], v["regla"]
        print(f"{k}: unidas {r['unidas']} | faltan {b['faltan']} -> {r['faltan']} | sobran {b['sobran']} -> "
              f"{r['sobran']} | faltan+sobran {b['faltan'] + b['sobran']} -> {r['faltan'] + r['sobran']} | {v['veredicto']}")
        for parte in ("versos", "estribillos"):
            if parte in b:
                print(f"   {parte}: {b[parte]} -> {r[parte]}")
        if "coinciden_altura" in b:
            print(f"   coinciden en altura {b['coinciden_altura']} -> {r['coinciden_altura']}; "
                  f"sobran donde: {b['sobran_donde']} -> {r['sobran_donde']}")
    cumple = all(v["veredicto"]["cumple"] for v in res.values())
    print("CRITERIO (las dos canciones):", "SE CUMPLE" if cumple else "NO SE CUMPLE")
    res["cumple"] = cumple
    Path(salida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1])
