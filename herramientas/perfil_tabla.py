"""Tabla de un perfil cProfile: tiempo propio (tottime) por categoria y top de funciones.

    .venv\Scripts\python.exe herramientas/perfil_tabla.py <perfil.pstats> [N]

Categoria por archivo de la funcion. Las funciones C sin archivo ('~', p. ej. "{method 'reduce' of
'numpy.ufunc'}") se asignan por su nombre si lo dice (numpy, torch, tensorflow) y si no al paquete
de quien mas tiempo les llama.
"""
import pstats
import sys
from collections import defaultdict

PAQ = [("basic_pitch", "TF/Basic Pitch"), ("tensorflow", "TF/Basic Pitch"), ("keras", "TF/Basic Pitch"),
       ("tflite", "TF/Basic Pitch"), ("onnx", "TF/Basic Pitch"), ("coremltools", "TF/Basic Pitch"),
       ("torch", "PyTorch/Demucs"), ("demucs", "PyTorch/Demucs"), ("torchaudio", "PyTorch/Demucs"),
       ("librosa", "librosa"), ("resampy", "librosa"), ("soundfile", "librosa"), ("audioread", "librosa"),
       ("numba", "numba (librosa)"), ("scipy", "scipy"), ("numpy", "numpy"), ("mir_eval", "otras libs"),
       ("pretty_midi", "otras libs"), ("mido", "otras libs"), ("reportlab", "otras libs"),
       ("subprocess", "subproceso (ffmpeg/Demucs)"), ("pipeline.py", "NUESTRO pipeline.py"),
       ("selfimprove.py", "NUESTRO selfimprove.py")]


def cat_archivo(f):
    f = f.replace("\\", "/")
    for k, c in PAQ:
        if f"/{k}/" in f or f.endswith("/" + k) or (k.endswith(".py") and f.endswith(k)):
            return c
    if "site-packages" in f:
        return "otras libs"
    if "/Lib/" in f or "<frozen" in f or f.startswith("<"):
        return "stdlib Python"
    return "otro"


def main():
    st = pstats.Stats(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    total = st.total_tt
    raw = st.stats  # (file, line, name) -> (cc, nc, tt, ct, callers)

    def cat(key, depth=0):
        f, _, name = key
        if f != "~":
            return cat_archivo(f)
        low = name.lower()
        for k, c in (("numpy", "numpy"), ("torch", "PyTorch/Demucs"), ("tensorflow", "TF/Basic Pitch"),
                     ("_pywrap", "TF/Basic Pitch")):
            if k in low:
                return c
        if "_winapi.waitforsingleobject" in low or "waitforsingleobject" in low:
            return "subproceso (ffmpeg/Demucs)"
        callers = raw[key][4]
        if not callers or depth > 4:
            return "builtin Python"
        top = max(callers.items(), key=lambda kv: kv[1][2] if isinstance(kv[1], tuple) else 0)[0]
        c = cat(top, depth + 1)
        if c.startswith("NUESTRO"):
            # builtin llamado desde nuestro codigo: es trabajo de nuestro Python (sorted, min, abs...)
            # salvo que sea numpy (ya detectado arriba por nombre)
            return c + " (builtins)"
        return c

    por_cat = defaultdict(float)
    filas = []
    for key, (cc, nc, tt, ct, callers) in raw.items():
        c = cat(key)
        por_cat[c] += tt
        filas.append((tt, ct, nc, c, key))
    print(f"total perfilado: {total:.2f} s")
    print("\n== tiempo propio por categoria ==")
    for c, t in sorted(por_cat.items(), key=lambda kv: -kv[1]):
        print(f"{t:8.2f} s {100 * t / total:6.2f} %  {c}")
    print(f"\n== top {n} funciones por tiempo propio ==")
    print("  propio     %   acumul.  llamadas  categoria  funcion")
    for tt, ct, nc, c, (f, ln, name) in sorted(filas, reverse=True)[:n]:
        short = f.replace("\\", "/").split("site-packages/")[-1].split("bass-tab/")[-1]
        print(f"{tt:8.2f} {100 * tt / total:6.2f} {ct:8.2f} {nc:9d}  {c[:22]:22s} {short}:{ln}({name})")
    print("\n== nuestras funciones (pipeline/selfimprove): tiempo propio y acumulado ==")
    print("  propio     %   acumul.    %    llamadas  funcion")
    nuestras = [r for r in filas if r[3].startswith("NUESTRO") and r[4][0] != "~"]
    for tt, ct, nc, c, (f, ln, name) in sorted(nuestras, reverse=True)[:n]:
        print(f"{tt:8.2f} {100 * tt / total:6.2f} {ct:8.2f} {100 * ct / total:6.2f} {nc:9d}  "
              f"{f.replace(chr(92), '/').split('/')[-1]}:{ln}({name})")


if __name__ == "__main__":
    main()
