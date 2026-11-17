"""Rastrea por etapas los fallos de los estribillos de cuerda D (solo mide; no cambia nada).

    .venv\\Scripts\\python.exe herramientas/rastrear_estribillos.py <corridas.json> <salida.json> [params_json]

<corridas.json>: el de herramientas/rastrear_notas.py (corridas 1.0x/0.8x/0.5x guardadas).
params_json: parametros de build_result; por defecto los que elige la auto-mejora con el arreglo
del consenso en The Strokes ({"clean": "suave", "bpm": null, "min_amp": 0.25,
"legato_ratio": 1.3, "min_len": 0.08}).

Repite build_result con el pipeline actual, guardando cada etapa, y comprueba que el resultado es
identico al de build_result. Despues sigue por las etapas:
  - cada sobrante en un hueco de negra con la misma altura que la negra (negra partida);
  - cada faltante de la corchea 7 (ultima del compas, donde empieza el slide).
Fragmentos, ritmo y alineacion: los de herramientas/medir_estribillos.py.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
import medir_otras_notas as mon  # noqa: E402
import medir_estribillos as me  # noqa: E402

TOL, P, T17 = mon.TOL, me.P, me.T17
PARAMS = {"clean": "suave", "bpm": None, "min_amp": 0.25, "legato_ratio": 1.3, "min_len": 0.08}
REPO = Path(__file__).resolve().parent.parent
EV_VERSOS = mon.eventos_ref()   # antes de que main cambie mon.REF_FRAGMENTOS a los estribillos


def etapas(runs, y, sr, bass, p):
    cons, _ = pipeline.consensus_notes(runs)
    tras_minlen = [n for n in cons if n[1] - n[0] >= p["min_len"]] if p["min_len"] else list(cons)
    auditadas, _stats = pipeline.audit_notes(y, sr, tras_minlen, p["clean"])
    voces = pipeline.to_voices(auditadas, min_amp=p["min_amp"])
    _est, slots, extras, _t0, _step = pipeline.quantize(bass, voces, p["bpm"], y=y, sr=sr)
    final = sorted([tuple(v[:4]) for v in slots.values()] + [tuple(v[:4]) for v in extras.values()])
    res = pipeline.build_result(bass, cons, y, sr, bpm=p["bpm"], clean=p["clean"], min_amp=p["min_amp"],
                                legato_ratio=p["legato_ratio"], min_len=p["min_len"])
    return dict(consenso=cons, min_len=tras_minlen, auditoria=auditadas, voces=voces, final=final), res


def cerca(lista, m, t, tol=TOL):
    return [n for n in lista if n[2] == m and abs(n[0] - t) <= tol]


def fmt(n):
    return [round(n[0], 3), round(n[1], 3), mon.nombre(n[2]), round(n[3], 3)]


def main(ruta_corridas, ruta_salida, p):
    co = json.loads(Path(ruta_corridas).read_text(encoding="utf-8"))
    vel = co["velocidades"]
    runs = [[(float(a), float(b), int(m), float(am)) for a, b, m, am in co["corridas"][v]] for v in vel]
    bass = Path(co["bass_wav"])
    if not bass.is_absolute():
        bass = REPO / bass
    y, sr = pipeline.load_mono(bass)
    st, res = etapas(runs, y, sr, bass, p)

    # comprobacion: las etapas guardadas dan la misma tab que build_result
    notas = me.notas_de(res)
    propias = sorted((n[0], n[2]) for n in st["final"])
    # res["times"] guarda los inicios con 3 decimales: se compara con 1 ms de margen
    if len(notas) != len(propias) or any(a["m"] != m or abs(a["s"] - s) > 0.001
                                         for a, (s, m) in zip(notas, propias)):
        print("Las etapas guardadas NO reproducen build_result: no se rastrea.")
        sys.exit(2)
    print("build_result:", res["note_count"], "notas, auditoria", res["audit"])

    mon.REF_FRAGMENTOS = {k: None for k in me.FRAG}
    ev = me.eventos()
    emp = mon.emparejar(ev, notas, T17, P)
    orden = ["consenso", "min_len", "auditoria", "voces", "final"]

    partidas, falt7 = [], []
    for frag, d in emp.items():
        refm = {(e["compas"], e["j"]): e["m"] for e in d["eventos"]}
        for n in d["sobran"]:
            x = (n["s"] - T17) / P
            k = round(x)
            b, j = 17 + k // 8, k % 8
            if abs(x - k) * P > TOL or (b, j) in refm or refm.get((b, j - 1)) != n["m"]:
                continue
            m, t_hueco, t_negra = n["m"], T17 + k * P, T17 + (k - 1) * P
            por_corrida = {}
            for v, r in zip(vel, runs):
                negra = cerca(r, m, t_negra)
                hueco = cerca(r, m, t_hueco)
                por_corrida[v] = dict(negra=[fmt(z) for z in negra], hueco=[fmt(z) for z in hueco])
            con_las_dos = [v for v in vel if por_corrida[v]["negra"] and por_corrida[v]["hueco"]]
            if "1.0" in con_las_dos:
                origen = "detector: la corrida 1.0x ya parte la negra"
            elif con_las_dos:
                origen = "detector en corridas lentas: " + "+".join(con_las_dos)
            else:
                origen = "ninguna corrida la parte: la crea el consenso"
            partidas.append(dict(
                frag=frag, compas=b, corchea=j, nota=mon.nombre(m), t=round(n["s"], 3),
                origen=origen, corridas_que_la_parten=con_las_dos, por_corrida=por_corrida,
                etapas={e: [fmt(z) for z in cerca(st[e], m, t_hueco)] for e in orden},
                negra_en_etapas={e: [fmt(z) for z in cerca(st[e], m, t_negra)] for e in orden}))
        for e in d["faltan"]:
            if e["j"] != 7:
                continue
            t, m = T17 + e["i"] * P, e["m"]
            r = {v: [fmt(z) for z in cerca(rr, m, t)] for v, rr in zip(vel, runs)}
            perdida = "ninguna corrida" if not any(r.values()) else next(
                (et for et in orden if not cerca(st[et], m, t)), "llega a la tab final")
            # que hay en ese momento en la tab final (cualquier altura)
            alli = [fmt(z) for z in st["final"] if abs(z[0] - t) <= TOL]
            falt7.append(dict(frag=frag, compas=e["compas"], nota=mon.nombre(m), t_ref=round(t, 3),
                              en_corridas=r, perdida_en=perdida,
                              etapas={et: [fmt(z) for z in cerca(st[et], m, t)] for et in orden},
                              en_la_tab_final_a_esa_hora=alli))

    def cuenta(lista, clave):
        c = {}
        for x in lista:
            c[x[clave]] = c.get(x[clave], 0) + 1
        return c

    resumen = dict(negras_partidas=len(partidas), origen=cuenta(partidas, "origen"),
                   faltan_corchea_7=len(falt7), perdida_en=cuenta(falt7, "perdida_en"))
    Path(ruta_salida).write_text(json.dumps(dict(params=p, resumen=resumen, negras_partidas=partidas,
                                                 faltan_corchea_7=falt7), ensure_ascii=False, indent=1),
                                 encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=1))


def frontera(ruta_corridas, velocidad="1.0"):
    """Pares de notas contiguas de la misma altura en una corrida cruda: corcheas repetidas reales
    (las dos son corcheas distintas de la tab) frente a negras partidas (la segunda cae en el hueco
    de la negra). Compara el hueco entre ellas, la amplitud y la fuerza de ataque del audio en la
    frontera (librosa onset_strength, maximo en +-30 ms, dividido por la mediana de la cancion)."""
    import librosa
    import numpy as np
    co = json.loads(Path(ruta_corridas).read_text(encoding="utf-8"))
    bass = Path(co["bass_wav"])
    if not bass.is_absolute():
        bass = REPO / bass
    y, sr = pipeline.load_mono(bass)
    hop = 256
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    med = float(np.median(env[env > 0]))

    def ataque(t):
        i, w = int(round(t * sr / hop)), int(round(0.03 * sr / hop))
        return float(env[max(0, i - w): i + w + 1].max() / med)

    reft = {(e["compas"], e["j"]): e["m"] for e in EV_VERSOS + me.eventos()}

    def pos(n):
        k = round((n[0] - T17) / P)
        return 17 + k // 8, k % 8, abs(n[0] - (T17 + k * P)) <= TOL

    def evento(n):
        b, j, ok = pos(n)
        return (b, j) if ok and reft.get((b, j)) == n[2] else None

    def en_hueco(n):
        b, j, ok = pos(n)
        return ok and (b, j) not in reft and reft.get((b, j - 1)) == n[2]

    por = {}
    for n in sorted(tuple(x) for x in co["corridas"][velocidad]):
        por.setdefault(n[2], []).append(n)
    real, part, huecos_r, huecos_p = [], [], [], []
    for lista in por.values():
        for a, b in zip(lista, lista[1:]):
            ea, eb = evento(a), evento(b)
            if ea and eb and ea != eb:
                huecos_r.append(b[0] - a[1])
                if b[0] - a[1] <= 0.001:
                    real.append(ataque(b[0]))
            elif ea and en_hueco(b):
                huecos_p.append(b[0] - a[1])
                if b[0] - a[1] <= 0.001:
                    part.append(ataque(b[0]))
    real, part = np.array(real), np.array(part)
    print(f"corrida {velocidad}x: corcheas repetidas reales {len(huecos_r)} (contiguas {len(real)}), "
          f"negras partidas {len(huecos_p)} (contiguas {len(part)})")
    print("ataque en la frontera, partidas:", sorted(np.round(part, 2).tolist()))
    print("ataque en la frontera, reales (20 mas bajas):", sorted(np.round(real, 2).tolist())[:20])
    for thr in (1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0):
        print(f"  fusionar si ataque < {thr}: partidas arregladas {int((part < thr).sum())}/{len(part)}, "
              f"corcheas reales perdidas {int((real < thr).sum())}/{len(real)}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else PARAMS)
    frontera(sys.argv[1])
