"""Rastrea por etapas las notas sobrantes y faltantes frente a la tab de referencia.

Fuera del flujo de la app: no modifica nada; usa pipeline tal cual. Complementa
herramientas/medir_otras_notas.py (misma tab de referencia y misma alineacion).

Uso (desde la carpeta del proyecto, con el Python del proyecto):
    .venv\\Scripts\\python.exe herramientas/rastrear_notas.py corridas <bass.mp3> <salida>
    .venv\\Scripts\\python.exe herramientas/rastrear_notas.py rastrear <carpeta_proyecto> <salida>

corridas: repite la deteccion guardando por separado las corridas a 1.0x, 0.8x y 0.5x
          (ya llevadas al tiempo original, como en detect_consensus) y el consenso final.
rastrear: con la alineacion validada (165 bpm, compas 17 en 24.515 s, tolerancia 70 ms) sigue
          cada sobrante y cada faltante de los fragmentos por las etapas: corridas, consenso,
          min_len, auditoria, voces, cuantizacion. Ademas lista las G#2 que no estan en la tab.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
import medir_otras_notas as mon  # noqa: E402

BPM, T17, TOL = 165.0, 24.515, 0.07
P = 60.0 / BPM / 2


# ---------------------------------------------------------------- corridas
def corridas(src: Path, salida: Path):
    salida.mkdir(parents=True, exist_ok=True)
    work = salida / "_trabajo_corridas"
    work.mkdir(exist_ok=True)
    bass = pipeline.prepare_isolated_bass(src, work)
    runs = {}
    for speed in pipeline.CONSENSUS_SPEEDS:
        wav = bass if speed == 1.0 else pipeline.slow_down(bass, work, speed)
        notes = pipeline.detect_notes(wav)
        runs[str(speed)] = [(a * speed, b * speed, p, amp) for a, b, p, amp in notes]
    cons, stats = pipeline.consensus_notes(list(runs.values()))
    (salida / "corridas.json").write_text(json.dumps({
        "bass_wav": str(bass), "velocidades": list(runs), "corridas": runs,
        "consenso": [list(n) for n in cons], "stats": stats}), encoding="utf-8")
    print({k: len(v) for k, v in runs.items()}, "consenso", len(cons), stats)


# ---------------------------------------------------------------- consenso con grupos
def agrupar(runs, tol=pipeline.CONSENSUS_TOL, min_votes=pipeline.CONSENSUS_MIN_VOTES):
    """Mismo algoritmo que pipeline.consensus_notes, pero devuelve tambien los grupos.
    Se comprueba contra pipeline.consensus_notes antes de usarlo."""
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
        out.append(((starts[mid], max(ends[mid], starts[mid]), c[0][2], float(np.mean([x[3] for x in c]))), c))
    out.sort(key=lambda o: o[0][0])
    return out, clusters


# ---------------------------------------------------------------- rastrear
def rastrear(proyecto: Path, salida: Path):
    co = json.loads((salida / "corridas.json").read_text(encoding="utf-8"))
    cr = json.loads((salida / "crudas.json").read_text(encoding="utf-8"))
    vel = co["velocidades"]
    runs = [[tuple(n) for n in co["corridas"][v]] for v in vel]
    runs = [[(float(a), float(b), int(m), float(am)) for a, b, m, am in r] for r in runs]
    cons = [tuple(n) for n in co["consenso"]]
    # 1. el consenso guardado ahora es el mismo que uso la tab
    if [list(map(float, n)) for n in cons] != [list(map(float, n)) for n in cr["bajo"]]:
        print("El consenso de esta deteccion NO coincide con crudas.json: no se rastrea.")
        sys.exit(2)
    grupos, todos = agrupar(runs)
    if [g[0] for g in grupos] != [tuple(n) for n in pipeline.consensus_notes(runs)[0]]:
        print("La copia del agrupado no reproduce pipeline.consensus_notes: no se rastrea.")
        sys.exit(2)
    grupo_de = {(round(g[0][0], 5), g[0][2]): g[1] for g in grupos}

    y, sr = pipeline.load_mono(Path(cr["bass_wav"]))
    proj, notas, auditadas = mon.reproducir(proyecto, cr, y, sr)   # verifica la tab de project.json
    p = proj["result"]["selfimprove"]["params"]
    tras_minlen = [n for n in cons if n[1] - n[0] >= p["min_len"]]
    voces = pipeline.to_voices(auditadas, min_amp=p["min_amp"])
    ev = mon.eventos_ref()
    emp = mon.emparejar(ev, notas, T17, P)

    def miembros_txt(c):
        return [f"{vel[x[4]]}x {x[0]:.3f}" for x in sorted(c, key=lambda x: x[4])]

    def en_corridas(m, t0, t1):
        return {vel[r]: [round(n[0], 3) for n in runs[r] if n[2] == m and t0 <= n[0] <= t1] for r in range(len(runs))}

    # ------------------------------------------------ paso 1: sobrantes
    sobr = []
    for frag, d in emp.items():
        usadas = {id(d["notas"][b]) for _a, b, clase, _dt in d["pares"] if clase == 0}
        for n in d["sobran"]:
            # nota vecina de la misma altura que si coincide con la tab
            vec = min((x for x in d["notas"] if id(x) in usadas and x["m"] == n["m"]),
                      key=lambda x: abs(x["s"] - n["s"]), default=None)
            c_n = grupo_de.get((round(n["s"], 5), n["m"]))
            # la auditoria puede haber cambiado la octava: buscar el grupo por inicio
            if c_n is None:
                c_n = next((g[1] for g in grupos if abs(g[0][0] - n["s"]) < 1e-6), None)
            c_v = None
            if vec is not None:
                c_v = grupo_de.get((round(vec["s"], 5), vec["m"])) or next(
                    (g[1] for g in grupos if abs(g[0][0] - vec["s"]) < 1e-6), None)
            lo = min(n["s"], vec["s"] if vec else n["s"]) - 0.1
            hi = max(n["s"], vec["s"] if vec else n["s"]) + 0.1
            por_corrida = en_corridas(n["m"], lo, hi)
            # Cada nota de una corrida pertenece a un solo grupo del consenso. Si una corrida
            # aporta a la sobrante Y a la vecina, esa corrida suelta ya da las dos notas.
            r_s = {vel[x[4]] for x in c_n} if c_n else set()
            r_v = {vel[x[4]] for x in c_v} if c_v else set()
            dos = sorted(r_s & r_v)
            if c_n is None or c_v is None:
                origen = "sin grupo de consenso (?)"
            elif "1.0" in dos:
                origen = "detector: la corrida 1.0x ya da las dos notas"
            elif dos:
                origen = "solo las corridas lentas dan las dos notas"
            else:
                origen = "ninguna corrida da las dos: las crea la fusion"
            sobr.append(dict(
                frag=frag, t=round(n["s"], 3), nota=mon.nombre(n["m"]),
                corridas_de_la_sobrante=miembros_txt(c_n) if c_n else None,
                vecina_t=round(vec["s"], 3) if vec else None,
                corridas_de_la_vecina=miembros_txt(c_v) if c_v else None,
                corridas_con_las_dos=dos, notas_por_corrida_en_la_zona=por_corrida, origen=origen))

    # ------------------------------------------------ paso 2: faltantes
    def cerca(lista, m, t, tol=TOL):
        return [x for x in lista if x[2] == m and abs(x[0] - t) <= tol]

    falt = []
    for frag, d in emp.items():
        for e in d["faltan"]:
            t = T17 + e["i"] * P
            m = e["m"]
            r = en_corridas(m, t - TOL, t + TOL)
            etapas = [("consenso", cerca(cons, m, t)), ("min_len", cerca(tras_minlen, m, t)),
                      ("auditoria", cerca(auditadas, m, t)), ("voces", cerca(voces, m, t)),
                      ("tab final", [(x["s"], x["e"], x["m"], x["a"]) for x in notas
                                     if x["m"] == m and abs(x["s"] - t) <= TOL])]
            perdida = None
            if not any(r.values()):
                perdida = "ninguna corrida"
            else:
                for nom, lst in etapas:
                    if not lst:
                        perdida = nom
                        break
            info = dict(frag=frag, compas=e["compas"], corchea=e["j"], t_ref=round(t, 3),
                        nota=mon.nombre(m), en_corridas=r, perdida_en=perdida or "llega a la tab final")
            if perdida == "consenso":
                # por que: votos insuficientes o el inicio cae en otro grupo
                cand = [c for c in todos if c[0][2] == m and any(abs(x[0] - t) <= TOL for x in c)]
                info["grupos"] = [dict(miembros=miembros_txt(c), votos=len({x[4] for x in c})) for c in cand]
            if perdida == "auditoria":
                nota = cerca(tras_minlen, m, t)[0]
                resto = [x for x in tras_minlen if x is not nota]
                _o, s_con = pipeline.audit_notes(y, sr, tras_minlen, p["clean"])
                _o, s_sin = pipeline.audit_notes(y, sr, resto, p["clean"])
                info["motivo_auditoria"] = {k: s_con[k] - s_sin[k] for k in s_con
                                            if k not in ("entraron", "salieron") and s_con[k] != s_sin[k]}
                info["nota_consenso"] = [round(nota[0], 3), round(nota[1], 3), nota[2], round(nota[3], 3)]
            if perdida == "voces":
                nota = cerca(auditadas, m, t)[0]
                info["amp"] = round(nota[3], 3)
                info["min_amp"] = p["min_amp"]
                info["junto_a"] = [(round(x[0], 3), mon.nombre(x[2]), round(x[3], 3)) for x in auditadas
                                   if x is not nota and abs(x[0] - nota[0]) < 0.04]
            if perdida == "tab final":
                nota = cerca(voces, m, t)[0]
                info["nota_voces"] = [round(nota[0], 3), mon.nombre(nota[2]), round(nota[3], 3)]
                info["misma_semicorchea"] = [(round(x[0], 3), mon.nombre(x[2]), round(x[3], 3)) for x in voces
                                             if x is not nota and abs(x[0] - nota[0]) < P / 2]
            if perdida is None:
                fin = [x for x in notas if x["m"] == m and abs(x["s"] - t) <= TOL]
                info["nota_final"] = [round(x["s"], 3) for x in fin]
                info["nota"] = mon.nombre(m)
            falt.append(info)

    # ------------------------------------------------ paso 3: G#2 fuera de la tab
    from selfimprove import tab_events
    gs = []
    for s, _e, m in tab_events(proj["result"]):
        if m != 44:
            continue
        cuerda, alturas, compas = mon.seccion_de(s, T17, P)
        if alturas is None or m in alturas:
            continue
        real = next((x for x in notas if abs(x["s"] - s) < 0.2 and x["m"] == 44), None)
        t_real = real["s"] if real else s
        i = (t_real - T17) / P
        gs.append(dict(t=round(t_real, 3), compas=int(np.floor(17 + i / 8)), corchea=round(i % 8, 2),
                       cuerda=cuerda))

    datos = dict(sobrantes=sobr, faltantes=falt, gsharp2=gs)
    (salida / "rastreo.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(datos, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    modo = sys.argv[1]
    if modo == "corridas":
        corridas(Path(sys.argv[2]), Path(sys.argv[3]))
    elif modo == "rastrear":
        rastrear(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        sys.exit(__doc__)
