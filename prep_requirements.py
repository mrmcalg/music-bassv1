"""Prepara requirements-fijo.txt (generado en Windows) para instalar en Linux.

- Convierte UTF-16 (lo que genera PowerShell con '>') a texto normal.
- Quita paquetes que solo existen en Windows.
"""
import re
import sys

src, dst = sys.argv[1], sys.argv[2]
raw = open(src, "rb").read()
if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
    text = raw.decode("utf-16")
else:
    text = raw.decode("utf-8-sig")

WINDOWS_ONLY = re.compile(r"(?i)^(tensorflow-intel|pywin32|pypiwin32)\b")
kept, dropped = [], []
for line in text.splitlines():
    (dropped if WINDOWS_ONLY.match(line.strip()) else kept).append(line)

open(dst, "w", encoding="utf-8").write("\n".join(kept) + "\n")
print(f"Líneas conservadas: {len(kept)}. Quitadas (solo Windows): {dropped}")
