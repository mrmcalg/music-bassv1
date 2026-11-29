"""Determinismo: la misma entrada y el mismo learned_params.json dan el mismo resultado aunque
cambie PYTHONHASHSEED (antes la moda de `clean` en un empate dependia del orden de un set).

Ejecutar desde la carpeta del proyecto:  python -m pytest tests -q
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import selfimprove  # noqa: E402

SR = 22050

SCRIPT_TRANSCRIBE = """
import json, shutil, sys
sys.path.insert(0, sys.argv[1])
import pipeline, selfimprove
from pathlib import Path
learned = Path(sys.argv[3]) / "learned_copia.json"
shutil.copy(sys.argv[4], learned)
selfimprove.LEARNED_FILE = learned
workdir = Path(sys.argv[3]) / "trabajo"
workdir.mkdir()
res = pipeline.transcribe(Path(sys.argv[2]), workdir, None, already_bass=True, clean="normal",
                          auto_improve=True, title="prueba", consensus=True)
print(json.dumps(res, sort_keys=True))
"""

SCRIPT_PRIOR = """
import json, sys
sys.path.insert(0, sys.argv[1])
import selfimprove
h = json.load(open(sys.argv[2], encoding="utf-8"))
print(json.dumps(selfimprove.prior_params(h), sort_keys=True))
"""


def historial_empatado():
    """4 canciones: 2 con clean suave y 2 con agresiva (empate en la moda)."""
    out = []
    for i, clean in enumerate(["suave", "agresiva", "agresiva", "suave"]):
        params = dict(selfimprove.BASE_PARAMS, clean=clean, consensus_tol=0.08, consensus_votes=2)
        out.append({"title": f"cancion {i}", "params": params, "score": 0.5 + 0.01 * i})
    return out


def bajo_sintetico(n_seg=12.0, bpm=120):
    """Corcheas a 120 bpm sobre notas graves: fundamental + 3 armonicos, ataque rapido, caida
    exponencial. Formula fija, sin azar."""
    hz = [41.2, 55.0, 73.4, 98.0, 49.0, 61.7, 82.4, 65.4]
    paso = 60.0 / bpm / 2
    y = np.zeros(int(n_seg * SR), dtype=np.float64)
    for k in range(int(n_seg / paso) - 1):
        f0 = hz[(k * 3) % len(hz)]
        a = int(k * paso * SR)
        n = int(paso * SR * 0.95)
        t = np.arange(n) / SR
        w = sum(g * np.sin(2 * np.pi * f0 * h * t) for h, g in ((1, 1.0), (2, 0.5), (3, 0.25)))
        env = np.minimum(1.0, t / 0.005) * np.exp(-t / 0.25)
        y[a:a + n] += w * env
    return (0.8 * y / np.max(np.abs(y))).astype(np.float32)


def _claves_distintas(a, b):
    try:
        da, db = json.loads(a), json.loads(b)
    except ValueError:
        return ["(no es JSON)"]
    return sorted(k for k in set(da) | set(db) if da.get(k) != db.get(k))


def _correr(args, seed, tmp):
    import os
    env = dict(os.environ, PYTHONHASHSEED=str(seed), TF_CPP_MIN_LOG_LEVEL="3")
    return subprocess.run([sys.executable, "-c", *args], cwd=REPO, env=env, capture_output=True,
                          text=True, timeout=300)


def test_prior_params_empate_no_depende_de_la_semilla(tmp_path):
    f = tmp_path / "h.json"
    f.write_text(json.dumps(historial_empatado()), encoding="utf-8")
    salidas = []
    for seed in range(6):
        r = _correr([SCRIPT_PRIOR, str(REPO), str(f)], seed, tmp_path)
        assert r.returncode == 0, r.stderr[-1500:]
        salidas.append(r.stdout.strip().splitlines()[-1])
    assert len(set(salidas)) == 1, salidas
    assert json.loads(salidas[0])["clean"] == "suave"


def test_transcribe_igual_con_distinta_semilla_de_hash(tmp_path):
    pytest.importorskip("basic_pitch")
    import soundfile as sf

    wav = tmp_path / "bajo.wav"
    sf.write(str(wav), bajo_sintetico(), SR, subtype="PCM_16")
    learned = tmp_path / "learned.json"
    learned.write_text(json.dumps(historial_empatado()), encoding="utf-8")

    salidas = []
    for seed in (0, 1):
        carpeta = tmp_path / f"proceso{seed}"
        carpeta.mkdir()
        r = _correr([SCRIPT_TRANSCRIBE, str(REPO), str(wav), str(carpeta), str(learned)], seed, tmp_path)
        assert r.returncode == 0, f"semilla {seed}: codigo {r.returncode}\n{r.stderr[-2000:]}"
        salidas.append(r.stdout.strip().splitlines()[-1])
    assert salidas[0] == salidas[1], f"difieren las claves: {_claves_distintas(*salidas)}"
