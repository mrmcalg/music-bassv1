"""Corre pipeline.transcribe como el flujo n8n (bass_only, consenso, auto-mejora, bateria) y mide.

    .venv\Scripts\python.exe herramientas/perfilar.py <repo> <audio> <salida_dir> --excluir TEXTO [--bateria drums.mp3]
        [--mezcla] [--sin-perfil] [--learned learned_params.json]

<repo>: carpeta con pipeline.py y selfimprove.py a medir (la del repo u otra copia, para comparar versiones).
--sin-perfil: sin cProfile (que encarece mucho el Python puro); cronometra las funciones calientes con
envoltorios y guarda sus entradas en capturas.pkl para pruebas aisladas.
Para comparar resultados entre versiones, fijar PYTHONHASHSEED (ver "Rendimiento" en
mediciones/bucle/registro.md): la moda de prior_params depende del orden de un set.

Guarda en salida_dir: perfil.pstats (si hay perfil), resultado.json (tab completa, claves ordenadas),
medidas.json (tiempo total, etapas, pico de memoria del proceso).
learned_params.json: copia temporal sin las entradas de TEXTO (igual que evaluar_a_ciegas.py).
"""
import argparse
import cProfile
import ctypes
import ctypes.wintypes as wt
import json
import logging
import shutil
import sys
import tempfile
import time
from pathlib import Path


class PMC(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD), ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t), ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t), ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t), ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t)]


def memoria():
    c = PMC()
    c.cb = ctypes.sizeof(PMC)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wt.HANDLE
    k32.K32GetProcessMemoryInfo.argtypes = [wt.HANDLE, ctypes.POINTER(PMC), wt.DWORD]
    k32.K32GetProcessMemoryInfo.restype = wt.BOOL
    if not k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(c), c.cb):
        raise OSError(ctypes.get_last_error())
    return {"pico_working_set_mb": round(c.PeakWorkingSetSize / 2**20, 1),
            "pico_privada_mb": round(c.PeakPagefileUsage / 2**20, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", type=Path)
    ap.add_argument("audio", type=Path)
    ap.add_argument("salida", type=Path)
    ap.add_argument("--excluir", required=True)
    ap.add_argument("--bateria", type=Path)
    ap.add_argument("--mezcla", action="store_true")
    ap.add_argument("--sin-perfil", action="store_true")
    ap.add_argument("--learned", type=Path, help="learned_params.json de origen (por defecto el del repo)")
    a = ap.parse_args()
    sys.path.insert(0, str(a.repo.resolve()))
    logging.basicConfig(level=logging.WARNING)
    t_imp = time.perf_counter()
    import pipeline
    import selfimprove
    t_imp = time.perf_counter() - t_imp
    a.salida.mkdir(parents=True, exist_ok=True)
    etapas = []
    crono = {}
    capt = {"audit_notes": [], "legato_flags": [], "_onset_f1": [], "synth_events": []}
    if a.sin_perfil:
        import pickle
        objetivos = [(pipeline, n) for n in ("audit_notes", "attack_ratio", "legato_flags", "detect_notes",
                                             "build_result", "quantize", "assign_frets", "consensus_notes",
                                             "to_voices", "load_mono", "slow_down", "prepare_isolated_bass",
                                             "separate_bass", "drum_hits", "build_measures")]
        objetivos += [(selfimprove, n) for n in ("_onset_f1", "synth_events", "score_result", "score_audio",
                                                 "reference_features", "tab_events", "_frame_cosine")]

        def envolver(mod, nombre):
            f = getattr(mod, nombre)

            def w(*args, **kw):
                if nombre in capt and len(capt[nombre]) < 40:
                    capt[nombre].append((args[2:] if nombre in ("audit_notes", "legato_flags") else args, kw))
                t = time.perf_counter()
                try:
                    r = f(*args, **kw)
                    if nombre == "load_mono" and "y" not in capt:
                        capt["y"] = r
                    return r
                finally:
                    d = time.perf_counter() - t
                    c = crono.setdefault(f"{mod.__name__}.{nombre}", [0, 0.0])
                    c[0] += 1
                    c[1] += d
            setattr(mod, nombre, w)

        for mod, n in objetivos:
            envolver(mod, n)
    with tempfile.TemporaryDirectory(prefix="perfil_") as tmp:
        tmp = Path(tmp)
        src = tmp / ("entrada" + a.audio.suffix.lower())
        shutil.copyfile(a.audio, src)
        drums = None
        if a.bateria:
            drums = tmp / ("bateria" + a.bateria.suffix.lower())
            shutil.copyfile(a.bateria, drums)
        work = tmp / "work"
        work.mkdir()
        real = a.learned or selfimprove.LEARNED_FILE
        datos = json.loads(real.read_text(encoding="utf-8")) if real.exists() else []
        quedan = [h for h in datos if a.excluir.lower() not in (h.get("title") or "").lower()]
        selfimprove.LEARNED_FILE = tmp / "learned_params.json"
        selfimprove.LEARNED_FILE.write_text(json.dumps(quedan, ensure_ascii=False), encoding="utf-8")
        t0 = time.perf_counter()

        def etapa(t):
            etapas.append((round(time.perf_counter() - t0, 2), t))
            print(f"  [{time.perf_counter() - t0:6.1f} s] {t}", flush=True)

        prof = None if a.sin_perfil else cProfile.Profile()
        if prof:
            prof.enable()
        result = pipeline.transcribe(src, work, None, on_stage=etapa, already_bass=not a.mezcla,
                                     clean="normal", auto_improve=True, title="entrada",
                                     consensus=True, drums=drums)
        if prof:
            prof.disable()
        total = time.perf_counter() - t0
    if prof:
        prof.dump_stats(str(a.salida / "perfil.pstats"))
    (a.salida / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=0),
                                            encoding="utf-8")
    med = {"segundos_transcribe": round(total, 2), "segundos_import": round(t_imp, 2), "etapas": etapas,
           "perfil": not a.sin_perfil, **memoria()}
    if a.sin_perfil:
        med["cronometro_inclusivo"] = {k: {"llamadas": v[0], "s": round(v[1], 3), "pct": round(100 * v[1] / total, 2)}
                                       for k, v in sorted(crono.items(), key=lambda kv: -kv[1][1])}
        import pickle
        with open(a.salida / "capturas.pkl", "wb") as fh:
            pickle.dump(capt, fh)
    (a.salida / "medidas.json").write_text(json.dumps(med, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in med.items() if k != "etapas"}))


if __name__ == "__main__":
    main()
