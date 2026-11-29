"""Investiga las notas de nuestra tab que no aparecen en una tab de referencia.

Fuera del flujo normal de la app: no modifica el detector, la auditoria ni la auto-mejora;
solo importa pipeline/selfimprove y usa sus funciones tal cual.

Uso (desde la carpeta del proyecto, con el Python del proyecto):
    .venv\\Scripts\\python.exe herramientas/medir_otras_notas.py detectar <carpeta_proyecto> <salida>
    .venv\\Scripts\\python.exe herramientas/medir_otras_notas.py medir    <carpeta_proyecto> <salida> [resultado.json ...]

detectar: Basic Pitch por consenso sobre stems/bass.mp3 (igual que la app) y Basic Pitch simple
          sobre stems/other.mp3. Guarda las notas crudas en <salida>/crudas.json.
medir:    1. reproduce la tab guardada en project.json a partir de las notas crudas y lo verifica
             (si no coincide, sale con codigo 2 sin medir);
          2. alinea en el tiempo los fragmentos inequivocos de la tab de referencia (REF_FRAGMENTOS)
             con un tempo constante y cuenta coincidentes, sobrantes y faltantes;
          3. mide las notas sobrantes (duracion, amplitud, solape, ataque, stem other);
          4. escribe datos.json, escucha.wav (izq. bajo original, der. tab sintetizada) y
             marcas_audacity.txt.
          Los resultado.json extra se clasifican por altura contra el mapa de cuerdas por compas.

La tab de referencia de "The Adults Are Talking" (tab oficial publicada) esta escrita a mano en
datos/otras_notas_The Strokes/tab_a_mano.json (dato local, no va al repo): compases, cuerda y traste.
La cuerda de cada compas se leyo por la posicion de los numeros en las lineas del pentagrama de la
tab (analisis de pixeles del PDF).
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

# ---------------------------------------------------------------- tab de referencia
# La transcripcion a mano de la tab oficial es dato local (datos/, fuera del repo): se carga al importar.
TAB_A_MANO = Path(__file__).resolve().parent.parent / "datos" / "otras_notas_The Strokes" / "tab_a_mano.json"
if not TAB_A_MANO.exists():
    raise FileNotFoundError(f"falta {TAB_A_MANO}: la transcripcion a mano de la tab oficial de The Adults Are "
                            "Talking es un dato local en datos/ y no esta en el repo")
_TAB = json.loads(TAB_A_MANO.read_text(encoding="utf-8"))
# Midi por cuerda al aire (E1 A1 D2 G2), como pipeline.OPEN_MIDI.
E, A, D, G = pipeline.OPEN_MIDI
_ABIERTA = dict(zip("EADG", pipeline.OPEN_MIDI))
# Fragmentos con corcheas seguidas (8 por compas), una sola altura por compas.
# compas -> midi. Cuerda A: traste 8 = F2 (41), traste 5 = D2 (38).
_F2, _D2 = A + 8, A + 5
_V = {i: _ABIERTA[_TAB["patron_cuerda"]] + t for i, t in enumerate(_TAB["patron_trastes"])}  # patron de 4 compases


def _fragmento(desde, hasta):
    return {b: _V[(b - desde) % 4] for b in range(desde, hasta + 1)}


REF_FRAGMENTOS = {k: _fragmento(*v) for k, v in _TAB["fragmentos"].items()}
COMPAS_ANCLA = 17          # el ajuste da el instante del compas 17
CORCHEAS = 8               # corcheas por compas
# Mapa de cuerdas por compas (lectura de pixeles del PDF) y alturas de la tab en cada tramo.
SECCIONES = [(s["desde"], s["hasta"], s["cuerda"], {_ABIERTA[s["cuerda"]] + t for t in s["trastes"]})
             for s in _TAB["secciones"]]  # (desde, hasta, cuerda, alturas que aparecen en la tab)
TOL = 0.07                 # s, igual que _onset_f1 de selfimprove
SOLAPE_ANTES = 0.03        # la otra nota empezo al menos 30 ms antes...
SOLAPE_DESPUES = 0.05      # ...y sigue sonando al menos 50 ms despues del inicio
OTHER_TOL = 0.08           # s, igual que CONSENSUS_TOL


def nombre(m):
    return "C C# D D# E F F# G G# A A# B".split()[m % 12] + str(m // 12 - 1)


# ---------------------------------------------------------------- detectar
def detectar(proyecto: Path, salida: Path):
    salida.mkdir(parents=True, exist_ok=True)
    work_b, work_o = salida / "_trabajo_bajo", salida / "_trabajo_other"
    work_b.mkdir(exist_ok=True)
    work_o.mkdir(exist_ok=True)
    bass = pipeline.prepare_isolated_bass(proyecto / "stems" / "bass.mp3", work_b)
    raw, stats = pipeline.detect_consensus(bass, work_b)
    other = pipeline.prepare_isolated_bass(proyecto / "stems" / "other.mp3", work_o)
    raw_other = pipeline.detect_notes(other)
    (salida / "crudas.json").write_text(json.dumps({
        "bass_wav": str(bass), "other_wav": str(other), "consenso": stats,
        "bajo": [list(n) for n in raw], "other": [list(n) for n in raw_other],
    }), encoding="utf-8")
    print("bajo", len(raw), stats, "| other", len(raw_other))


# ---------------------------------------------------------------- reproducir la tab
def reproducir(proyecto: Path, cr, y, sr):
    """Repite los pasos de build_result con los parametros elegidos por la auto-mejora y
    devuelve las notas de la tab con su tupla completa (inicio, fin, midi, amplitud)."""
    proj = json.loads((proyecto / "project.json").read_text(encoding="utf-8"))
    res = proj["result"]
    p = res["selfimprove"]["params"]
    raw = [tuple(n) for n in cr["bajo"]]
    raw = [(float(a), float(b), int(m), float(am)) for a, b, m, am in raw]
    if p["min_len"]:
        raw = [n for n in raw if n[1] - n[0] >= p["min_len"]]
    auditadas, stats = pipeline.audit_notes(y, sr, raw, p["clean"])
    voces = pipeline.to_voices(auditadas, min_amp=p["min_amp"])
    _est, slots, extras, t0, step = pipeline.quantize(Path(cr["bass_wav"]), voces, p["bpm"], y=y, sr=sr)
    # verificacion contra lo guardado
    medidas = pipeline.build_measures(slots, pipeline.legato_flags(y, sr, slots, p["legato_ratio"]))
    guardado = [[(pipeline.OPEN_MIDI[n[0]] + n[1]) if n else None for n in fila] for fila in res["measures"]]
    nuestro = [[(pipeline.OPEN_MIDI[n[0]] + n[1]) if n else None for n in fila] for fila in medidas]
    if guardado != nuestro or stats != res["audit"] or abs(t0 - res["t0"]) > 1e-3:
        print("NO se reproduce la tab guardada en project.json: no se mide nada.")
        print("auditoria guardada", res["audit"], "| reproducida", stats)
        sys.exit(2)
    notas = [dict(s=v[0], e=v[1], m=v[2], a=v[3], voz="principal") for v in slots.values()]
    notas += [dict(s=v[0], e=v[1], m=v[2], a=v[3], voz="doble") for v in extras.values()]
    notas.sort(key=lambda n: n["s"])
    # duracion original de Basic Pitch (to_voices recorta el final al llegar la nota siguiente)
    orig = {(round(a, 4), m): b for a, b, m, _am in auditadas}
    for n in notas:
        n["dur"] = orig.get((round(n["s"], 4), n["m"]), n["e"]) - n["s"]
    return proj, notas, auditadas


# ---------------------------------------------------------------- alineacion
def eventos_ref():
    ev = []
    for frag, compases in REF_FRAGMENTOS.items():
        for b, m in compases.items():
            for j in range(CORCHEAS):
                ev.append(dict(frag=frag, compas=b, j=j, i=(b - COMPAS_ANCLA) * CORCHEAS + j, m=m))
    return ev


def ajustar(ev, notas, dur_audio):
    """Busca (T, P): la corchea i de la referencia suena en T + i*P. Voto por histograma."""
    on = {}
    for n in notas:
        on.setdefault(n["m"], []).append(n["s"])
    on = {m: np.array(v) for m, v in on.items()}
    idx = np.array([e["i"] for e in ev], dtype=float)
    alt = np.array([e["m"] for e in ev])
    paso = 0.005
    nb = int(dur_audio / paso) + 1
    ancho = int(round(TOL / paso))
    mejores = []
    for bpm in np.arange(150.0, 180.0, 0.05):
        P = 60.0 / bpm / 2
        votos = np.zeros(nb)
        for m in np.unique(alt):
            if m not in on:
                continue
            T = (on[m][None, :] - idx[alt == m][:, None] * P).ravel()
            T = T[(T >= 0) & (T < dur_audio)]
            votos += np.bincount((T / paso).astype(int), minlength=nb)[:nb]
        suav = np.convolve(votos, np.ones(2 * ancho + 1), mode="same")
        k = int(np.argmax(suav))
        mejores.append((suav[k], bpm, k * paso))
    mejores.sort(reverse=True)
    return mejores


def emparejar(ev, notas, T, P):
    """Empareja uno a uno referencia y notas nuestras dentro de cada fragmento."""
    salida = {}
    for frag in REF_FRAGMENTOS:
        e_f = [e for e in ev if e["frag"] == frag]
        t_ref = [T + e["i"] * P for e in e_f]
        lo, hi = min(t_ref) - P / 2, max(t_ref) + P / 2
        n_f = [n for n in notas if lo <= n["s"] < hi]
        pares = []
        for a, (e, t) in enumerate(zip(e_f, t_ref)):
            for b, n in enumerate(n_f):
                dt = n["s"] - t
                if abs(dt) <= TOL:
                    dm = n["m"] - e["m"]
                    clase = 0 if dm == 0 else (1 if abs(dm) == 12 else 2)
                    pares.append((clase, abs(dt), a, b, dt))
        pares.sort()
        usa, usb, res = set(), set(), []
        for clase, _adt, a, b, dt in pares:
            if a in usa or b in usb:
                continue
            usa.add(a)
            usb.add(b)
            res.append((a, b, clase, dt))
        salida[frag] = dict(eventos=e_f, t_ref=t_ref, notas=n_f, pares=res,
                            sobran=[n for b, n in enumerate(n_f) if b not in usb],
                            faltan=[e for a, e in enumerate(e_f) if a not in usa])
    return salida


# ---------------------------------------------------------------- medidas por nota
def medir_nota(n, y, sr, auditadas, other, ref_amp, ref_rms):
    s = n["s"]
    solapa = [m for (a, b, m, _am) in auditadas
              if m != n["m"] and a <= s - SOLAPE_ANTES and b >= s + SOLAPE_DESPUES]
    rms = pipeline._rms(y, sr, s, s + 0.1)
    ataque = pipeline.attack_ratio(y, sr, s)
    o_misma = [m for (a, b, m, _am) in other if m == n["m"] and (abs(a - s) <= OTHER_TOL or a <= s <= b)]
    o_octava = [m for (a, b, m, _am) in other if m == n["m"] + 12 and (abs(a - s) <= OTHER_TOL or a <= s <= b)]
    return dict(
        t=round(s, 3), midi=n["m"], nota=nombre(n["m"]), voz=n["voz"],
        dur=round(n["dur"], 3),
        amp_rel=round(n["a"] / ref_amp, 3),
        rms_db=round(20 * np.log10(max(rms, 1e-9) / ref_rms), 1),
        solapa=bool(solapa), solapa_con=sorted({nombre(m) for m in solapa}),
        ataque=round(min(ataque, 99.0), 2), ataque_propio=bool(ataque >= pipeline.LEGATO_RATIO),
        other_misma=bool(o_misma), other_octava=bool(o_octava),
    )


def resumen(grupo, clave):
    v = np.array([g[clave] for g in grupo], dtype=float)
    if not len(v):
        return None
    return dict(n=len(v), p25=round(float(np.percentile(v, 25)), 3), mediana=round(float(np.median(v)), 3),
                p75=round(float(np.percentile(v, 75)), 3), min=round(float(v.min()), 3), max=round(float(v.max()), 3))


def auc(a, b):
    """P(valor de a > valor de b) + 0.5*P(empate). 0.5 = no se separan; 0 o 1 = separacion total."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if not len(a) or not len(b):
        return None
    mayor = (a[:, None] > b[None, :]).mean()
    igual = (a[:, None] == b[None, :]).mean()
    return round(float(mayor + 0.5 * igual), 3)


# ---------------------------------------------------------------- clasificar por altura
def seccion_de(t, T, P):
    compas = COMPAS_ANCLA + (t - T) / (P * CORCHEAS)
    for desde, hasta, cuerda, alturas in SECCIONES:
        # un compas de margen en cada borde: el tempo se extrapola desde los fragmentos
        if desde + 1 <= compas < hasta:
            return cuerda, alturas, compas
    return None, None, compas


def clasificar_resultado(res, T, P):
    from selfimprove import tab_events
    cuenta = {"como en la tab": 0, "octava": 0, "otra nota": 0, "fuera de las secciones": 0}
    otras = {}
    for s, _e, m in tab_events(res):
        cuerda, alturas, _c = seccion_de(s, T, P)
        if alturas is None:
            cuenta["fuera de las secciones"] += 1
        elif m in alturas:
            cuenta["como en la tab"] += 1
        elif any(m + d in alturas for d in (-12, 12, -24, 24)):
            cuenta["octava"] += 1
        else:
            cuenta["otra nota"] += 1
            otras[nombre(m)] = otras.get(nombre(m), 0) + 1
    return cuenta, dict(sorted(otras.items(), key=lambda kv: -kv[1]))


# ---------------------------------------------------------------- escucha
def escribir_escucha(proj, y, sr, salida: Path, marcas):
    import soundfile as sf
    import selfimprove
    syn = selfimprove.synth_tab(proj["result"], len(y), sr)
    yo = y / (np.max(np.abs(y)) or 1.0)
    est = np.stack([yo, syn], axis=1)
    sf.write(salida / "escucha.wav", (np.clip(est, -1, 1) * 32767).astype(np.int16), sr)
    lineas = []
    for k, m in enumerate(marcas, 1):
        fin = m["t"] + max(m["dur"], 0.15)
        txt = (f"{k} {m['nota']} {m['grupo']} ataque={'si' if m['ataque_propio'] else 'no'} "
               f"solapa={'si' if m['solapa'] else 'no'} other={'si' if m['other_misma'] else 'no'} "
               f"amp={m['amp_rel']}")
        lineas.append(f"{m['t']:.3f}\t{fin:.3f}\t{txt}")
    (salida / "marcas_audacity.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def elegir_marcas(candidatas, n=10):
    """Reparte las marcas entre los casos distintos (grupo, ataque, solape, other)."""
    casos = {}
    for c in sorted(candidatas, key=lambda c: c["t"]):
        clave = (c["grupo"], c["ataque_propio"], c["solapa"], c["other_misma"])
        casos.setdefault(clave, []).append(c)
    orden = sorted(casos.values(), key=len)
    elegidas = []
    while len(elegidas) < n and any(orden):
        for lista in orden:
            if lista and len(elegidas) < n:
                elegidas.append(lista.pop(len(lista) // 2))   # del medio de cada caso
    return sorted(elegidas, key=lambda c: c["t"])


# ---------------------------------------------------------------- medir
def medir(proyecto: Path, salida: Path, extra_resultados):
    cr = json.loads((salida / "crudas.json").read_text(encoding="utf-8"))
    y, sr = pipeline.load_mono(Path(cr["bass_wav"]))
    proj, notas, auditadas = reproducir(proyecto, cr, y, sr)
    other = [tuple(n) for n in cr["other"]]
    print("tab reproducida:", len(notas), "notas")

    ev = eventos_ref()
    mejores = ajustar(ev, notas, len(y) / sr)
    votos, bpm, T = mejores[0]
    # segundo mejor pico lejos del primero (mas de 1 compas o mas de 0.5 bpm)
    P = 60.0 / bpm / 2
    otro = next((m for m in mejores[1:] if abs(m[2] - T) > P * CORCHEAS or abs(m[1] - bpm) > 0.5), None)
    emp = emparejar(ev, notas, T, P)
    # ajuste local por fragmento, para ver si el tempo constante aguanta
    locales = {}
    for frag in REF_FRAGMENTOS:
        e_f = [e for e in ev if e["frag"] == frag]
        lo = T + min(e["i"] for e in e_f) * P - 2.0
        hi = T + max(e["i"] for e in e_f) * P + 2.0
        n_f = [n for n in notas if lo <= n["s"] < hi]
        mj = ajustar(e_f, n_f, len(y) / sr)[0]
        locales[frag] = dict(bpm=round(mj[1], 2), desplazamiento_s=round(mj[2] - T, 3), votos=int(mj[0]))

    ref_amp = float(np.median([n["a"] for n in notas]))
    ref_rms = float(np.median([pipeline._rms(y, sr, n["s"], n["s"] + 0.1) for n in notas]))

    paso1, coinc, sobr = {}, [], []
    for frag, d in emp.items():
        clases = [p[2] for p in d["pares"]]
        dts = [p[3] for p in d["pares"] if p[2] == 0]
        paso1[frag] = dict(
            referencia=len(d["eventos"]), nuestras=len(d["notas"]),
            coinciden=clases.count(0), a_tiempo_octava=clases.count(1), a_tiempo_otra_altura=clases.count(2),
            sobran=len(d["sobran"]), faltan=len(d["faltan"]),
            sobran_por_nota={k: v for k, v in sorted(
                {nombre(n["m"]): sum(1 for x in d["sobran"] if x["m"] == n["m"]) for n in d["sobran"]}.items())},
            desfase_mediano_ms=round(1000 * float(np.median(dts)), 1) if dts else None,
        )
        for a, b, clase, _dt in d["pares"]:
            if clase == 0:
                coinc.append(medir_nota(d["notas"][b], y, sr, auditadas, other, ref_amp, ref_rms))
        faltan_ids = {id(e) for e in d["faltan"]}
        for n in d["sobran"]:
            m = medir_nota(n, y, sr, auditadas, other, ref_amp, ref_rms)
            m["grupo"] = "fragmento"
            m["frag"] = frag
            # corchea de la referencia mas cercana: si quedo sin pareja, la nota puede ser
            # esa misma corrida mas alla de la tolerancia; si tiene pareja, es una nota de mas
            k = int(np.argmin([abs(t - n["s"]) for t in d["t_ref"]]))
            m["dt_ref_ms"] = round(1000 * (n["s"] - d["t_ref"][k]), 1)
            m["ref_cercana"] = nombre(d["eventos"][k]["m"])
            m["ref_cercana_falta"] = id(d["eventos"][k]) in faltan_ids
            sobr.append(m)
        for a, b, clase, _dt in d["pares"]:
            if clase == 2:          # a tiempo pero con otra altura: tambien es una nota nuestra de mas
                m = medir_nota(d["notas"][b], y, sr, auditadas, other, ref_amp, ref_rms)
                m["grupo"] = "fragmento (a tiempo, otra altura)"
                m["frag"] = frag
                m["ref"] = nombre(d["eventos"][a]["m"])
                sobr.append(m)

    # grupo B: D2/E2 en secciones de cuerda D, donde la tab no tiene ni D2 ni E2 (solo por altura)
    grupo_b = []
    for n in notas:
        if n["m"] not in (D, E + 12):
            continue
        cuerda, _alt, compas = seccion_de(n["s"], T, P)
        if cuerda == "D":
            m = medir_nota(n, y, sr, auditadas, other, ref_amp, ref_rms)
            m["grupo"] = "seccion cuerda D"
            m["compas"] = round(compas, 2)
            grupo_b.append(m)

    claves = ["dur", "amp_rel", "rms_db", "ataque"]
    grupos = {
        "coinciden (fragmentos)": coinc,
        "sobran D2/E2 (fragmentos)": [s for s in sobr if s["midi"] in (D, E + 12)],
        "sobran resto (fragmentos)": [s for s in sobr if s["midi"] not in (D, E + 12)],
        "D2/E2 en secciones de cuerda D": grupo_b,
    }
    paso2 = {}
    for nom, g in grupos.items():
        paso2[nom] = dict(
            n=len(g), **{k: resumen(g, k) for k in claves},
            solapa=sum(x["solapa"] for x in g), ataque_propio=sum(x["ataque_propio"] for x in g),
            other_misma=sum(x["other_misma"] for x in g), other_octava=sum(x["other_octava"] for x in g),
        )
        if nom != "coinciden (fragmentos)" and g:
            paso2[nom]["auc_vs_coinciden"] = {k: auc([x[k] for x in g], [x[k] for x in coinc]) for k in claves}

    clasif = {"project.json (sin regla)": clasificar_resultado(proj["result"], T, P)}
    for r in extra_resultados:
        clasif[Path(r).name] = clasificar_resultado(json.loads(Path(r).read_text(encoding="utf-8")), T, P)

    marcas = elegir_marcas([s for s in sobr if s["midi"] in (D, E + 12)] + grupo_b)
    escribir_escucha(proj, y, sr, salida, marcas)

    datos = dict(
        alineacion=dict(bpm=round(bpm, 2), T_compas17=round(T, 3), votos=int(votos),
                        eventos_ref=len(ev), segundo_pico=(dict(bpm=round(otro[1], 2), T=round(otro[2], 3),
                                                                 votos=int(otro[0])) if otro else None),
                        locales=locales),
        paso1=paso1, paso2=paso2, clasificacion_por_altura=clasif,
        sobrantes=sobr, grupo_b=grupo_b, marcas=marcas,
    )
    (salida / "datos.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: datos[k] for k in ("alineacion", "paso1", "paso2", "clasificacion_por_altura")},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    modo, proyecto, salida = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    if modo == "detectar":
        detectar(proyecto, salida)
    elif modo == "medir":
        medir(proyecto, salida, sys.argv[4:])
    else:
        sys.exit(__doc__)
