"""Filtro de notas aprendido con las tabs frente a la regla de votos (protocolo 005 de
mediciones/bucle/registro.md; excepcion de CLAUDE.md). Solo mide: no toca la app.

    .venv\\Scripts\\python.exe herramientas/entrenar_filtro.py evaluar [--salida mediciones/filtro/005_evaluacion.json]
        [--umbral f1|exhaustividad] [--amplitud absoluta|relativa]

evaluar: lee datos/dataset/<clave>/notas.csv de las 7 canciones de entrenamiento (nunca las de prueba final
         ni datos/dataset/prueba/ ni fuera/). Filas detectada con entra = 1 y seccion_dobles = 0.
         Vista A (ritmo, 7 canciones): positivo = coincide/octava/otra_nota/muerta; negativo = sobra.
         Vista B (altura, 6 sin odisseo, altura_fiable = 1): positivo = coincide; negativo = sobra;
         octava/otra_nota/muerta quedan fuera de B y se cuentan.
         Modelos fijos (regresion logistica estandarizada y arbol) frente a la regla votos >= 2.
         Dejando una cancion fuera; el umbral de probabilidad sale de un dejando-una-fuera interno con las
         canciones de entrenamiento de ese pliegue (maximiza F1; empate: el menor). Nunca se mira la cancion
         evaluada. Opciones del protocolo 006 (los valores por defecto reproducen 005 byte a byte):
         --umbral exhaustividad: el umbral es el mayor t cuya exhaustividad fuera de muestra (dejando-una-fuera
         interno) iguala a la de la regla votos >= 2 sobre las canciones de entrenamiento de la rotacion.
         --amplitud relativa: amp_* / mediana de esa amplitud en todas las filas detectada de la cancion.
         Imprime tablas markdown y escribe un JSON solo con agregados (sin notas ni datos de tab).

Plan (no implementado):
entrenar:  paso 5 del protocolo. Sigue exactamente el procedimiento de `evaluar` (mismos rasgos, modelo y
           umbral) con todas las canciones de entrenamiento (o las 6 sin la evaluada para el paso 5), y
           guarda los pesos junto a un archivo con canciones, commit, fecha y cifras de `evaluar`.
"""
import argparse
import csv
import hashlib
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

RAIZ = Path(__file__).resolve().parent.parent
# Canciones de entrenamiento (la separacion esta en mediciones/dataset/separacion.md).
ENTRENAMIENTO = ["creep", "darknec", "highway", "hotel", "metric", "odisseo", "strokes"]
# Prueba final: nunca se cargan.
PROHIBIDAS = ["nosurprises", "yellow", "scartissue"]
SIN_ALTURA = ["odisseo"]   # la altura de su tab no es fiable: fuera de la vista B

RASGOS = ["duracion", "amp_media", "amp_max", "votos", "en_x10", "en_x08", "en_x05",
          "dur_x10", "dur_x08", "dur_x05", "amp_x10", "amp_x08", "amp_x05", "ataque", "nivel_db"]
PROHIBIDOS = {"etiqueta", "sobra_tipo", "dt_ms", "pos_rejilla", "compas_fiable", "entra", "altura_fiable",
              "cancion", "inicio", "fin", "midi", "en_consenso"}
POS_A = {"coincide", "octava", "otra_nota", "muerta"}
VOTOS_MIN = 2
MARGEN = 0.01
MIN_GANADAS = 4
EPS = 1e-9   # tolerancia de coma flotante en la comparacion F1 >= base + 0.01


def comprobar_rasgos():
    for r in RASGOS:
        assert not r.startswith("tab_") and not r.startswith("seccion"), r
        assert r not in PROHIBIDOS, r


def num(s):
    return float(s) if s != "" else 0.0


AMPS = ["amp_media", "amp_max", "amp_x10", "amp_x08", "amp_x05"]


def medianas_amplitud(filas):
    """Mediana por cancion de cada amplitud sobre TODAS las filas detectada (antes de filtrar entra,
    seccion_dobles o altura); en amp_x* solo las filas donde esa amplitud no esta vacia."""
    med = {}
    for a in AMPS:
        v = [float(r[a]) for r in filas if r["fila"] == "detectada" and r[a] != ""]
        med[a] = float(np.median(v)) if v else None
    return med


def cargar(clave):
    assert clave in ENTRENAMIENTO and clave not in PROHIBIDAS, clave
    ruta = RAIZ / "datos" / "dataset" / clave / "notas.csv"
    assert "prueba" not in ruta.parts and "fuera" not in ruta.parts[-3:-1]
    with open(ruta, newline="", encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    sha = hashlib.sha256(ruta.read_bytes()).hexdigest()
    return filas, sha


def vistas(clave, filas, med=None):
    """Devuelve datos de las vistas A y B de una cancion."""
    base = [r for r in filas if r["entra"] == "1" and r["seccion_dobles"] == "0"]
    det = [r for r in base if r["fila"] == "detectada"]
    falt = [r for r in base if r["fila"] == "faltante"]
    out = {}

    def fila_x(r):
        v = [num(r[c]) for c in RASGOS]
        if med is not None:   # amplitud relativa: ausente (vacio) sigue en 0
            for a in AMPS:
                if r[a] != "":
                    v[RASGOS.index(a)] = float(r[a]) / med[a]
        return v
    # Vista A
    X, y = [], []
    for r in det:
        if r["etiqueta"] in POS_A or r["etiqueta"] == "sobra":
            X.append(fila_x(r))
            y.append(1 if r["etiqueta"] in POS_A else 0)
    out["A"] = dict(X=np.array(X, dtype=float).reshape(-1, len(RASGOS)), y=np.array(y, dtype=int),
                    excluidas=0, faltantes=len(falt))
    # Vista B
    if clave not in SIN_ALTURA:
        X, y, exc = [], [], 0
        for r in det:
            if r["altura_fiable"] != "1":
                continue
            if r["etiqueta"] == "coincide" or r["etiqueta"] == "sobra":
                X.append(fila_x(r))
                y.append(1 if r["etiqueta"] == "coincide" else 0)
            elif r["etiqueta"] in ("octava", "otra_nota", "muerta"):
                exc += 1
        nf = sum(1 for r in falt if r["altura_fiable"] == "1")
        out["B"] = dict(X=np.array(X, dtype=float).reshape(-1, len(RASGOS)), y=np.array(y, dtype=int),
                        excluidas=exc, faltantes=nf)
    return out


def metricas(y, pred):
    y, pred = np.asarray(y), np.asarray(pred)
    tp = int(((y == 1) & (pred == 1)).sum())
    fp = int(((y == 0) & (pred == 1)).sum())
    fn = int(((y == 1) & (pred == 0)).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return dict(n=int(len(y)), positivos=int(y.sum()), precision=p, exhaustividad=r, f1=f,
                falsos_positivos=fp)


def f1(y, pred):
    return metricas(y, pred)["f1"]


def hacer_modelo(nombre):
    if nombre == "logistica":
        return Pipeline([("sc", StandardScaler()), ("lr", LogisticRegression(C=1.0, max_iter=1000))])
    return DecisionTreeClassifier(max_depth=4, min_samples_leaf=50, random_state=0)


def elegir_umbral(modelo, datos, modo="f1"):
    """datos: {cancion: (X, y)} solo de entrenamiento. Dejando-una-fuera interno."""
    ys, ps = [], []
    for c in sorted(datos):
        otras = [k for k in sorted(datos) if k != c]
        Xt = np.vstack([datos[k][0] for k in otras])
        yt = np.concatenate([datos[k][1] for k in otras])
        m = hacer_modelo(modelo).fit(Xt, yt)
        ps.append(m.predict_proba(datos[c][0])[:, 1])
        ys.append(datos[c][1])
    y, p = np.concatenate(ys), np.concatenate(ps)
    cands = sorted(set(np.unique(p).tolist()) | {0.5})
    if modo == "exhaustividad":
        # R_base: exhaustividad de votos >= 2 sobre las filas de entrenamiento de la rotacion (todas juntas)
        vot = np.concatenate([datos[k][0][:, RASGOS.index("votos")] for k in sorted(datos)])
        yy = np.concatenate([datos[k][1] for k in sorted(datos)])
        r_base = metricas(yy, (vot >= VOTOS_MIN).astype(int))["exhaustividad"]
        mejor_t = None
        for t in cands:   # ascendente: se queda el mayor t que cumple
            if metricas(y, (p >= t).astype(int))["exhaustividad"] >= r_base:
                mejor_t = t
        return float(mejor_t)
    mejor_t, mejor_f = None, -1.0
    for t in cands:   # ascendente: el empate se queda con el menor
        f = f1(y, (p >= t).astype(int))
        if f > mejor_f:
            mejor_f, mejor_t = f, t
    return float(mejor_t)


def importancia(modelo, m):
    if modelo == "logistica":
        return m.named_steps["lr"].coef_[0]
    return m.feature_importances_


def evaluar_vista(vista, canciones, datos, modo="f1"):
    """Dejando una cancion fuera. Devuelve resultados por cancion y total."""
    preds = {"base": {}, "logistica": {}, "arbol": {}}
    umbrales = {"logistica": {}, "arbol": {}}
    imp = {"logistica": [], "arbol": []}
    for c in canciones:
        ent = {k: datos[k] for k in canciones if k != c}
        Xt = np.vstack([ent[k][0] for k in sorted(ent)])
        yt = np.concatenate([ent[k][1] for k in sorted(ent)])
        Xc = datos[c][0]
        preds["base"][c] = (Xc[:, RASGOS.index("votos")] >= VOTOS_MIN).astype(int)
        for nombre in ("logistica", "arbol"):
            t = elegir_umbral(nombre, ent, modo)
            m = hacer_modelo(nombre).fit(Xt, yt)
            preds[nombre][c] = (m.predict_proba(Xc)[:, 1] >= t).astype(int)
            umbrales[nombre][c] = t
            imp[nombre].append(importancia(nombre, m))
    res = {"canciones": {}, "total": {}}
    for c in canciones:
        y = datos[c][1]
        res["canciones"][c] = {n: metricas(y, preds[n][c]) for n in preds}
        for n in umbrales:
            res["canciones"][c][n]["umbral"] = umbrales[n][c]
    ytot = np.concatenate([datos[c][1] for c in canciones])
    for n in preds:
        res["total"][n] = metricas(ytot, np.concatenate([preds[n][c] for c in canciones]))
    # victorias
    res["victorias"] = {}
    for n in ("logistica", "arbol"):
        gan = [c for c in canciones
               if res["canciones"][c][n]["f1"] >= res["canciones"][c]["base"]["f1"] + MARGEN - EPS]
        gana_vista = (len(gan) >= MIN_GANADAS and res["total"][n]["f1"] > res["total"]["base"]["f1"])
        res["victorias"][n] = {"canciones_ganadas": gan, "n_ganadas": len(gan), "gana_vista": bool(gana_vista)}
    res["importancias"] = {}
    for n in ("logistica", "arbol"):
        a = np.array(imp[n])
        filas = [{"rasgo": RASGOS[i], "media": float(a[:, i].mean()), "min": float(a[:, i].min()),
                  "max": float(a[:, i].max())} for i in range(len(RASGOS))]
        filas.sort(key=lambda d: (-abs(d["media"]), d["rasgo"]))
        res["importancias"][n] = filas
    return res


def f3(x):
    return f"{x:.3f}"


def tabla(vista, canciones, datos, res):
    L = []
    L.append(f"### Vista {vista} ({'ritmo' if vista == 'A' else 'altura'}, {len(canciones)} canciones)")
    L.append("")
    L.append("| cancion | filas | pos | neg | excl | faltantes | umbral log / arb | base P/R/F1 | "
             "logistica P/R/F1 | arbol P/R/F1 | gana log | gana arb | sobrantes que pasan base/log/arb |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    tf = te = 0
    for c in canciones:
        r = res["canciones"][c]
        y = datos[c][1]
        d = datos[c][2]
        tf += d["faltantes"]
        te += d["excluidas"]

        def prf(n):
            return f"{f3(r[n]['precision'])}/{f3(r[n]['exhaustividad'])}/{f3(r[n]['f1'])}"
        gl = "si" if c in res["victorias"]["logistica"]["canciones_ganadas"] else "no"
        ga = "si" if c in res["victorias"]["arbol"]["canciones_ganadas"] else "no"
        L.append(f"| {c} | {len(y)} | {int(y.sum())} | {int((y == 0).sum())} | {d['excluidas']} | "
                 f"{d['faltantes']} | {f3(r['logistica']['umbral'])} / {f3(r['arbol']['umbral'])} | "
                 f"{prf('base')} | {prf('logistica')} | {prf('arbol')} | {gl} | {ga} | "
                 f"{r['base']['falsos_positivos']}/{r['logistica']['falsos_positivos']}/"
                 f"{r['arbol']['falsos_positivos']} |")
    t = res["total"]
    ytot = np.concatenate([datos[c][1] for c in canciones])

    def prt(n):
        return f"{f3(t[n]['precision'])}/{f3(t[n]['exhaustividad'])}/{f3(t[n]['f1'])}"
    vl = res["victorias"]["logistica"]
    va = res["victorias"]["arbol"]
    L.append(f"| TOTAL | {len(ytot)} | {int(ytot.sum())} | {int((ytot == 0).sum())} | {te} | {tf} | - | "
             f"{prt('base')} | {prt('logistica')} | {prt('arbol')} | "
             f"{vl['n_ganadas']}/{len(canciones)} | {va['n_ganadas']}/{len(canciones)} | "
             f"{t['base']['falsos_positivos']}/{t['logistica']['falsos_positivos']}/"
             f"{t['arbol']['falsos_positivos']} |")
    L.append("")
    L.append(f"Gana la vista: logistica {'SI' if vl['gana_vista'] else 'no'}, "
             f"arbol {'SI' if va['gana_vista'] else 'no'}.")
    L.append("")
    for n in ("logistica", "arbol"):
        tit = "coeficientes estandarizados" if n == "logistica" else "feature_importances_"
        L.append(f"Importancia {n} ({tit}; media [min, max] entre pliegues):")
        L.append("")
        L.append("| rasgo | media | min | max |")
        L.append("|---|---|---|---|")
        for d in res["importancias"][n]:
            L.append(f"| {d['rasgo']} | {d['media']:+.3f} | {d['min']:+.3f} | {d['max']:+.3f} |")
        L.append("")
    return "\n".join(L)


def commit():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def quitar_fp(o):
    """Con las opciones por defecto el JSON no lleva falsos_positivos (identico a 005)."""
    if isinstance(o, dict):
        o.pop("falsos_positivos", None)
        for v in o.values():
            quitar_fp(v)
    elif isinstance(o, list):
        for v in o:
            quitar_fp(v)


def evaluar(salida, umbral="f1", amplitud="absoluta"):
    t0 = time.time()
    comprobar_rasgos()
    assert not set(ENTRENAMIENTO) & set(PROHIBIDAS)
    ENTRENAMIENTO.sort()
    por = {}
    shas = {}
    medianas = {}
    for c in ENTRENAMIENTO:
        filas, shas[c] = cargar(c)
        medianas[c] = medianas_amplitud(filas)
        if amplitud == "relativa":
            assert all(m is not None and m > 0 for m in medianas[c].values()), (c, medianas[c])
        por[c] = vistas(c, filas, medianas[c] if amplitud == "relativa" else None)
    assert not set(por) & set(PROHIBIDAS)
    salida_json = {"procedencia": {
        "fecha": date.today().isoformat(), "commit": commit(), "sklearn": sklearn.__version__,
        "rasgos": RASGOS, "entrenamiento": ENTRENAMIENTO,
        "sha256_notas_csv": {c: shas[c] for c in ENTRENAMIENTO},
        "opciones": {"umbral": umbral, "amplitud": amplitud}}}
    if amplitud == "relativa":
        salida_json["medianas_amplitud"] = {c: medianas[c] for c in ENTRENAMIENTO}
    textos = []
    ganador = {}
    for vista in ("A", "B"):
        canciones = [c for c in ENTRENAMIENTO if vista in por[c]]
        datos = {c: (por[c][vista]["X"], por[c][vista]["y"], por[c][vista]) for c in canciones}
        res = evaluar_vista(vista, canciones, {c: datos[c][:2] for c in canciones}, umbral)
        textos.append(tabla(vista, canciones, datos, res))
        for c in canciones:
            res["canciones"][c]["conteos"] = {
                "filas": int(len(datos[c][1])), "positivos": int(datos[c][1].sum()),
                "negativos": int((datos[c][1] == 0).sum()),
                "excluidas_octava_otra_nota_muerta": datos[c][2]["excluidas"],
                "faltantes": datos[c][2]["faltantes"]}
        salida_json[f"vista_{vista}"] = res
        ganador[vista] = res["victorias"]
    # paso 5: solo si gana en A
    vl, va = ganador["A"]["logistica"], ganador["A"]["arbol"]
    if vl["gana_vista"] and va["gana_vista"]:
        paso5 = "arbol" if va["n_ganadas"] > vl["n_ganadas"] else "logistica"
    elif vl["gana_vista"]:
        paso5 = "logistica"
    elif va["gana_vista"]:
        paso5 = "arbol"
    else:
        paso5 = None
    salida_json["paso_5"] = {"modelo": paso5, "regla": "gana en A; si ganan los dos, el de mas canciones "
                             "ganadas en A; empate: logistica"}
    salida_json["procedencia"]["rasgos"] = RASGOS
    print("\n\n".join(textos))
    print(f"\nPaso 5 segun la regla: {paso5 if paso5 else 'ninguno (no gana en la vista A)'}")
    if umbral == "f1" and amplitud == "absoluta":
        quitar_fp(salida_json)
    ruta = Path(salida)
    if not ruta.is_absolute():
        ruta = RAIZ / ruta
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(salida_json, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"JSON: {ruta}")
    print(f"Tiempo: {time.time() - t0:.1f} s")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evaluar")
    e.add_argument("--salida", default="mediciones/filtro/005_evaluacion.json")
    e.add_argument("--umbral", choices=["f1", "exhaustividad"], default="f1")
    e.add_argument("--amplitud", choices=["absoluta", "relativa"], default="absoluta")
    a = ap.parse_args()
    if a.cmd == "evaluar":
        evaluar(a.salida, a.umbral, a.amplitud)


if __name__ == "__main__":
    main()
