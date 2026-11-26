"""Evalua la app a ciegas: corre el flujo completo como con una cancion nueva y solo despues
compara la tab obtenida con una tab de referencia. Solo mide; no cambia la app ni el proyecto.

    .venv\\Scripts\\python.exe herramientas/evaluar_a_ciegas.py <audio> <referencia.json> <salida.json> --excluir TEXTO [--mezcla] [--sin-consenso] [--sin-auto-mejora] [--bateria drums.mp3]

<audio>: stem de bajo, como lo entrega el flujo n8n (M02). Con --mezcla, la cancion completa (M01):
         la app separa el bajo con su propio Demucs.
<referencia.json>: tab oficial por posiciones (formato de herramientas/validar_umbral_ataque.py).
--excluir TEXTO: obligatorio. Las entradas de learned_params.json cuyo titulo contiene TEXTO no se usan.
--bateria: stem de bateria de M02 (como lo guarda el flujo n8n): la app lo usa para el tempo por tramos.
          Sin el, el tempo por tramos sale de las notas del bajo.

Por defecto usa los mismos ajustes que el flujo n8n: bass_only (salvo --mezcla), consenso y auto-mejora.

"A ciegas" quiere decir:
- el audio se copia a una carpeta temporal nueva con un nombre neutro (entrada.<ext>);
- la app no ve la referencia ni resultados anteriores (corridas.json, project.json, validacion.json):
  Basic Pitch, consenso, auditoria y auto-mejora corren de cero;
- la auto-mejora lee y escribe una copia temporal de learned_params.json sin la cancion evaluada, asi
  la cancion no aporta a sus propios parametros de partida. El learned_params.json real no se toca;
- la alineacion con la referencia (bpm y compas 1) se busca de cero sobre la tab obtenida, en un rango
  de tempo amplio (no el de una cancion concreta).

`faltan_stem_mudo` (solo sin --mezcla): cuantas `faltan` caen donde el stem calla (la tab sigue pero el
audio no tiene la nota). No son fallos de la app; `faltan` las sigue incluyendo, para comparar con
corridas anteriores.
"""
import argparse
import hashlib
import json
import logging
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pipeline  # noqa: E402
import selfimprove  # noqa: E402
from medir_tab_referencia import medir, notas_de_tab  # noqa: E402
from validar_umbral_ataque import ajustar  # noqa: E402

BPM_MIN, BPM_MAX = 60.0, 240.0


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


LEARNED_REAL = selfimprove.LEARNED_FILE  # se guarda antes de apuntar selfimprove a la copia temporal


def historial_sin(texto: str, destino: Path) -> int:
    """Copia learned_params.json a destino sin las entradas de la cancion evaluada. Devuelve cuantas quito."""
    datos = json.loads(LEARNED_REAL.read_text(encoding="utf-8")) if LEARNED_REAL.exists() else []
    texto = texto.lower()
    quedan = [h for h in datos if texto not in (h.get("title") or "").lower()]
    destino.write_text(json.dumps(quedan, ensure_ascii=False), encoding="utf-8")
    return len(datos) - len(quedan)


def desfase_rejilla(result, ref, T, P, tol=0.07, tramos=6):
    """Si la tab pone cada nota en el hueco correcto de la rejilla, no solo en el instante correcto.

    Para cada nota de la tab que cae a <= tol de un ataque de la referencia (por tiempo real):
    desfase = hueco de la tab - hueco de la referencia, en semicorcheas de la referencia (los huecos de
    la tab se escalan con su paso: una tab a medio tempo no da deriva falsa). Un desfase constante es solo
    otro compas de inicio; si crece a lo largo de la cancion, el tempo de la rejilla esta mal.
    Devuelve deriva (mediana del ultimo tramo - mediana del primero), el % de notas con el desfase
    mas comun y la mediana por tramo."""
    import numpy as np
    ata = [e for e in ref if e["ataque"]]
    rt = np.array([T + e["pos"] * P for e in ata])
    rp = np.array([e["pos"] for e in ata])
    # semicorcheas de la referencia por hueco de la tab: solo la potencia de 2 (medio o doble tempo).
    # El cociente exacto de pasos no: convertiria los huecos en tiempo y borraria la deriva.
    escala = 2.0 ** round(float(np.log2(result["step"] / (P / 2))))
    filas = []
    for m, fila in enumerate(result["measures"]):
        for k, n in enumerate(fila):
            tt = result["times"][m][k] if result.get("times") else None
            if not n or not tt:
                continue
            i = int(np.argmin(np.abs(rt - tt[0])))
            if abs(rt[i] - tt[0]) <= tol:
                filas.append((tt[0], int(round((m * pipeline.SLOTS + k) * escala - 2 * rp[i]))))
    if len(filas) < tramos:
        return None
    filas.sort()
    d = np.array([f[1] for f in filas])
    partes = np.array_split(d, tramos)
    valores, cuentas = np.unique(d, return_counts=True)
    return {"deriva": int(np.median(partes[-1]) - np.median(partes[0])),
            "misma_posicion_pct": round(100.0 * cuentas.max() / len(d), 1),
            "por_tramo": [int(np.median(p)) for p in partes], "notas": len(d)}


# Umbral fijado con The Strokes (su final, desde ~263 s, casi no suena en el stem) y validado sin
# reajustar en Odisseo, cuyo stem suena entero: 0 de sus 105 `faltan` quedan debajo. Las `faltan` de
# The Strokes donde el stem suena estan a -6 dB o mas (p10); las del final, casi todas debajo de -20.
UMBRAL_MUDO_DB = -20.0


def faltan_stem_mudo(faltan_lista, y, sr, T, P, umbral_db=UMBRAL_MUDO_DB, vent=0.15, hop=512):
    """Cuantas `faltan` caen donde el stem calla: la tab sigue pero el audio no tiene esa nota.

    Nivel = RMS maximo en los `vent` s que siguen al ataque esperado, en dB respecto al percentil 95
    del RMS del stem entero. Por debajo de `umbral_db` la nota no se cuenta como fallo de la app.
    faltan_lista: (compas, corchea dentro del compas, midi), como la devuelve medir()."""
    import numpy as np
    if not faltan_lista:
        return 0
    n = len(y) // hop
    rms = np.sqrt(np.mean(np.asarray(y[:n * hop], dtype=np.float64).reshape(n, hop) ** 2, axis=1))
    ref = np.percentile(rms, 95) + 1e-12
    mudas = 0
    for comp, r, _midi in faltan_lista:
        te = T + ((comp - 1) * 8 + r) * P
        a = max(0, int(te * sr / hop))
        b = min(n, int((te + vent) * sr / hop) + 1)
        nivel = rms[a:b].max() if b > a else 0.0
        if 20 * np.log10(nivel / ref + 1e-12) < umbral_db:
            mudas += 1
    return mudas


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("audio", type=Path)
    ap.add_argument("referencia", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--excluir", required=True)
    ap.add_argument("--mezcla", action="store_true")
    ap.add_argument("--sin-consenso", action="store_true")
    ap.add_argument("--sin-auto-mejora", action="store_true")
    ap.add_argument("--bateria", type=Path)
    a = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)

    ref = json.loads(a.referencia.read_text(encoding="utf-8"))
    t_inicio = time.time()
    with tempfile.TemporaryDirectory(prefix="ciegas_") as tmp:
        tmp = Path(tmp)
        src = tmp / ("entrada" + a.audio.suffix.lower())
        shutil.copyfile(a.audio, src)
        drums = None
        if a.bateria:
            drums = tmp / ("bateria" + a.bateria.suffix.lower())
            shutil.copyfile(a.bateria, drums)
        work = tmp / "work"
        work.mkdir()
        selfimprove.LEARNED_FILE = tmp / "learned_params.json"
        quitadas = historial_sin(a.excluir, selfimprove.LEARNED_FILE)
        print(f"historial: {quitadas} entradas con '{a.excluir}' fuera de learned_params (copia temporal); "
              f"parametros de partida: {selfimprove.prior_params()}")

        def etapa(t):
            print(f"  [{time.time() - t_inicio:6.0f} s] {t}", flush=True)

        result = pipeline.transcribe(src, work, None, on_stage=etapa, already_bass=not a.mezcla,
                                     clean="normal", auto_improve=not a.sin_auto_mejora, title="entrada",
                                     consensus=not a.sin_consenso, drums=drums)
        y, sr = pipeline.load_mono(src)
        dur = len(y) / sr
    t_app = time.time() - t_inicio

    # --- a partir de aqui la app ya termino: recien ahora se usa la referencia
    notas = notas_de_tab(result)
    mejores = ajustar(ref, [(t, None, m) for t, m in notas], dur, BPM_MIN, BPM_MAX)
    votos, bpm, T = mejores[0]
    otro = next((m for m in mejores if abs(m[1] - bpm) > 0.5), None)
    P = 60.0 / bpm / 2
    met = medir(notas, ref, T, P)
    met["rejilla"] = desfase_rejilla(result, ref, T, P)
    # Con --mezcla, y es la cancion completa: no dice si el bajo calla. Solo se mide con el stem.
    met["faltan_stem_mudo"] = None if a.mezcla else faltan_stem_mudo(met["faltan_lista"], y, sr, T, P)

    salida = {
        "audio": str(a.audio), "sha256": sha256(a.audio), "modo": "mezcla" if a.mezcla else "stem",
        "consenso": not a.sin_consenso, "auto_mejora": not a.sin_auto_mejora,
        "bateria": str(a.bateria) if a.bateria else None,
        "historial_excluido": {"texto": a.excluir, "entradas": quitadas},
        "segundos_app": round(t_app, 1),
        "alineacion": {"bpm": bpm, "T_compas1": T, "votos": votos,
                       "segundo_pico": {"bpm": otro[1], "votos": otro[0]} if otro else None},
        "selfimprove": result.get("selfimprove"), "bpm_app": result.get("bpm"),
        "metricas": met, "tab": result,
    }
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    a.salida.write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"alineacion: {bpm:.2f} bpm, compas 1 en {T:.3f} s, votos {votos:.0f}"
          + (f"; segundo pico {otro[1]:.2f} bpm con {otro[0]:.0f}" if otro else ""))
    if result.get("selfimprove"):
        print("auto-mejora eligio:", result["selfimprove"]["params"], "puntaje", result["selfimprove"]["score"])
    cols = ["notas", "coinciden", "otra_octava", "otra_nota", "faltan", "sobran", "x_con_nota"]
    print(" ".join(c.rjust(11) for c in cols))
    print(" ".join(str(met[c]).rjust(11) for c in cols))
    print("sobran:", met["sobran_donde"], "| faltan:", met["faltan_por_figura"])
    if met["faltan_stem_mudo"] is not None:
        print(f"faltan donde el stem calla (< {UMBRAL_MUDO_DB:.0f} dB): {met['faltan_stem_mudo']}; "
              f"faltan con sonido: {met['faltan'] - met['faltan_stem_mudo']}")
    print("rejilla:", met["rejilla"])
    print(f"app: {t_app:.0f} s. Detalle en {a.salida}")


if __name__ == "__main__":
    main()
