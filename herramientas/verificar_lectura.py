"""Verificacion compas a compas de la lectura del PDF frente al audio (solo mide; lee un notas.csv ya hecho,
no corre la app ni Basic Pitch).

    .venv\\Scripts\\python.exe herramientas/verificar_lectura.py <carpeta con notas.csv> [--salida DIR] [--min-emparejadas 3] [--max-otra-pct 50]
    .venv\\Scripts\\python.exe herramientas/verificar_lectura.py datos/dataset/<clave> --salida mediciones/dataset/<clave>

Las tabs se leen del PDF (herramientas/leer_tab_ug.py). Una vez se confundio la cuerda D con la A (mismo
traste en la cuerda contigua = 5 semitonos de diferencia). Esta herramienta marca los compases donde la
lectura no concuerda con lo que oye la app, para que una persona los mire en el PDF.

Por compas de la tab (filas con tab_compas: etiqueta coincide/octava/otra_nota/muerta/faltante) cuenta las
etiquetas, `otra_pct` = 100 * otra_nota / emparejadas (emparejadas = coincide + octava + otra_nota),
`otra_cuerda_contigua` (otra_nota con |midi - tab_midi| == 5) y `diferencia_tipica` (midi - tab_midi mas
frecuente entre las otra_nota). `dudoso` = emparejadas >= --min-emparejadas y otra_pct >= --max-otra-pct.
Escribe lectura_por_compas.csv (en <carpeta>, o en --salida DIR) y un resumen.

Los valores por defecto (3 y 50 %) son una propuesta inicial: hay que comprobarlos con las canciones de
desarrollo (The Strokes, Metric, Odisseo). Un compas "dudoso" tambien puede ser un error de la app, no de la
lectura: es una lista para que una persona la mire, no un veredicto.
Las canciones de la prueba final (mediciones/dataset/separacion.md) NO se pasan por aqui antes de la
evaluacion final.
"""
import argparse
import csv
from collections import Counter
from pathlib import Path

ETIQUETAS = ["coincide", "octava", "otra_nota", "muerta", "faltante"]
COLUMNAS = ["compas", "seccion", "compas_fiable", "seccion_entra", "seccion_dobles", "ataques_tab",
            *ETIQUETAS, "emparejadas", "otra_pct", "otra_cuerda_contigua", "diferencia_tipica", "dudoso", "motivo"]


def num(x):
    """float o None si la celda esta vacia."""
    return None if x is None or str(x).strip() == "" else float(x)


def entero(x):
    v = num(x)
    return None if v is None else int(v)


def rangos(compases):
    """[56, 57, 58, 112] -> '56-58, 112'."""
    cs = sorted(compases)
    out, i = [], 0
    while i < len(cs):
        j = i
        while j + 1 < len(cs) and cs[j + 1] == cs[j] + 1:
            j += 1
        out.append(str(cs[i]) if i == j else f"{cs[i]}-{cs[j]}")
        i = j + 1
    return ", ".join(out) if out else "-"


def por_compas(filas, min_emp, max_otra):
    grupos = {}
    for f in filas:
        c = entero(f.get("tab_compas"))
        if c is None or f.get("etiqueta") not in ETIQUETAS:
            continue
        grupos.setdefault(c, []).append(f)
    tiene_dobles = bool(filas) and "seccion_dobles" in filas[0]
    out = []
    for c in sorted(grupos):
        fs = grupos[c]
        cuenta = Counter(f["etiqueta"] for f in fs)
        emp = cuenta["coincide"] + cuenta["octava"] + cuenta["otra_nota"]
        otras = [f for f in fs if f["etiqueta"] == "otra_nota"]
        difs = [entero(f["midi"]) - entero(f["tab_midi"]) for f in otras
                if entero(f.get("midi")) is not None and entero(f.get("tab_midi")) is not None]
        contigua = sum(1 for d in difs if abs(d) == 5)
        tipica = ""
        if difs:
            cd = Counter(difs)
            tipica = min(cd, key=lambda d: (-cd[d], abs(d), d))
        otra_pct = 100 * cuenta["otra_nota"] / emp if emp else ""
        dudoso = int(emp >= min_emp and emp > 0 and otra_pct >= max_otra)
        motivos = []
        if dudoso:
            motivos.append("cuerda contigua (+-5)" if contigua * 2 >= cuenta["otra_nota"] else "otra altura")
        fiables = [entero(f["compas_fiable"]) for f in fs if entero(f.get("compas_fiable")) is not None]
        fiable = min(fiables) if fiables else ""
        if fiable == 0:
            motivos.insert(0, "lector: compas no fiable")
        secs = [f["seccion"] for f in fs if f.get("seccion") not in (None, "", "fuera")]
        sec = Counter(secs).most_common(1)[0][0] if secs else fs[0].get("seccion", "")
        entra = [entero(f["seccion_entra"]) for f in fs if entero(f.get("seccion_entra")) is not None]
        dob = [entero(f["seccion_dobles"]) for f in fs if entero(f.get("seccion_dobles")) is not None] \
            if tiene_dobles else []
        out.append(dict(compas=c, seccion=sec, compas_fiable=fiable, seccion_entra=entra[0] if entra else "",
                        seccion_dobles=max(dob) if dob else "", ataques_tab=len(fs),
                        **{e: cuenta[e] for e in ETIQUETAS}, emparejadas=emp,
                        otra_pct=round(otra_pct, 1) if emp else "", otra_cuerda_contigua=contigua,
                        diferencia_tipica=tipica, dudoso=dudoso, motivo="; ".join(motivos)))
    return out


def resumen(nombre, filas, min_emp):
    def cuenta(sub, etiqueta):
        d = [r["compas"] for r in sub if r["dudoso"]]
        cont = [r["compas"] for r in sub if r["dudoso"] and r["motivo"].endswith("cuerda contigua (+-5)")]
        nof = [r["compas"] for r in sub if r["compas_fiable"] == 0]
        print(f"{etiqueta}: compases {len(sub)}; con emparejadas >= {min_emp}: "
              f"{sum(1 for r in sub if r['emparejadas'] >= min_emp)}; dudosos {len(d)} [{rangos(d)}]; "
              f"de ellos cuerda contigua {len(cont)}; no fiables (lector) {len(nof)}")
    print(f"{nombre}")
    cuenta(filas, "todos")
    cuenta([r for r in filas if r["seccion_entra"] == 1], "secciones que entran")


def main():
    ap = argparse.ArgumentParser(description="Compases de la lectura del PDF que no concuerdan con el audio.")
    ap.add_argument("carpeta", type=Path)
    ap.add_argument("--salida", type=Path, default=None, help="carpeta de lectura_por_compas.csv (por defecto, la de entrada)")
    ap.add_argument("--min-emparejadas", type=int, default=3)
    ap.add_argument("--max-otra-pct", type=float, default=50.0)
    a = ap.parse_args()
    with (a.carpeta / "notas.csv").open(encoding="utf-8", newline="") as fh:
        filas = list(csv.DictReader(fh))
    if not filas:
        raise SystemExit("notas.csv vacio")
    res = por_compas(filas, a.min_emparejadas, a.max_otra_pct)
    salida = a.salida or a.carpeta
    salida.mkdir(parents=True, exist_ok=True)
    with (salida / "lectura_por_compas.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS)
        w.writeheader()
        w.writerows(res)
    resumen(filas[0].get("cancion", a.carpeta.name), res, a.min_emparejadas)


if __name__ == "__main__":
    main()
