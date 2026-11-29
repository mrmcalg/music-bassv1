"""Conjunto de datos: notas detectadas por la app, etiquetadas con la tab oficial (solo mide; no cambia
la app). Fuera del flujo normal: no toca el detector, la auditoria, la auto-mejora ni la digitacion.

    .venv\\Scripts\\python.exe herramientas/construir_dataset.py corridas <stem> <corridas.json>
    .venv\\Scripts\\python.exe herramientas/construir_dataset.py construir <stem> datos/dataset/<clave>/corridas.json datos/dataset/<clave>/referencia.json <clave> datos/dataset/<clave> --agregados mediciones/dataset/<clave>

corridas:  Basic Pitch a 1.0x, 0.8x y 0.5x sobre el stem, como la app (prepare_isolated_bass +
           _detect_consensus), y guarda cada corrida por separado, ya en el tiempo original.
construir: 1. agrupa las notas de las tres corridas como pipeline.consensus_notes (misma altura,
              ataque a <= CONSENSUS_TOL, una nota por corrida), pero guarda TODOS los grupos con sus
              votos (1-3), no solo los que el consenso acepta (en_consenso = votos >= 2);
           2. alinea la tab: tempo constante para toda la cancion (histograma de
              validar_umbral_ataque.ajustar, 60-240 bpm, afinado con una recta por minimos cuadrados
              sobre las coincidencias) y despues cada seccion (bloque de COMPASES_SECCION compases) con
              su propio desfase, si el de la recta pasa de MIN_LOCAL_MS (hasta MAX_LOCAL_MS; mas, la
              seccion queda "no_fiable");
           3. control de calidad por seccion (calidad.json) y global;
           4. etiqueta cada grupo emparejandolo uno a uno (+-70 ms) con los ataques de la tab, por orden:
              misma altura, otra octava, nota muerta X, otra nota; desempata por votos y luego por
              distancia. Los ataques de la tab sin ningun grupo salen como filas "faltante";
           5. escribe <carpeta>/notas.csv (una fila por nota) y calidad.json (en <carpeta>, o en --agregados DIR).
           Dobles cuerdas: calidad.json lleva `dobles` por seccion (posiciones con >= 2 ataques de la tab)
           y `dobles_total`; notas.csv, la ultima columna `seccion_dobles` (1 si la seccion tiene dobles).
           No cambia `entra`: solo marca la seccion para que el entrenamiento pueda excluirla.

La referencia es la de herramientas/leer_tab_ug.py: lista de {compas, pos (corcheas desde el compas 1),
dur, ataque, silencio, midi, cuerda (0 = E), traste, tecnica, largo_compas fuera de 4/4}. Compases de
cualquier largo (Rejilla).
La tab solo mide: ningun valor de aqui decide nada en la app.
"""
import csv
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
from validar_umbral_ataque import ajustar  # noqa: E402

TOL = 0.07                 # s: ventana de emparejado con la tab (la de medir_tab_referencia)
COMPASES_SECCION = 8       # una seccion = bloque de 8 compases de la tab
# El largo de cada compas sale de la tab (Rejilla): 8 corcheas en 4/4, 6 en 6/8, 5.5 en 11/16...
BPM_MIN, BPM_MAX = 60.0, 240.0
UMBRAL_MUDO_DB = -20.0     # el de evaluar_a_ciegas: stem callado
VELOCIDADES = pipeline.CONSENSUS_SPEEDS
MIN_NOTAS_LOCAL = 8        # coincidencias minimas para corregir el desfase de una seccion
MIN_LOCAL_MS = 10.0        # por debajo, la seccion se queda con la recta global
MAX_LOCAL_MS = 60.0        # afinado fino de una seccion ya colocada: como mucho esto
# Colocacion de secciones (colocar_secciones). Elegidos con The Strokes, Metric y Odisseo (2026-11-25):
VENTANA_ANCLA_COMPASES = 2     # busqueda sola: +- 2 compases alrededor de la recta global
VENTANA_CONTINUIDAD = 0.5      # s: busqueda junto a la seccion vecina
VENTANA_REANCLA_COMPASES = 8  # busqueda amplia de una seccion que no encaja junto a la vecina
TEMPO_MAX = 0.02               # tempo de una seccion: +-2 % del global (la tab de Hotel California marca 73-74)
COBERTURA_MIN_PCT = 60.0       # ataques de la tab con nota de la misma clase de altura a +-70 ms
CONTRASTE_ANCLA = 1.3          # para anclar (o reanclar) una seccion sola
CONTRASTE_MIN = 1.15           # para aceptar por si sola una seccion lejos de la prediccion
CONTINUIDAD_MAX_MS = 60.0      # ambigua pero a <= 60 ms de donde la pone la vecina: se acepta
# Control de calidad (propuesto con The Strokes, Metric y Odisseo el 2026-11-25; justificacion en
# mediciones/dataset/informe.md). Miden si la tab y el audio se corresponden, no si la app acierta.
QC_MUDO_MAX_PCT = 5.0          # ataques de la tab donde el stem calla
QC_EMPAREJADAS_MIN_PCT = 70.0  # ataques de la tab con algun grupo (1-3 votos, cualquier altura) a +-70 ms
QC_MAD_MAX_MS = 35.0           # dispersion del desfase (media ventana de emparejado)
QC_OTRA_NOTA_MAX_PCT = 15.0    # emparejadas con otra nota (no octava): por encima, la altura de la tab no vale
# Dobles cuerdas (>= 2 ataques de la tab en la misma posicion): `dobles` por seccion y columna `seccion_dobles`.
# NO cambia `entra`; solo marca la seccion para poder excluirla al entrenar (zona con dobles cuerdas: la
# alineacion y la etiqueta de la segunda voz no estan validadas).


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---------------------------------------------------------------- 1. corridas
def cmd_corridas(stem: Path, salida: Path):
    with tempfile.TemporaryDirectory(prefix="dataset_") as tmp:
        tmp = Path(tmp)
        src = tmp / ("entrada" + stem.suffix.lower())
        src.write_bytes(stem.read_bytes())
        bass = pipeline.prepare_isolated_bass(src, tmp)
        _notas, stats, runs = pipeline._detect_consensus(bass, tmp, lambda t: print("  ", t, flush=True))
    if runs is None or len(runs) != len(VELOCIDADES):
        raise SystemExit(f"faltan corridas: {0 if runs is None else len(runs)} de {len(VELOCIDADES)}")
    datos = {"stem": str(stem), "sha256": sha256(stem), "velocidades": list(VELOCIDADES),
             "corridas": {f"{v:g}" if v != 1.0 else "1.0": r for v, r in zip(VELOCIDADES, runs)},
             "stats": stats}
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(datos), encoding="utf-8")
    print("corridas:", {k: len(v) for k, v in datos["corridas"].items()}, "consenso:", stats)


def leer_corridas(ruta: Path):
    d = json.loads(ruta.read_text(encoding="utf-8"))
    claves = list(d["corridas"].keys())          # "1.0", "0.8", "0.5"
    return claves, [[tuple(n) for n in d["corridas"][k]] for k in claves], d


# ---------------------------------------------------------------- 2. grupos de consenso
def grupos(runs, tol=pipeline.CONSENSUS_TOL):
    """Mismo agrupado que pipeline.consensus_notes, sin descartar ningun grupo."""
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
        starts = sorted(x[0] for x in c)
        ends = sorted(x[1] for x in c)
        mid = len(c) // 2
        s, e = starts[mid], max(ends[mid], starts[mid])
        out.append({"inicio": s, "fin": e, "midi": c[0][2], "miembros": {x[4]: x for x in c}})
    out.sort(key=lambda g: g["inicio"])
    return out


# ---------------------------------------------------------------- 3. alineacion
def ataques(ref):
    return [e for e in ref if e["ataque"]]


class Rejilla:
    """Compases de la tab con su largo real (corcheas): inicio de cada compas = la posicion mas baja de
    sus eventos (leer_tab_ug.py pone un evento al principio de cada compas). En 4/4 todos miden 8."""
    def __init__(self, ref):
        ini = {}
        for e in ref:
            ini[e["compas"]] = min(ini.get(e["compas"], e["pos"]), e["pos"])
        self.n = max(ini)
        largos = [ini[c + 1] - ini[c] for c in range(1, self.n) if c in ini and c + 1 in ini]
        self.tipico = float(np.median(largos)) if largos else 8.0
        ultimo = next((e.get("largo_compas", 8.0) for e in ref if e["compas"] == self.n), 8.0)
        self.ini = [0.0] * (self.n + 2)
        for c in range(1, self.n + 2):
            if c in ini:
                self.ini[c] = ini[c]
            elif c - 1 >= 1:
                self.ini[c] = self.ini[c - 1] + (ultimo if c - 1 == self.n else self.tipico)

    def inicio(self, compas):
        """Corchea en que empieza el compas (fuera de la tab: se extrapola con el largo tipico)."""
        if compas < 1:
            return (compas - 1) * self.tipico
        if compas > self.n + 1:
            return self.ini[self.n + 1] + (compas - self.n - 1) * self.tipico
        return self.ini[compas]

    def compas_de(self, pos):
        if pos < 0:
            return 0
        if pos >= self.ini[self.n + 1]:
            return self.n + 1 + int((pos - self.ini[self.n + 1]) // self.tipico)
        return int(np.searchsorted(self.ini[1:self.n + 2], pos, side="right"))


def seccion_de(compas):
    a = (compas - 1) // COMPASES_SECCION * COMPASES_SECCION + 1
    return f"c{a:03d}-{a + COMPASES_SECCION - 1:03d}"


def ajuste_lineal(pares):
    """Tempo constante por minimos cuadrados: inicio = T + pos * P sobre las parejas (pos, inicio).
    Dos pasadas; la segunda sin las parejas a mas de TOL / 2 de la recta."""
    pos = np.array([p for p, _ in pares])
    t = np.array([x for _, x in pares])
    P, T = np.polyfit(pos, t, 1)
    ok = np.abs(t - (T + pos * P)) <= TOL / 2
    P, T = np.polyfit(pos[ok], t[ok], 1)
    return float(T), float(P), int(ok.sum())


def deriva_de(info_sec, clave, T, P, rej):
    """Pendiente del desfase mediano por seccion frente al tiempo (ms por minuto)."""
    xs = [(T + rej.inicio(int(n[1:4])) * P, i[clave]) for n, i in info_sec.items()
          if i.get(clave) is not None and i["coinciden"] >= 8]
    if len(xs) < 3:
        return None
    x = np.array([a for a, _ in xs])
    yv = np.array([b for _, b in xs])
    return {"ms_por_minuto": round(float(np.polyfit(x, yv, 1)[0]) * 60, 2), "secciones": len(xs),
            "primera_ms": xs[0][1], "ultima_ms": xs[-1][1],
            "rango_ms": round(float(yv.max() - yv.min()), 1)}


def cobertura(t_esp, pcs, on_pc):
    """t_esp: (colocaciones, ataques). Por colocacion, ataques de la tab con una nota del consenso de la
    misma clase de altura (misma nota u otra octava) a <= TOL."""
    hit = np.zeros(t_esp.shape, dtype=bool)
    for pc in np.unique(pcs):
        arr = on_pc.get(int(pc))
        if arr is None or not len(arr):
            continue
        cols = pcs == pc
        t = t_esp[:, cols]
        i = np.searchsorted(arr, t)
        der = np.abs(arr[np.minimum(i, len(arr) - 1)] - t)
        izq = np.abs(t - arr[np.maximum(i - 1, 0)])
        hit[:, cols] = np.minimum(der, izq) <= TOL
    return hit.sum(axis=1)


def buscar(lista, pos0, on_pc, t_pred, P, ventana, cerca=None):
    """Mejor colocacion de una seccion: inicio t0 en t_pred +- ventana (paso 10 ms) y corchea P*f
    (f en 1 +- TEMPO_MAX). Puntaje = ataques con nota de la misma clase de altura a <= TOL.
    Con `cerca` (s): la continuidad es el dato previo. Gana la mejor colocacion a <= cerca de t_pred,
    salvo que una lejana cubra >= CONTRASTE_MIN veces mas ataques (`ventaja_lejos`).
    `contraste`: puntaje de la elegida / mejor puntaje a >= media corchea de ella (1 = ambigua)."""
    pos = np.array([e["pos"] for e in lista]) - pos0
    pcs = np.array([e["midi"] % 12 for e in lista])
    ds = np.arange(-ventana, ventana + 1e-9, 0.01)
    total, junto = None, None

    def mejor_de(sc, idx, f):
        top = sc[idx].max()
        cand = idx[sc[idx] >= top - max(1, 0.03 * top)] if top else idx[[len(idx) // 2]]
        k = int(cand[np.argmin(np.abs(ds[cand]))])          # entre empatadas, la mas cercana
        lejos = np.abs(ds - ds[k]) >= P / 2
        seg = int(sc[lejos].max()) if lejos.any() else 0
        return dict(t0=float(t_pred + ds[k]), P=float(P * f), f=float(f), puntaje=int(sc[k]), segundo=seg,
                    desv_ms=round(float(ds[k]) * 1000, 1))

    def gana(c, m):
        return m is None or c["puntaje"] > m["puntaje"] or (
            c["puntaje"] == m["puntaje"] and abs(c["f"] - 1) < abs(m["f"] - 1))

    todo = np.arange(len(ds))
    junto_idx = np.where(np.abs(ds) <= cerca)[0] if cerca is not None else None
    for f in np.round(np.arange(1 - TEMPO_MAX, 1 + TEMPO_MAX + 1e-9, 0.004), 3):
        t_esp = t_pred + ds[:, None] + pos[None, :] * P * f
        sc = cobertura(t_esp, pcs, on_pc)
        c = mejor_de(sc, todo, f)
        if gana(c, total):
            total = c
        if junto_idx is not None and len(junto_idx):
            c = mejor_de(sc, junto_idx, f)
            if gana(c, junto):
                junto = c
    mejor = total
    if junto is not None:
        ventaja = total["puntaje"] / junto["puntaje"] if junto["puntaje"] else float("inf")
        if ventaja < CONTRASTE_MIN:
            mejor = junto
        mejor = dict(mejor, ventaja_lejos=round(ventaja, 3))
    mejor["contraste"] = round(mejor["puntaje"] / mejor["segundo"], 3) if mejor["segundo"] else None
    mejor["cobertura_pct"] = round(100 * mejor["puntaje"] / len(lista), 1)
    # afinado: la rejilla de busqueda admite +-TOL, asi que el tempo sale aproximado y la prediccion para
    # la seccion vecina se iria corriendo. Recta por minimos cuadrados sobre las parejas (misma clase de
    # altura, la nota mas cercana a <= TOL), dos pasadas; el tempo se queda en P * (1 +- TEMPO_MAX).
    t_esp = mejor["t0"] + pos * mejor["P"]
    par = []
    for k, (t, pc) in enumerate(zip(t_esp, pcs)):
        arr = on_pc.get(int(pc))
        if arr is None or not len(arr):
            continue
        i = int(np.argmin(np.abs(arr - t)))
        if abs(arr[i] - t) <= TOL:
            par.append((pos[k], arr[i]))
    if len(par) >= MIN_NOTAS_LOCAL:
        x = np.array([a for a, _ in par])
        yv = np.array([b for _, b in par])
        Pn, t0n = np.polyfit(x, yv, 1)
        ok = np.abs(yv - (t0n + x * Pn)) <= TOL / 2
        if ok.sum() >= MIN_NOTAS_LOCAL and np.ptp(x[ok]) > 0:
            Pn, t0n = np.polyfit(x[ok], yv[ok], 1)
        if (1 - TEMPO_MAX) * P <= Pn <= (1 + TEMPO_MAX) * P:
            # desvio frente a la prediccion medido en la nota mediana de la seccion (el inicio de la
            # recta se mueve con la pendiente aunque las notas no se muevan)
            mid = float(np.median(pos))
            mejor.update(t0=float(t0n), P=float(Pn), f=round(float(Pn / P), 4),
                         desv_ms=round(float((t0n + mid * Pn) - (t_pred + mid * P)) * 1000, 1))
    # cobertura de ritmo (cualquier altura) en la colocacion final
    todos = on_pc["todos"]
    t = mejor["t0"] + pos * mejor["P"]
    i = np.searchsorted(todos, t)
    d = np.minimum(np.abs(todos[np.minimum(i, len(todos) - 1)] - t), np.abs(t - todos[np.maximum(i - 1, 0)]))
    mejor["ritmo_pct"] = round(100 * float((d <= TOL).mean()), 1)
    return mejor


def colocar_secciones(nombres, sec_ata, on_pc, T, P, dur, rej):
    """Alinea cada seccion con su propio inicio y tempo, con continuidad entre secciones.

    1. Cada seccion se busca sola alrededor de la recta global (+- VENTANA_ANCLA_COMPASES compases).
    2. Ancla: la de mas ataques cubiertos x contraste, con contraste >= CONTRASTE_ANCLA.
    3. Desde el ancla hacia delante y hacia atras: cada seccion se busca donde acaba (o empieza) la
       vecina, +- VENTANA_CONTINUIDAD s.
    4. Cada colocacion se afina con una recta sobre sus parejas (ver buscar).
    5. Gana la colocacion junto a la prediccion (<= CONTINUIDAD_MAX_MS) salvo que una lejana cubra
       >= CONTRASTE_MIN veces mas ataques. Fiable si queda junto a la prediccion con cobertura de ritmo
       (cualquier altura) >= COBERTURA_MIN_PCT, o lejos con cobertura de altura >= COBERTURA_MIN_PCT.
       Si no, busqueda amplia (+- VENTANA_REANCLA_COMPASES, en el sentido de la pasada): "reanclada" si
       cubre >= COBERTURA_MIN_PCT con contraste >= CONTRASTE_ANCLA. Si tampoco, "no_fiable", y la
       siguiente se predice desde la ultima fiable.
    Una seccion con menos de MIN_NOTAS_LOCAL ataques con altura queda "pocas_notas"."""
    pos0 = {n: rej.inicio(int(n[1:4])) for n in nombres}
    span = {n: rej.inicio(int(n[1:4]) + COMPASES_SECCION) - pos0[n] for n in nombres}   # corcheas
    span_pos = {pos0[n]: span[n] for n in nombres}
    sola = {}
    for n in nombres:
        if len(sec_ata[n]) >= MIN_NOTAS_LOCAL:
            sola[n] = buscar(sec_ata[n], pos0[n], on_pc, T + pos0[n] * P, P, VENTANA_ANCLA_COMPASES * rej.tipico * P)
    out = {n: dict(modo="pocas_notas", t0=T + pos0[n] * P, P=P, pos0=pos0[n]) for n in nombres}
    validas = [n for n in sola if (sola[n]["contraste"] or 0) >= CONTRASTE_ANCLA
               and sola[n]["cobertura_pct"] >= COBERTURA_MIN_PCT]
    if not validas:
        for n in sola:
            out[n] = dict(sola[n], modo="no_fiable", pos0=pos0[n])
        return out
    ancla = max(validas, key=lambda n: sola[n]["puntaje"] * sola[n]["contraste"])
    out[ancla] = dict(sola[ancla], modo="ancla", pos0=pos0[ancla])
    i0 = nombres.index(ancla)
    for paso in (1, -1):
        prev = out[ancla]
        i = i0 + paso
        while 0 <= i < len(nombres):
            n = nombres[i]
            if n not in sola:
                i += paso
                continue
            if prev is not None:
                if paso == 1:   # empieza donde acaba la anterior (las secciones son contiguas)
                    t_pred = prev["t0"] + (pos0[n] - prev["pos0"]) * prev["P"]
                else:           # acaba donde empieza la siguiente
                    t_pred = prev["t0"] - (prev["pos0"] - pos0[n]) * prev["P"]
                c = buscar(sec_ata[n], pos0[n], on_pc, t_pred, P, VENTANA_CONTINUIDAD,
                           cerca=CONTINUIDAD_MAX_MS / 1000)
                c["f"] = round(c["P"] / P, 4)
                # junto a donde la pone la vecina: basta el ritmo (la altura de la tab puede no valer,
                # como en Odisseo); lejos: hace falta la altura y una colocacion sin ambiguedad
                if abs(c["desv_ms"]) <= CONTINUIDAD_MAX_MS:
                    ok = c["ritmo_pct"] >= COBERTURA_MIN_PCT
                else:           # buscar ya exigio ventaja_lejos >= CONTRASTE_MIN
                    ok = c["cobertura_pct"] >= COBERTURA_MIN_PCT
                modo = "continua" if ok else "no_fiable"
                if not ok:
                    # busqueda amplia: la tab y la grabacion pueden diferir en unos compases (un solo
                    # mas largo, un final distinto). Se busca a +- VENTANA_REANCLA_COMPASES de la
                    # prediccion, nunca hacia atras en el tiempo, y solo se acepta sin ambiguedad. En
                    # toda la cancion no: con estribillos repetidos se iba a otra repeticion (Hotel
                    # California c.33-40 a 52 s; Dark Necessities c.89-96 a 31 s).
                    # hacia delante: despues del final de la ultima fiable; hacia atras: acabar antes de
                    # su inicio. Largo de cada seccion con sus compases reales (Rejilla).
                    largo = (span_pos[prev["pos0"]] if paso == 1 else span[n]) * prev["P"]
                    margen = VENTANA_REANCLA_COMPASES * rej.tipico * prev["P"]
                    if paso == 1:
                        lo = max(prev["t0"] + largo - VENTANA_CONTINUIDAD, t_pred - margen)
                        hi = min(dur - 0.5 * largo, t_pred + margen)
                    else:
                        lo = max(0.0, t_pred - margen)
                        hi = min(prev["t0"] - largo + VENTANA_CONTINUIDAD, t_pred + margen)
                    if hi - lo > 2 * VENTANA_CONTINUIDAD:
                        a = buscar(sec_ata[n], pos0[n], on_pc, (lo + hi) / 2, P, (hi - lo) / 2)
                        if a["cobertura_pct"] >= COBERTURA_MIN_PCT and (a["contraste"] or 0) >= CONTRASTE_ANCLA:
                            c, ok, modo = dict(a, desv_ms=round((a["t0"] - t_pred) * 1000, 1)), True, "reanclada"
            else:               # sin vecina fiable: se busca sola
                c = sola[n]
                ok = c["cobertura_pct"] >= COBERTURA_MIN_PCT and (c["contraste"] or 0) >= CONTRASTE_ANCLA
                modo = "reanclada" if ok else "no_fiable"
            out[n] = dict(c, modo=modo, pos0=pos0[n])
            if ok:              # si no, la siguiente se predice desde la ultima fiable
                prev = out[n]
            i += paso
    return out


# ---------------------------------------------------------------- 4. emparejado y etiquetas
CLASES = ["coincide", "octava", "muerta", "otra_nota"]


def emparejar(gs, ata, t_de):
    """Uno a uno, por orden: clase, mas votos, menos distancia. Devuelve {indice_grupo: (a, clase, dt)}."""
    on = np.array([g["inicio"] for g in gs])
    alturas_pos = {}                     # dobles cuerdas: alturas de la tab en la misma posicion
    for e in ata:
        alturas_pos.setdefault(e["pos"], set()).add(e.get("midi"))
    pares = []
    for a, e in enumerate(ata):
        te = t_de(e)
        if te is None:
            continue
        i0, i1 = np.searchsorted(on, te - TOL), np.searchsorted(on, te + TOL, side="right")
        for b in range(i0, i1):
            g = gs[b]
            dt = g["inicio"] - te
            if e.get("midi") is None:
                c = 2
            elif g["midi"] == e["midi"]:
                c = 0
            elif abs(g["midi"] - e["midi"]) % 12 == 0:
                c = 1
            else:
                # en una doble cuerda, una nota con la altura de la OTRA voz no es "otra nota" de esta:
                # si esa voz ya tiene pareja, la nota es una duplicada (sobra)
                if g["midi"] in alturas_pos[e["pos"]]:
                    continue
                c = 3
            pares.append((c, -len(g["miembros"]), abs(dt), a, b, dt))
    pares.sort()
    usa, out = set(), {}
    for c, _v, _d, a, b, dt in pares:
        if a in usa or b in out:
            continue
        usa.add(a)
        out[b] = (a, CLASES[c], dt)
    return out


def sonando(por_pos, q):
    """Evento de la tab que suena en la posicion q (sigue ligaduras hacia atras). None si silencio."""
    while q in por_pos and not por_pos[q]["ataque"]:
        if por_pos[q].get("silencio"):
            return None
        q = max((x for x in por_pos if x < q), default=None)
        if q is None:
            return None
    return por_pos.get(q)


def nivel_db(y, sr, t, vent=0.15, hop=512, _cache={}):
    """RMS maximo en los vent s que siguen a t, en dB frente al percentil 95 del stem (como
    evaluar_a_ciegas.faltan_stem_mudo)."""
    clave = id(y)
    if clave not in _cache:
        n = len(y) // hop
        rms = np.sqrt(np.mean(np.asarray(y[:n * hop], dtype=np.float64).reshape(n, hop) ** 2, axis=1))
        _cache.clear()
        _cache[clave] = (rms, np.percentile(rms, 95) + 1e-12)
    rms, ref = _cache[clave]
    a = max(0, int(t * sr / hop))
    b = min(len(rms), int((t + vent) * sr / hop) + 1)
    nivel = rms[a:b].max() if b > a else 0.0
    return float(20 * np.log10(nivel / ref + 1e-12))


# ---------------------------------------------------------------- 5. construir
def cmd_construir(stem: Path, ruta_corridas: Path, ruta_ref: Path, cancion: str, carpeta: Path, agregados: Path = None):
    claves, runs, meta = leer_corridas(ruta_corridas)
    if meta.get("sha256") and meta["sha256"] != sha256(stem):
        raise SystemExit("el stem no es el de las corridas (sha256 distinto)")
    ref = json.loads(ruta_ref.read_text(encoding="utf-8"))
    ata = ataques(ref)
    por_pos = {e["pos"]: e for e in ref}
    rej = Rejilla(ref)

    with tempfile.TemporaryDirectory(prefix="dataset_") as tmp:
        bass = pipeline.prepare_isolated_bass(stem, Path(tmp))
        y, sr = pipeline.load_mono(bass)
    dur = len(y) / sr

    gs = grupos(runs)
    consenso = [(g["inicio"], g["fin"], g["midi"]) for g in gs if len(g["miembros"]) >= pipeline.CONSENSUS_MIN_VOTES]

    # --- alineacion global (tempo constante): histograma y despues recta por minimos cuadrados
    mejores = ajustar(ref, consenso, dur, BPM_MIN, BPM_MAX)
    votos, bpm_hist, T_hist = mejores[0]
    otro = next((m for m in mejores if abs(m[1] - bpm_hist) > 0.5), None)
    P_hist = 60.0 / bpm_hist / 2
    ata_sec = [seccion_de(e["compas"]) for e in ata]
    nombres = sorted(set(ata_sec))
    cuenta_pos = {}                       # ataques de la tab por posicion, por seccion
    for a, e in enumerate(ata):
        d = cuenta_pos.setdefault(ata_sec[a], {})
        d[e["pos"]] = d.get(e["pos"], 0) + 1
    dobles_sec = {n: sum(1 for c in d.values() if c >= 2) for n, d in cuenta_pos.items()}

    def parejas(t_de):
        emp = emparejar(gs, ata, t_de)
        return emp, [(ata[a]["pos"], gs[b]["inicio"]) for b, (a, c, _dt) in emp.items()
                     if c == "coincide" and len(gs[b]["miembros"]) >= pipeline.CONSENSUS_MIN_VOTES]

    emp_hist, par = parejas(lambda e: T_hist + e["pos"] * P_hist)
    T, P, n_recta = ajuste_lineal(par)
    bpm = 60.0 / P / 2

    def residuos(emp, t_de):
        """Desfase mediano y MAD (ms) de las emparejadas con consenso (misma altura u otra octava: el
        instante vale igual), por seccion de la tab."""
        por = {n: [] for n in nombres}
        for b, (a, c, _dt) in emp.items():
            if c in ("coincide", "octava") and len(gs[b]["miembros"]) >= pipeline.CONSENSUS_MIN_VOTES:
                por[ata_sec[a]].append((gs[b]["inicio"] - t_de(ata[a])) * 1000)
        return {n: (len(v), float(np.median(v)) if v else None,
                    float(np.median(np.abs(np.array(v) - np.median(v)))) if v else None) for n, v in por.items()}

    res_hist = residuos(emp_hist, lambda e: T_hist + e["pos"] * P_hist)
    emp_glob, _ = parejas(lambda e: T + e["pos"] * P)
    res_glob = residuos(emp_glob, lambda e: T + e["pos"] * P)

    # compases que el lector no leyo bien (preparar_referencia.py): no cuentan para alinear ni entran
    no_fiables = {e["compas"] for e in ref if e.get("compas_fiable") is False}

    def fiable_de(c):
        return c not in no_fiables

    # --- alineacion por secciones (ver colocar_secciones): inicio y tempo propios de cada seccion
    on_pc = {}
    for s0, _e, m in consenso:
        on_pc.setdefault(m % 12, []).append(s0)
    on_pc = {k: np.array(sorted(v)) for k, v in on_pc.items()}
    on_pc["todos"] = np.array(sorted(s0 for s0, _e, _m in consenso))
    sec_ata = {n: [e for a, e in enumerate(ata) if ata_sec[a] == n and e.get("midi") is not None
                   and fiable_de(e["compas"])] for n in nombres}
    coloc = colocar_secciones(nombres, sec_ata, on_pc, T, P, dur, rej)

    # afinado fino: desfase mediano de las emparejadas de cada seccion colocada (hasta MAX_LOCAL_MS)
    def t_base(q, n):
        c = coloc.get(n)
        if not c or c["modo"] in ("no_fiable", "pocas_notas"):
            return T + q * P
        return c["t0"] + (q - c["pos0"]) * c["P"]

    sec_de_pos = {e["pos"]: seccion_de(e["compas"]) for e in ref}
    emp0 = emparejar(gs, ata, lambda e: t_base(e["pos"], sec_de_pos[e["pos"]]))
    res0 = residuos(emp0, lambda e: t_base(e["pos"], sec_de_pos[e["pos"]]))
    desf, modo = {}, {}
    for n in nombres:
        k, med, _mad = res0[n]
        modo[n] = coloc[n]["modo"]
        desf[n] = med / 1000 if (modo[n] not in ("no_fiable", "pocas_notas") and k >= MIN_NOTAS_LOCAL
                                 and med is not None and MIN_LOCAL_MS < abs(med) <= MAX_LOCAL_MS) else 0.0

    def t_pos(q):
        n = sec_de_pos.get(q, seccion_de(rej.compas_de(q)))
        return t_base(q, n) + desf.get(n, 0.0)

    def t_de(e):
        return t_pos(e["pos"])

    # posicion en la tab de un instante (para las notas sin pareja): la seccion colocada que lo contiene
    tramos = sorted((c["t0"] + desf[n], c["pos0"], c["P"], n) for n, c in coloc.items()
                    if c["modo"] not in ("no_fiable", "pocas_notas"))
    span_de = {n: rej.inicio(int(n[1:4]) + COMPASES_SECCION) - rej.inicio(int(n[1:4])) for n in nombres}

    def pos_de_t(t):
        for t0, p0, Ps, n in reversed(tramos):
            if t0 - TOL <= t <= t0 + span_de[n] * Ps + TOL:
                return p0 + (t - t0) / Ps
        return (t - T) / P

    emp = emparejar(gs, ata, t_de)
    res_fin = residuos(emp, t_de)
    emparejado_tab = {a: b for b, (a, _c, _dt) in emp.items()}
    ata_matched_pos = {ata[a]["pos"] for a in emparejado_tab}
    p_max = max(e["pos"] for e in ref)

    filas = []
    for b, g in enumerate(gs):
        mi = g["miembros"]
        p = pos_de_t(g["inicio"])
        compas = rej.compas_de(p) if p >= -0.5 else 0
        fila = {
            "cancion": cancion, "seccion": seccion_de(compas) if 1 <= compas and p <= p_max + 1 else "fuera",
            "fila": "detectada", "inicio": round(g["inicio"], 4), "fin": round(g["fin"], 4),
            "duracion": round(g["fin"] - g["inicio"], 4), "midi": g["midi"],
            "amp_media": round(float(np.mean([x[3] for x in mi.values()])), 4),
            "amp_max": round(float(max(x[3] for x in mi.values())), 4),
            "votos": len(mi), "en_consenso": int(len(mi) >= pipeline.CONSENSUS_MIN_VOTES),
        }
        for r, clave in enumerate(claves):
            k = "x" + clave.replace(".", "")[:2].ljust(2, "0")     # "1.0" -> x10, "0.8" -> x08
            x = mi.get(r)
            fila[f"en_{k}"] = int(x is not None)
            fila[f"dur_{k}"] = round(x[1] - x[0], 4) if x else ""
            fila[f"amp_{k}"] = round(x[3], 4) if x else ""
        ar = pipeline.attack_ratio(y, sr, g["inicio"])
        fila["ataque"] = round(min(ar, 1e3), 4)
        fila["nivel_db"] = round(nivel_db(y, sr, g["inicio"]), 2)
        fila["pos_rejilla"] = round(p, 3)
        if b in emp:
            a, clase, dt = emp[b]
            e = ata[a]
            fila["seccion"] = ata_sec[a]          # la seccion de una emparejada es la de su nota de la tab
            fila.update(etiqueta=clase, sobra_tipo="", dt_ms=round(dt * 1000, 1))
        else:
            e = None
            fila.update(etiqueta="sobra", sobra_tipo=tipo_sobra(g, p, p_max, t_pos, por_pos, ata_matched_pos),
                        dt_ms="")
        for k in ("compas", "pos", "dur", "midi", "cuerda", "traste", "tecnica"):
            fila[f"tab_{k}"] = "" if e is None or e.get(k) is None else e.get(k)
        fila["compas_fiable"] = int(fiable_de(e["compas"] if e is not None else compas))
        filas.append(fila)

    for a, e in enumerate(ata):
        if a in emparejado_tab:
            continue
        te = t_de(e)
        fila = {"cancion": cancion, "seccion": ata_sec[a], "fila": "faltante",
                "inicio": round(te, 4), "nivel_db": round(nivel_db(y, sr, te), 2) if 0 <= te < dur else "",
                "pos_rejilla": e["pos"], "etiqueta": "faltante", "sobra_tipo": ""}
        for k in ("compas", "pos", "dur", "midi", "cuerda", "traste", "tecnica"):
            fila[f"tab_{k}"] = "" if e.get(k) is None else e.get(k)
        fila["compas_fiable"] = int(fiable_de(e["compas"]))
        filas.append(fila)

    # --- control de calidad por seccion
    info_sec = {}
    for n in nombres:
        n_tab = sum(1 for a, x in enumerate(ata_sec) if x == n and fiable_de(ata[a]["compas"]))
        n_tab_todos = sum(1 for x in ata_sec if x == n)
        det = [f for f in filas if f["seccion"] == n and f["fila"] == "detectada" and f["compas_fiable"]]
        emp_sec = [f for f in det if f["etiqueta"] != "sobra"]
        con_alt = [f for f in emp_sec if f["etiqueta"] in ("coincide", "octava", "otra_nota")]
        falt = [f for f in filas if f["seccion"] == n and f["fila"] == "faltante" and f["compas_fiable"]]
        mudo = sum(1 for f in falt if f["nivel_db"] == "" or f["nivel_db"] < UMBRAL_MUDO_DB)
        k, med, mad = res_fin[n]
        if not n_tab:
            info_sec[n] = dict(ataques_tab=0, ataques_tab_todos=n_tab_todos, alineacion=modo[n],
                               desfase_local_ms=round(desf[n] * 1000, 1), coinciden=k,
                               **{c: None for c in ("desfase_mediano_ms", "desfase_mad_ms", "desfase_hist_ms",
                                                    "desfase_recta_ms", "emparejadas_pct",
                                                    "emparejadas_consenso_pct", "otra_nota_pct", "octava_pct",
                                                    "stem_mudo_pct")},
                               faltantes=0, faltantes_stem_mudo=0, sobran=0, sobran_consenso=0,
                               entra=False, motivos=["ningun compas fiable"], altura_fiable=False)
            continue
        info_sec[n] = dict(
            ataques_tab=n_tab, ataques_tab_todos=n_tab_todos, alineacion=modo[n],
            colocacion=coloc[n], desfase_local_ms=round(desf[n] * 1000, 1),
            coinciden=k, desfase_mediano_ms=None if med is None else round(med, 1),
            desfase_mad_ms=None if mad is None else round(mad, 1),
            desfase_hist_ms=None if res_hist[n][1] is None else round(res_hist[n][1], 1),
            desfase_recta_ms=None if res_glob[n][1] is None else round(res_glob[n][1], 1),
            emparejadas_pct=round(100 * len(emp_sec) / n_tab, 1),
            emparejadas_consenso_pct=round(100 * sum(f["en_consenso"] for f in emp_sec) / n_tab, 1),
            otra_nota_pct=round(100 * sum(f["etiqueta"] == "otra_nota" for f in con_alt) / len(con_alt), 1)
            if con_alt else None,
            octava_pct=round(100 * sum(f["etiqueta"] == "octava" for f in con_alt) / len(con_alt), 1)
            if con_alt else None,
            faltantes=len(falt), faltantes_stem_mudo=mudo, stem_mudo_pct=round(100 * mudo / n_tab, 1),
            sobran=sum(f["etiqueta"] == "sobra" for f in det),
            sobran_consenso=sum(f["etiqueta"] == "sobra" and f["en_consenso"] for f in det))
        i = info_sec[n]
        motivos = []
        if i["alineacion"] in ("no_fiable", "pocas_notas"):
            motivos.append(f"alineacion {i['alineacion']}")
        if i["stem_mudo_pct"] > QC_MUDO_MAX_PCT:
            motivos.append(f"stem mudo {i['stem_mudo_pct']} % > {QC_MUDO_MAX_PCT}")
        if i["emparejadas_pct"] < QC_EMPAREJADAS_MIN_PCT:
            motivos.append(f"emparejadas {i['emparejadas_pct']} % < {QC_EMPAREJADAS_MIN_PCT}")
        if i["desfase_mad_ms"] is not None and i["desfase_mad_ms"] > QC_MAD_MAX_MS:
            motivos.append(f"MAD {i['desfase_mad_ms']} ms > {QC_MAD_MAX_MS}")
        i["entra"] = not motivos
        i["motivos"] = motivos
        i["altura_fiable"] = i["entra"] and i["otra_nota_pct"] is not None and i["otra_nota_pct"] <= QC_OTRA_NOTA_MAX_PCT

    for n, i in info_sec.items():
        i["dobles"] = dobles_sec.get(n, 0)

    for f in filas:
        i = info_sec.get(f["seccion"])
        f["seccion_entra"] = int(bool(i and i["entra"]))
        f["altura_fiable"] = int(bool(i and i["altura_fiable"]))
        f["entra"] = int(f["seccion_entra"] and f["compas_fiable"])
        f["seccion_dobles"] = int(dobles_sec.get(f["seccion"], 0) >= 1)

    deriva = {"histograma": deriva_de(info_sec, "desfase_hist_ms", T, P, rej),
              "recta": deriva_de(info_sec, "desfase_recta_ms", T, P, rej),
              "final": deriva_de(info_sec, "desfase_mediano_ms", T, P, rej)}

    calidad = {
        "cancion": cancion, "stem": str(stem), "referencia": str(ruta_ref),
        "alineacion_global": {"histograma": {"bpm": round(bpm_hist, 3), "T_compas1": round(T_hist, 4),
                                             "votos": votos,
                                             "segundo_pico": {"bpm": otro[1], "votos": otro[0]} if otro else None},
                              "recta": {"bpm": round(bpm, 4), "T_compas1": round(T, 4), "parejas": n_recta}},
        "deriva": deriva, "secciones": info_sec,
        # instante de cada barra de compas de la tab segun la alineacion (solo secciones colocadas): la
        # referencia para medir donde pone la app sus compases (herramientas/medir_compases.py)
        "compases": [dict(compas=c, t=round(t_pos(rej.inicio(c)), 4), largo=rej.inicio(c + 1) - rej.inicio(c),
                          seccion=seccion_de(c), entra=bool(info_sec.get(seccion_de(c), {}).get("entra")),
                          fiable=fiable_de(c))
                     for c in range(1, rej.n + 1)
                     if coloc.get(seccion_de(c), {}).get("modo") not in (None, "no_fiable", "pocas_notas")],
        "totales": {
            "grupos": len(gs), "grupos_consenso": len(consenso), "ataques_tab": len(ata),
            **{c: sum(f["etiqueta"] == c for f in filas) for c in CLASES + ["sobra", "faltante"]},
            "compases_no_fiables": sorted(no_fiables),
            "filas_que_entran": sum(f["entra"] for f in filas),
            "dobles_total": sum(dobles_sec.values()),
        },
    }
    carpeta.mkdir(parents=True, exist_ok=True)
    agregados = agregados or carpeta
    agregados.mkdir(parents=True, exist_ok=True)
    (agregados / "calidad.json").write_text(json.dumps(calidad, ensure_ascii=False, indent=1), encoding="utf-8")
    columnas = []
    for f in filas:
        for k in f:
            if k not in columnas:
                columnas.append(k)
    columnas.remove("seccion_dobles")
    columnas.append("seccion_dobles")      # siempre la ultima: las demas columnas no se mueven
    with (carpeta / "notas.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=columnas)
        w.writeheader()
        for f in filas:
            w.writerow(f)
    print(f"{cancion}: histograma {bpm_hist:.2f} bpm (votos {votos:.0f}"
          + (f"; segundo pico {otro[1]:.2f} bpm, {otro[0]:.0f})" if otro else ")")
          + f"; recta {bpm:.3f} bpm, compas 1 en {T:.3f} s ({n_recta} parejas)")
    print("totales:", calidad["totales"])
    for k, v in deriva.items():
        print(f"deriva {k}:", v)
    cols = ["ataques_tab", "alineacion", "desfase_hist_ms", "desfase_recta_ms", "desfase_mediano_ms",
            "desfase_mad_ms", "emparejadas_pct", "emparejadas_consenso_pct", "otra_nota_pct", "octava_pct",
            "stem_mudo_pct", "sobran", "entra", "altura_fiable"]
    cortos = ["tab", "alin", "dHist", "dRecta", "dFin", "mad", "emp%", "cons%", "otra%", "oct%", "mudo%", "sobr",
              "entra", "altura"]
    print(f"compases no fiables (lector): {len(no_fiables)}; filas que entran: "
          f"{sum(f['entra'] for f in filas)} de {len(filas)}")
    print(f"{'seccion':<9}" + "".join(c.rjust(8) for c in cortos))
    for n, i in info_sec.items():
        c = coloc[n]
        extra = (f"  | f {c.get('f', 1):.3f} desv {c.get('desv_ms', '-')} cob {c.get('cobertura_pct', '-')} "
                 f"contr {c.get('contraste', '-')} ritmo {c.get('ritmo_pct', '-')} vlej {c.get('ventaja_lejos', '-')}") if "puntaje" in c else ""
        print(f"{n:<9}" + "".join(str(i[k] if i.get(k) is not None else "-")[:7].rjust(8) for k in cols) + extra)


def tipo_sobra(g, p, p_max, t_pos, por_pos, ata_matched_pos):
    if p < -0.5 or p > p_max + 1:
        return "fuera_de_la_tab"
    cerca = [q for q in por_pos if abs(t_pos(q) - g["inicio"]) <= TOL]
    if not cerca:
        return "fuera_de_la_rejilla"
    q = min(cerca, key=lambda x: abs(t_pos(x) - g["inicio"]))
    e = por_pos[q]
    if e.get("silencio"):
        return "silencio"
    if e["ataque"]:
        if e.get("midi") is not None and abs(g["midi"] - e["midi"]) % 12 == 0 and g["midi"] != e["midi"]:
            return "octava_de_nota_emparejada" if q in ata_matched_pos else "octava"
        if e.get("midi") == g["midi"]:
            return "duplicada"
        return "ataque_doble_otra_altura"
    s = sonando(por_pos, q)
    if s and s.get("midi") == g["midi"]:
        return "ligadura_misma_altura"
    if s and s.get("midi") is not None and abs(g["midi"] - s["midi"]) % 12 == 0:
        return "ligadura_octava"
    return "ligadura_otra_altura"


def main():
    argv = sys.argv[:]
    agregados = None
    if "--agregados" in argv:
        i = argv.index("--agregados")
        if i + 1 >= len(argv):
            raise SystemExit(__doc__)
        agregados = Path(argv[i + 1])
        del argv[i:i + 2]
    if len(argv) >= 4 and argv[1] == "corridas":
        cmd_corridas(Path(argv[2]), Path(argv[3]))
    elif len(argv) >= 7 and argv[1] == "construir":
        cmd_construir(Path(argv[2]), Path(argv[3]), Path(argv[4]), argv[5], Path(argv[6]), agregados)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
