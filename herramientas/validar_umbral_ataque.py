"""Valida en otra cancion el umbral de ataque que separa negras partidas de notas repetidas reales
(solo mide; no cambia nada).

    .venv\\Scripts\\python.exe herramientas/validar_umbral_ataque.py <corridas.json> <referencia.json> <salida.json> [umbral]

<corridas.json>: de herramientas/rastrear_notas.py corridas (1.0x, 0.8x, 0.5x guardadas).
<referencia.json>: la tab oficial leida por posiciones: lista de {pos (corcheas desde el compas 1),
    ataque, midi (None = nota muerta X), silencio}. Una posicion sin ataque y sin silencio es una
    ligadura: sigue sonando la nota anterior.
umbral: el fijado en The Strokes, 2.0. No se elige aqui.

Pasos:
1. Alineacion: tempo constante, la corchea p suena en T + p*P. Voto por histograma entre los ataques
   con altura de la tab y las notas de la corrida 1.0x (como medir_otras_notas.ajustar). Se comprueba
   la deriva con el desfase mediano por tramos de 16 compases.
2. Pares de notas contiguas de la misma altura en la corrida 1.0x (la segunda empieza a <= 1 ms del
   final de la primera), como en rastrear_estribillos.frontera:
   - real: cada nota coincide (+-70 ms, misma altura) con un ataque distinto de la tab;
   - partida: la primera coincide con un ataque y la segunda cae en una ligadura de esa misma nota.
3. Rasgo: maximo de onset_strength (hop 256) en +-30 ms del inicio de la segunda, / mediana de la cancion.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pipeline  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
TOL = 0.07
UMBRALES_INFO = (1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 3.0)


def ajustar(ref, notas, dur, bpm_min=130.0, bpm_max=180.0):
    on = {}
    for n in notas:
        on.setdefault(n[2], []).append(n[0])
    on = {m: np.array(v) for m, v in on.items()}
    ata = [e for e in ref if e["ataque"] and e.get("midi") is not None]
    pos = np.array([e["pos"] for e in ata])
    alt = np.array([e["midi"] for e in ata])
    paso = 0.005
    nb = int(dur / paso) + 1
    ancho = int(round(TOL / paso))
    mejores = []
    for bpm in np.arange(bpm_min, bpm_max, 0.05):
        P = 60.0 / bpm / 2
        votos = np.zeros(nb)
        for m in np.unique(alt):
            if m not in on:
                continue
            T = (on[m][None, :] - pos[alt == m][:, None] * P).ravel()
            T = T[(T >= 0) & (T < dur)]
            votos += np.bincount((T / paso).astype(int), minlength=nb)[:nb]
        suav = np.convolve(votos, np.ones(2 * ancho + 1), mode="same")
        k = int(np.argmax(suav))
        mejores.append((float(suav[k]), float(bpm), k * paso))
    mejores.sort(reverse=True)
    return mejores


def main(ruta_corridas, ruta_ref, ruta_salida, umbral=2.0):
    import librosa
    co = json.loads(Path(ruta_corridas).read_text(encoding="utf-8"))
    ref = json.loads(Path(ruta_ref).read_text(encoding="utf-8"))
    bass = Path(co["bass_wav"])
    if not bass.is_absolute():
        bass = REPO / bass
    y, sr = pipeline.load_mono(bass)
    dur = len(y) / sr
    notas = sorted(tuple(n) for n in co["corridas"]["1.0"])

    mejores = ajustar(ref, notas, dur)
    votos, bpm, T = mejores[0]
    P = 60.0 / bpm / 2
    otro = next((m for m in mejores if abs(m[1] - bpm) > 0.5), None)
    print(f"alineacion: {bpm:.2f} bpm, compas 1 en {T:.3f} s, votos {votos:.0f}"
          + (f"; segundo pico {otro[1]:.2f} bpm con {otro[0]:.0f} votos" if otro else ""))

    por_pos = {e["pos"]: e for e in ref}
    ata = [e for e in ref if e["ataque"] and e.get("midi") is not None]

    def ataque_tab(n):
        """Ataque de la tab con la misma altura a +-TOL, o None."""
        p = (n[0] - T) / P
        cands = [e for e in ata if e["midi"] == n[2] and abs(T + e["pos"] * P - n[0]) <= TOL]
        return min(cands, key=lambda e: abs(T + e["pos"] * P - n[0])) if cands else None

    def sonando(p):
        """Nota de la tab que suena en la posicion p (la ultima con ataque si p es ligadura)."""
        e = por_pos.get(p)
        if e is None or e.get("silencio"):
            return None
        if e["ataque"]:
            return e
        q = max((x for x in por_pos if x < p), default=None)
        while q is not None and not por_pos[q]["ataque"]:
            if por_pos[q].get("silencio"):
                return None
            q = max((x for x in por_pos if x < q), default=None)
        return por_pos[q] if q is not None else None

    # deriva: desfase mediano de las notas emparejadas por tramos de 16 compases
    desf = {}
    for n in notas:
        e = ataque_tab(n)
        if e:
            desf.setdefault(int(e["pos"] // (8 * 16)), []).append(n[0] - (T + e["pos"] * P))
    deriva = {f"c.{16 * k + 1}-{16 * k + 16}": dict(n=len(v), mediana_ms=round(1000 * float(np.median(v)), 1))
              for k, v in sorted(desf.items())}
    print("deriva (desfase mediano por tramo):", {k: v["mediana_ms"] for k, v in deriva.items()})

    hop = 256
    env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    med = float(np.median(env[env > 0]))

    def ataque(t):
        i, w = int(round(t * sr / hop)), int(round(0.03 * sr / hop))
        return float(env[max(0, i - w): i + w + 1].max() / med)

    por = {}
    for n in notas:
        por.setdefault(n[2], []).append(n)
    reales, partidas = [], []
    for lista in por.values():
        for a, b in zip(lista, lista[1:]):
            if b[0] - a[1] > 0.001:
                continue
            ea = ataque_tab(a)
            if not ea:
                continue
            eb = ataque_tab(b)
            if eb and eb is not ea:
                reales.append(dict(t=round(b[0], 3), midi=b[2], pos=eb["pos"], ataque=ataque(b[0]),
                                   figura="semicorchea" if eb.get("unidad") == 16 else "corchea"))
                continue
            pb = round((b[0] - T) / P)
            if abs(T + pb * P - b[0]) > TOL or por_pos.get(pb, {}).get("ataque", True):
                continue
            s = sonando(pb)
            if s is ea:
                largo = "larga (c. 97-104)" if 96 * 8 <= ea["pos"] < 104 * 8 else "ligadura de corchea"
                partidas.append(dict(t=round(b[0], 3), midi=b[2], pos=pb, ataque=ataque(b[0]), tipo=largo))

    r = np.array([x["ataque"] for x in reales])
    p = np.array([x["ataque"] for x in partidas])
    print(f"pares contiguos de la misma altura: reales {len(r)}, partidas {len(p)} "
          f"({sum(x['tipo'] == 'larga (c. 97-104)' for x in partidas)} en las notas largas)")
    if len(r) and len(p):
        auc = float(np.mean([(pi > ri) + 0.5 * (pi == ri) for pi in p for ri in r]))
        print(f"AUC (partida > real): {auc:.2f}")
    tabla = []
    for thr in UMBRALES_INFO:
        fila = dict(umbral=thr, partidas_arregladas=int((p < thr).sum()), partidas=len(p),
                    reales_perdidas=int((r < thr).sum()), reales=len(r))
        tabla.append(fila)
        marca = "  <- umbral fijado" if thr == umbral else ""
        print(f"  fusionar si ataque < {thr}: partidas arregladas {fila['partidas_arregladas']}/{len(p)}, "
              f"reales perdidas {fila['reales_perdidas']}/{len(r)}{marca}")
    for fig in ("corchea", "semicorchea"):
        rf = np.array([x["ataque"] for x in reales if x["figura"] == fig])
        if len(rf):
            print(f"  solo {fig}s (informativo): reales perdidas con {umbral}: {int((rf < umbral).sum())}/{len(rf)}")
    arr = int((p < umbral).sum())
    per = int((r < umbral).sum())
    pasa = len(p) > 0 and arr >= len(p) / 2 and per <= 0.02 * len(r)
    print(f"criterio (>= mitad de partidas arregladas y <= 2 % de reales perdidas): {'PASA' if pasa else 'NO PASA'}")
    Path(ruta_salida).write_text(json.dumps(dict(
        alineacion=dict(bpm=round(bpm, 2), T_compas1=round(T, 3), votos=votos,
                        segundo=dict(bpm=round(otro[1], 2), votos=otro[0]) if otro else None),
        deriva=deriva, umbral=umbral, tabla=tabla, pasa=pasa,
        partidas=partidas, reales=sorted(reales, key=lambda x: x["ataque"]),
    ), ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 2.0)
