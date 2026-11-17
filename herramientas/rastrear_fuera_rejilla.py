"""Rastrea las notas de la tab de la app que caen fuera de la rejilla de la tab oficial
(a mas de 70 ms de toda corchea o semicorchea) (solo mide; no cambia nada).

    .venv\\Scripts\\python.exe herramientas/rastrear_fuera_rejilla.py <proyecto> <corridas.json> <referencia.json> <validacion.json> <salida.json>

Mismos datos y alineacion que herramientas/medir_tab_referencia.py. Rehace build_result con los
parametros de la auto-mejora del proyecto guardando cada etapa (consenso, min_len, auditoria, voces) y
comprueba que da la tab de project.json. Para cada nota fuera de la rejilla mira:
  - desfase respecto a la corchea mas cercana (en ms y en fraccion de corchea);
  - la nota de la app mas cercana de la misma altura (antes o despues) y si esa si coincide con la tab;
  - que corridas la detectan (grupo del consenso del que sale) y si la 1.0x sola ya la da;
  - duracion, amplitud y ataque del audio (onset_strength en +-30 ms / mediana de la cancion),
    comparados con las notas de la app que coinciden con la tab.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
import medir_tab_referencia as mtr  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
TOL = mtr.TOL


def main(proyecto, ruta_corridas, ruta_ref, ruta_val, ruta_salida):
    import librosa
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
    vel = co["velocidades"]
    runs = [[tuple(n) for n in co["corridas"][v]] for v in vel]
    p = pj["result"]["selfimprove"]["params"]

    # etapas
    cons, _ = pipeline.consensus_notes(runs)
    tras_minlen = [n for n in cons if n[1] - n[0] >= p["min_len"]]
    auditadas, _ = pipeline.audit_notes(y, sr, tras_minlen, p["clean"])
    r = pipeline.build_result(bass, cons, y, sr, bpm=p["bpm"], clean=p["clean"], min_amp=p["min_amp"],
                              legato_ratio=p["legato_ratio"], min_len=p["min_len"])
    final = mtr.notas_de_tab(r)
    igual = final == mtr.notas_de_tab(pj["result"])
    print("rehecho igual a project.json:", igual)

    # emparejado con la tab (mismo orden que medir_tab_referencia)
    ata = [e for e in ref if e["ataque"]]
    pares = []
    for a, e in enumerate(ata):
        te = T + e["pos"] * P
        for b, (t, m) in enumerate(final):
            if abs(t - te) <= TOL:
                clase = 2 if e.get("midi") is None else 0 if m == e["midi"] else 1 if abs(m - e["midi"]) % 12 == 0 else 3
                pares.append((clase, abs(t - te), a, b))
    pares.sort()
    usa, usb, clase_b = set(), set(), {}
    for clase, _d, a, b in pares:
        if a in usa or b in usb:
            continue
        usa.add(a)
        usb.add(b)
        clase_b[b] = clase
    posiciones = np.array(sorted(e["pos"] for e in ref))
    pmax = posiciones.max()

    hop = 256
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    med = float(np.median(env[env > 0]))

    def ataque(t):
        i, w = int(round(t * sr / hop)), int(round(0.03 * sr / hop))
        return float(env[max(0, i - w): i + w + 1].max() / med)

    def de_etapa(lista, t, m, tol=0.002):
        return next((n for n in lista if n[2] == m and abs(n[0] - t) <= tol), None)

    def votos(t, m):
        return [v for v, run in zip(vel, runs) if any(n[2] == m and abs(n[0] - t) <= pipeline.CONSENSUS_TOL
                                                      for n in run)]

    fuera, buenas = [], []
    for b, (t, m) in enumerate(final):
        nc = de_etapa(cons, t, m, tol=0.02)
        na = de_etapa(auditadas, t, m, tol=0.02)
        info = dict(t=round(t, 3), midi=m, compas=int((t - T) / P // 8) + 1,
                    dur=round(nc[1] - nc[0], 3) if nc else None,
                    amp=round(nc[3], 3) if nc else None, ataque=round(ataque(t), 2), votos=votos(t, m),
                    en_auditoria=na is not None)
        if b in usb:
            if clase_b[b] == 0:
                buenas.append(info)
            continue
        q = (t - T) / P
        if q < -0.5 or q > pmax + 1:
            continue
        if np.min(np.abs(T + posiciones * P - t)) <= TOL:
            continue
        k = int(round(q))
        info["desfase_ms"] = round(1000 * (t - (T + k * P)), 1)
        info["fraccion"] = round(q - np.floor(q), 2)
        vec = [(abs(t2 - t), t2 - t, b2) for b2, (t2, m2) in enumerate(final) if b2 != b and m2 == m]
        vec.sort()
        if vec:
            d, dt, b2 = vec[0]
            info["vecina_misma_altura_ms"] = round(1000 * dt, 1)
            info["vecina_coincide_tab"] = b2 in usb and clase_b.get(b2) == 0
        otras = [(abs(t2 - t), m2) for t2, m2 in final if abs(t2 - t) > 0.001]
        info["nota_mas_cercana"] = dict(dist_ms=round(1000 * min(otras)[0], 1), midi=min(otras)[1]) if otras else None
        fuera.append(info)

    def med_(lista, k):
        v = [x[k] for x in lista if x.get(k) is not None]
        return round(float(np.median(v)), 3) if v else None

    def auc(a, b):
        a, b = np.array(a), np.array(b)
        return round(float(np.mean([(x > z) + 0.5 * (x == z) for x in a for z in b])), 2)

    print(f"fuera de la rejilla: {len(fuera)}; coincidentes de referencia: {len(buenas)}")
    print("desfase respecto a la corchea (ms):", sorted(x["desfase_ms"] for x in fuera))
    cerca = [x for x in fuera if x.get("vecina_misma_altura_ms") is not None and abs(x["vecina_misma_altura_ms"]) <= 150]
    print(f"con otra nota de la misma altura a <= 150 ms: {len(cerca)} "
          f"(antes {sum(x['vecina_misma_altura_ms'] < 0 for x in cerca)}, despues "
          f"{sum(x['vecina_misma_altura_ms'] > 0 for x in cerca)}; esa vecina coincide con la tab en "
          f"{sum(x['vecina_coincide_tab'] for x in cerca)})")
    for k in ("dur", "amp", "ataque"):
        a = [x[k] for x in fuera if x.get(k) is not None]
        bb = [x[k] for x in buenas if x.get(k) is not None]
        print(f"{k}: mediana fuera {med_(fuera, k)}, coincidentes {med_(buenas, k)}, AUC fuera>coinc {auc(a, bb)}")
    from collections import Counter
    print("corridas que las detectan:", Counter("+".join(x["votos"]) for x in fuera).most_common())
    print("corridas, coincidentes:", Counter("+".join(x["votos"]) for x in buenas).most_common(4))
    print("por compas:", Counter(x["compas"] for x in fuera).most_common(12))
    Path(ruta_salida).write_text(json.dumps(dict(rehecho_igual=igual, fuera=fuera,
                                                 coincidentes_resumen=dict(n=len(buenas), dur=med_(buenas, "dur"),
                                                                           amp=med_(buenas, "amp"),
                                                                           ataque=med_(buenas, "ataque"))),
                                            ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 6:
        sys.exit(__doc__)
    main(*sys.argv[1:6])
