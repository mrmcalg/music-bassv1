"""Servidor local. Escucha solo en 127.0.0.1: no es accesible desde otras máquinas."""
import hashlib
import json
import logging
import os
import platform
import re
import shutil
import sys
import tempfile
import threading
import time
import uuid
from importlib import metadata
from pathlib import Path
from typing import List, Optional
from urllib.parse import quote, unquote, urlparse
from urllib.request import Request as UrlRequest, urlopen

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE = Path(__file__).parent
LOG_FILE = Path(os.environ.get("BASSTAB_LOG", BASE / "logs.txt"))
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("basstab")


def log_environment():
    log.info("Python: %s", sys.version.replace("\n", " "))
    log.info("Ejecutable: %s", sys.executable)
    log.info("Sistema: %s", platform.platform())
    log.info("ffmpeg en PATH: %s", shutil.which("ffmpeg"))
    for pkg in ["fastapi", "uvicorn", "numpy", "librosa", "reportlab", "demucs", "basic-pitch", "torch", "tensorflow"]:
        try:
            log.info("Paquete %s: %s", pkg, metadata.version(pkg))
        except metadata.PackageNotFoundError:
            log.info("Paquete %s: NO INSTALADO", pkg)


import pipeline  # noqa: E402

APP_VERSION = "2026-11-10-a"
PORT = int(os.environ.get("BASSTAB_PORT", "8010"))  # 8000 lo usa M02 (separador)
PUBLIC_PORT = int(os.environ.get("BASSTAB_PUBLIC_PORT", PORT))  # puerto con el que TÚ entras (en Docker: 8010)
app = FastAPI(title="Bass Tab Local")


@app.middleware("http")
async def log_arrivals(request, call_next):
    """Registra cada peticion al LLEGAR (uvicorn solo la registra al terminar): asi se ve
    si una subida desde n8n llega y se corta, o si nunca llega."""
    if request.method != "GET":
        log.info("Llega %s %s desde %s | content-type=%s | content-length=%s", request.method,
                 request.url.path, request.client.host if request.client else "?",
                 request.headers.get("content-type", "")[:40], request.headers.get("content-length"))
    try:
        return await call_next(request)
    except Exception:
        log.exception("Fallo atendiendo %s %s", request.method, request.url.path)
        raise
JOBS: dict = {}


def _run(job_id: str, src: Path, workdir: Path, bpm: Optional[float], bass_only: bool, clean: str,
         auto_improve: bool = False, consensus: bool = False):
    job = JOBS[job_id]
    try:
        job["result"] = pipeline.transcribe(
            src, workdir, bpm, on_stage=lambda t: job.update(stage=t), already_bass=bass_only,
            clean=clean, auto_improve=auto_improve, title=src.stem, consensus=consensus
        )
        job["status"] = "done"
    except Exception as e:  # se muestra al usuario tal cual
        log.exception("Falló el trabajo %s", job_id)
        job["status"] = "error"
        job["error"] = f"{e}\n\nDetalle completo en: {LOG_FILE}"
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


@app.post("/api/transcribe")
def transcribe(
    file: UploadFile = File(...),
    bpm: Optional[float] = Form(None),
    bass_only: bool = Form(True),
    clean: str = Form("normal"),
    auto_improve: bool = Form(False),
    consensus: bool = Form(False),
):
    workdir = Path(tempfile.mkdtemp(prefix="basstab_"))
    suffix = Path(file.filename or "audio.mp3").suffix or ".mp3"
    src = workdir / f"input{suffix}"
    with src.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    job_id = uuid.uuid4().hex
    if clean not in ("ninguna", "suave", "normal", "agresiva"):
        raise HTTPException(422, "Nivel de limpieza no valido.")
    log.info("Nuevo trabajo %s: archivo '%s', bass_only=%s, limpieza=%s",
             job_id, file.filename, bass_only, clean)
    JOBS[job_id] = {"status": "running", "stage": "En cola"}
    threading.Thread(target=_run, args=(job_id, src, workdir, bpm, bass_only, clean, auto_improve, consensus), daemon=True).start()
    return {"job_id": job_id}


INDEX_FILE = BASE / "static" / "index.html"


def _page_hash() -> str:
    """Huella del index.html que hay AHORA en disco (cambia sola al editarlo)."""
    try:
        return hashlib.sha1(INDEX_FILE.read_bytes()).hexdigest()[:10]
    except OSError:
        return "?"


@app.get("/api/version")
def version():
    # page = index.html actual en disco; la pagina en el navegador lleva grabada la huella con
    # la que fue servida. Si no coinciden, el navegador tiene una copia vieja.
    return {"version": APP_VERSION, "page": _page_hash()}


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def index():
    html = INDEX_FILE.read_text(encoding="utf-8").replace("__PAGE_VERSION__", _page_hash())
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "Trabajo no encontrado.")
    return job


# ------------------------------------------------------------ proyectos
# Un proyecto = resultado + audio del bajo guardados en disco, para reabrirlos en la UI
# con /?project=<id> (lo usa el flujo n8n) y guardar ahi los ajustes finos.
PROJECTS_DIR = Path(os.environ.get("BASSTAB_PROJECTS", BASE / "projects"))
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
PROJ_JOBS: dict = {}


def _safe_name(text: str) -> str:
    """Nombre valido de carpeta/archivo en Windows a partir de un titulo."""
    bad = '\\/:*?"<>|'
    return "".join(c for c in (text or "") if c not in bad and ord(c) >= 32).strip(" .")[:120]


def _pdir(project_id: str) -> Path:
    # el id es el nombre de la carpeta: sin separadores ni caracteres prohibidos
    if not project_id or _safe_name(project_id) != project_id or project_id.startswith("."):
        raise HTTPException(404, "Proyecto no encontrado.")
    return PROJECTS_DIR / project_id


def _unique_folder(title: str) -> str:
    base = _safe_name(title) or "proyecto"
    name, n = base, 2
    while (PROJECTS_DIR / name).exists():
        name, n = f"{base} {n}", n + 1
    return name


STEM_NAME = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


def _local_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and parsed.hostname in ("127.0.0.1", "localhost")


def _parse_stems(raw: str) -> dict:
    """JSON {nombre: url} -> dict validado. Solo URLs hacia 127.0.0.1/localhost (como source_url)."""
    if not raw.strip():
        return {}
    try:
        stems = json.loads(raw)
    except ValueError:
        raise HTTPException(422, "'stems' no es JSON valido.")
    if not isinstance(stems, dict) or len(stems) > 16:
        raise HTTPException(422, "'stems' debe ser un objeto {nombre: url} de hasta 16 entradas.")
    for name, url in stems.items():
        if not STEM_NAME.match(str(name)) or not isinstance(url, str) or not _local_url(url):
            raise HTTPException(422, f"Stem '{name}': nombre o URL no validos (solo http(s) hacia 127.0.0.1/localhost).")
    return stems


def _save_stems(pid: str, stems: dict, on_stage) -> dict:
    """Copia cada stem de M02 a projects/<id>/stems/. Asi el proyecto abre y suena sin M02 ni n8n.
    Devuelve {nombre: ruta relativa}; un stem que no se pudo bajar queda con su URL (se reenvia en vivo)."""
    sdir = PROJECTS_DIR / pid / "stems"
    sdir.mkdir(exist_ok=True)
    saved = {}
    for name, url in stems.items():
        on_stage(f"Guardando stem: {name}")
        ext = Path(urlparse(url).path).suffix.lower()
        dest = sdir / (name + (ext if ext in (".mp3", ".wav", ".flac", ".m4a", ".ogg") else ".mp3"))
        try:
            with urlopen(url, timeout=120) as resp, dest.open("wb") as out:
                shutil.copyfileobj(resp, out)
            saved[name] = f"stems/{dest.name}"
            log.info("Stem %s guardado: %s (%d bytes)", name, dest, dest.stat().st_size)
        except Exception as e:
            log.warning("No se pudo guardar el stem %s desde %s: %s", name, url, e)
            dest.unlink(missing_ok=True)
            saved[name] = url
    return saved


def _write_launchers(pid: str):
    """Archivos .html dentro del proyecto que solo redirigen a la app (necesita M03 encendido).
    No leen nada por su cuenta: desde file:// el origen es 'null' y CORS bloquearia las peticiones."""
    base = f"http://127.0.0.1:{PUBLIC_PORT}"
    for fname, path, label in (("abrir-mezclador.html", "/mixer", "mezclador"), ("abrir-tablatura.html", "/", "editor de tablatura")):
        url = f"{base}{path}?project={quote(pid)}"
        (PROJECTS_DIR / pid / fname).write_text(
            f'<!doctype html><meta charset="utf-8"><title>{label}</title>'
            f'<meta http-equiv="refresh" content="0;url={url}">'
            f'<p>Abriendo {label}… si no abre, enciende M03 (arrancar.bat) y entra a <a href="{url}">{url}</a></p>',
            encoding="utf-8")


# ------------------------------------------------------------ copias offline
# tablatura-offline.html y mezclador-offline.html: abren con doble clic, sin M03 ni Docker.
# Llevan dentro la interfaz, tabcore.js, los datos del proyecto y la onda ya calculada; el audio
# NO va dentro (pesaria un 33 % mas en base64): lo enlazan con rutas relativas a los mp3 originales
# de la carpeta, sin recomprimir. Lo que necesita Python (transcribir, recalcular digitacion) avisa.
OFFLINE_PAGES = (("tablatura-offline.html", "index.html"), ("mezclador-offline.html", "mixer.html"))
WAVE_PPS = 100            # picos por segundo; igual que WAVE.pps en index.html
_WAVE_CACHE: dict = {}    # (ruta, mtime, tamano) -> picos en base64


def _wave_peaks(path: Path) -> Optional[str]:
    """Picos |muestra| por cada 1/100 s (maximo entre canales), cuantizados a 0..255, en base64.
    Mismo calculo que waveLoad() de index.html, que desde file:// no puede leer el audio."""
    import base64
    import subprocess
    import numpy as np
    try:
        st = path.stat()
    except OSError:
        return None
    key = (str(path), st.st_mtime, st.st_size)
    if key in _WAVE_CACHE:
        return _WAVE_CACHE[key]
    sr = 22050
    try:
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg:
            raw = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-f", "s16le", "-acodec", "pcm_s16le",
                                  "-ac", "2", "-ar", str(sr), "-"], capture_output=True, check=True, timeout=300).stdout
            y = np.abs(np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32)).max(axis=1)
        else:
            import librosa
            y, _ = librosa.load(str(path), sr=sr, mono=False)
            y = np.abs(np.atleast_2d(y)).max(axis=0)
        if not len(y):
            return None
        per = sr / WAVE_PPS
        n = int(np.ceil(len(y) / per))
        starts = np.minimum(np.floor(np.arange(n) * per).astype(np.int64), len(y) - 1)
        peaks = np.maximum.reduceat(y, starts)
        top = float(peaks.max()) or 1.0
        out = base64.b64encode(np.round(peaks / top * 255).astype(np.uint8).tobytes()).decode("ascii")
    except Exception as e:
        log.warning("No se pudo calcular la onda de %s: %s", path, e)
        return None
    _WAVE_CACHE[key] = out
    return out


def _rel_url(rel: str) -> str:
    """Ruta relativa dentro del proyecto -> URL relativa valida (espacios, parentesis, acentos)."""
    return quote(rel.replace("\\", "/"))


def _write_offline(pid: str):
    """(Re)genera las dos paginas offline del proyecto a partir de su project.json."""
    pdir = PROJECTS_DIR / pid
    project = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    audio_rel = project.get("audio") or ""
    if not audio_rel or not (pdir / audio_rel).is_file():
        found = sorted(pdir.glob("audio.*"))
        audio_rel = found[0].name if found else ""
    stems = {name: _rel_url(rel) for name, rel in (project.get("stems") or {}).items()
             if isinstance(rel, str) and not rel.startswith("http") and (pdir / rel).is_file()}
    pdf_name = ""
    try:
        r = project["result"]
        pdf_name = (_safe_name(project.get("title")) or "tablatura-bajo") + ".pdf"
        (pdir / pdf_name).write_bytes(pipeline.render_pdf(r["measures"], project.get("title") or "Tablatura de bajo",
                                                         r.get("bpm"), r.get("extras"), r.get("arts"),
                                                         r.get("times"), r.get("t0"), r.get("step"),
                                                         r.get("barras")))
    except Exception as e:
        log.warning("No se pudo generar el PDF offline de %s: %s", pid, e)
        pdf_name = ""
    txt_name = ""
    try:
        r = project["result"]
        txt_name = (_safe_name(project.get("title")) or "tablatura-bajo") + ".txt"
        (pdir / txt_name).write_text(pipeline.render_text(r["measures"], project.get("title") or "Tablatura de bajo",
                                                          r.get("bpm"), r.get("extras"), r.get("arts")),
                                     encoding="utf-8")
    except Exception as e:
        log.warning("No se pudo generar la tab en texto offline de %s: %s", pid, e)
        txt_name = ""
    off = {
        "project": project,
        "audio": _rel_url(audio_rel) if audio_rel else "",
        "stems": stems,
        "wave": _wave_peaks(pdir / audio_rel) if audio_rel else None,
        "pps": WAVE_PPS,
        "pdf": _rel_url(pdf_name) if pdf_name else "",
        "txt": _rel_url(txt_name) if txt_name else "",
        "editor": OFFLINE_PAGES[0][0],
        "mixer": OFFLINE_PAGES[1][0],
        "generated": time.strftime("%Y-%m-%d %H:%M"),
    }
    core = (BASE / "static" / "tabcore.js").read_text(encoding="utf-8")
    for out_name, src_name in OFFLINE_PAGES:
        page = off if src_name == "index.html" else {**off, "wave": None}   # el mezclador no dibuja la onda
        # "</" escapado: un titulo con "</script>" no puede cerrar la etiqueta
        payload = json.dumps(page, ensure_ascii=False).replace("</", "<\\/")
        inline = f"<script>window.BASSTAB_OFFLINE = {payload};</script>\n<script>\n{core}\n</script>"
        html = (BASE / "static" / src_name).read_text(encoding="utf-8").replace("__PAGE_VERSION__", _page_hash())
        if '<script src="tabcore.js"></script>' not in html:
            raise RuntimeError(f"{src_name} no carga tabcore.js como se esperaba")
        html = html.replace('<script src="tabcore.js"></script>', inline, 1)
        tmp = pdir / (out_name + ".tmp")
        tmp.write_text(html, encoding="utf-8")
        tmp.replace(pdir / out_name)
    log.info("Paginas offline de %s regeneradas", pid)


def _offline_stale(pdir: Path) -> bool:
    meta = pdir / "project.json"
    sources = [meta, BASE / "pipeline.py"] + [BASE / "static" / s for s in ("index.html", "mixer.html", "tabcore.js")]  # pipeline: PDF y texto
    newest = max(p.stat().st_mtime for p in sources if p.exists())
    outs = [pdir / name for name, _ in OFFLINE_PAGES]
    return any(not o.exists() or o.stat().st_mtime < newest for o in outs)


def _refresh_offline_all():
    """Al arrancar: crea o actualiza las paginas offline de los proyectos que no las tienen al dia
    (proyectos viejos, project.json reemplazado a mano, o interfaz actualizada). No borra nada."""
    for pdir in sorted(PROJECTS_DIR.iterdir()):
        if not (pdir / "project.json").is_file() or pdir.name in PROJ_JOBS:
            continue
        try:
            if _offline_stale(pdir):
                _write_offline(pdir.name)
        except Exception as e:
            log.warning("No se pudieron generar las paginas offline de %s: %s", pdir.name, e)


@app.on_event("startup")
def _startup_offline():
    threading.Thread(target=_refresh_offline_all, daemon=True).start()


def _dedupe_audio(pid: str, audio: Path, stems: dict) -> str:
    """Si el audio del proyecto es identico byte a byte al stem del bajo, se borra la copia y el
    proyecto apunta al stem. Mismo sonido, un archivo menos. Devuelve la ruta relativa a usar."""
    rel = stems.get("bass") if stems else None
    if not rel or rel.startswith("http"):
        return audio.name
    bass = PROJECTS_DIR / pid / rel
    try:
        if bass.is_file() and bass.stat().st_size == audio.stat().st_size:
            h = lambda p: hashlib.sha256(p.read_bytes()).digest()
            if h(bass) == h(audio):
                audio.unlink()
                log.info("Audio de %s identico a %s: se usa el stem y no se guarda la copia", pid, rel)
                return rel
    except OSError as e:
        log.warning("No se pudo comparar %s con %s: %s", audio, bass, e)
    return audio.name


def _run_project(pid: str, audio: Path, workdir: Path, bpm, bass_only, clean, auto_improve, title, consensus=False,
                 stems=None):
    job = PROJ_JOBS[pid]
    try:
        drums = None
        if stems:
            stems = _save_stems(pid, stems, lambda s: job.update(stage=s))
            rel = stems.get("drums")
            if isinstance(rel, str) and not rel.startswith("http"):
                drums = PROJECTS_DIR / pid / rel        # bateria de M02: tempo por tramos con sus golpes
        result = pipeline.transcribe(
            audio, workdir, bpm, on_stage=lambda t: job.update(stage=t), already_bass=bass_only,
            clean=clean, auto_improve=auto_improve, title=title, consensus=consensus, drums=drums)
        audio_rel = _dedupe_audio(pid, audio, stems) if stems else audio.name
        project = {"id": pid, "title": title, "audio": audio_rel, "result": result, "saved": time.time()}
        if stems:
            project["stems"] = stems
        _write_launchers(pid)
        (PROJECTS_DIR / pid / "project.json").write_text(json.dumps(project, ensure_ascii=False), encoding="utf-8")
        try:
            _write_offline(pid)
        except Exception as e:
            log.warning("No se pudieron generar las paginas offline de %s: %s", pid, e)
        job["status"] = "done"
    except Exception as e:
        log.exception("Falló el proyecto %s", pid)
        job["status"] = "error"
        job["error"] = f"{e}\n\nDetalle completo en: {LOG_FILE}"
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


@app.post("/api/projects")
def create_project(
    file: Optional[UploadFile] = File(None),
    source_url: str = Form(""),
    title: str = Form(""),
    bpm: Optional[float] = Form(None),
    bass_only: bool = Form(True),
    clean: str = Form("normal"),
    auto_improve: bool = Form(False),
    consensus: bool = Form(False),
    stems: str = Form(""),
):
    stems_ok = _parse_stems(stems)
    if clean not in ("ninguna", "suave", "normal", "agresiva"):
        raise HTTPException(422, "Nivel de limpieza no valido.")
    pid = uuid.uuid4().hex[:12]
    pdir = PROJECTS_DIR / pid
    pdir.mkdir(parents=True)
    if file is not None:
        fname = file.filename or "bass.mp3"
    elif source_url:
        # Descarga directa desde otro servicio local (M02): evita subir el archivo por n8n.
        parsed = urlparse(source_url)
        if parsed.scheme not in ("http", "https") or parsed.hostname not in ("127.0.0.1", "localhost"):
            shutil.rmtree(pdir, ignore_errors=True)
            raise HTTPException(422, "source_url solo acepta http(s) hacia 127.0.0.1 o localhost.")
        fname = unquote(Path(parsed.path).name) or "bass.wav"
    else:
        shutil.rmtree(pdir, ignore_errors=True)
        raise HTTPException(422, "Falta 'file' o 'source_url'.")
    suffix = Path(fname).suffix or ".mp3"
    audio = pdir / f"audio{suffix}"
    if file is not None:
        with audio.open("wb") as out:
            shutil.copyfileobj(file.file, out)
    else:
        try:
            with urlopen(source_url, timeout=120) as resp, audio.open("wb") as out:
                shutil.copyfileobj(resp, out)
        except Exception as e:
            shutil.rmtree(pdir, ignore_errors=True)
            raise HTTPException(502, f"No se pudo descargar {source_url}: {e}")
        log.info("Audio descargado de %s (%d bytes)", source_url, audio.stat().st_size)
    workdir = Path(tempfile.mkdtemp(prefix="basstab_"))
    title = title or Path(fname).stem
    # la carpeta lleva el nombre del proyecto (cancion + instrumento), no un id al azar
    final = _unique_folder(title)
    pdir.rename(PROJECTS_DIR / final)
    # el audio tambien lleva el nombre: <cancion> (Bajo).mp3 / .wav
    named = PROJECTS_DIR / final / (final + audio.suffix)
    (PROJECTS_DIR / final / audio.name).rename(named)
    pid, audio = final, named
    PROJ_JOBS[pid] = {"status": "running", "stage": "En cola"}
    log.info("Nuevo proyecto %s '%s' bass_only=%s auto_improve=%s", pid, title, bass_only, auto_improve)
    threading.Thread(target=_run_project,
                     args=(pid, audio, workdir, bpm, bass_only, clean, auto_improve, title, consensus, stems_ok),
                     daemon=True).start()
    return {"project_id": pid, "url": f"/?project={quote(pid)}"}


@app.get("/api/projects/{pid}")
def get_project(pid: str):
    pdir = _pdir(pid)
    f = pdir / "project.json"
    job = PROJ_JOBS.get(pid)
    if f.exists() and (not job or job["status"] == "done"):
        project = json.loads(f.read_text(encoding="utf-8"))
        project["stems"] = sorted(project.get("stems") or {})   # solo nombres; el audio sale por /stems/<nombre>
        return {"status": "done", "stage": "Listo", **project}
    if job:
        return {"status": job["status"], "stage": job.get("stage"), "error": job.get("error")}
    raise HTTPException(404, "Proyecto no encontrado.")


class ProjectSave(BaseModel):
    title: Optional[str] = None
    result: dict


@app.put("/api/projects/{pid}")
def save_project(pid: str, req: ProjectSave):
    f = _pdir(pid) / "project.json"
    if not f.exists():
        raise HTTPException(404, "Proyecto no encontrado.")
    project = json.loads(f.read_text(encoding="utf-8"))
    project["result"] = req.result
    if req.title is not None:
        project["title"] = req.title
    project["saved"] = time.time()
    f.write_text(json.dumps(project, ensure_ascii=False), encoding="utf-8")
    try:
        _write_offline(pid)           # las copias offline reflejan lo guardado
    except Exception as e:
        log.warning("No se pudieron regenerar las paginas offline de %s: %s", pid, e)
    return {"ok": True}


@app.get("/api/projects/{pid}/audio")
def project_audio(pid: str):
    from fastapi.responses import FileResponse
    pdir = _pdir(pid)
    meta = pdir / "project.json"
    named = None
    if meta.exists():
        named = pdir / json.loads(meta.read_text(encoding="utf-8")).get("audio", "")
    files = [named] if named and named.is_file() else sorted(pdir.glob("audio.*"))
    if not files:
        raise HTTPException(404, "Audio no encontrado.")
    return FileResponse(files[0])  # FileResponse soporta Range: la UI puede saltar en el audio


@app.get("/api/projects/{pid}/stems/{name}")
def project_stem(pid: str, name: str, request: Request):
    """Reenvia un stem de M02 por el origen de M03 (el navegador no puede leerlo directo: CORS).
    Solo lectura, solo URLs locales guardadas al crear el proyecto, con soporte de Range."""
    f = _pdir(pid) / "project.json"
    if not f.exists():
        raise HTTPException(404, "Proyecto no encontrado.")
    url = (json.loads(f.read_text(encoding="utf-8")).get("stems") or {}).get(name)
    if url and not url.startswith("http"):                       # copia local dentro del proyecto
        from fastapi.responses import FileResponse
        local = (_pdir(pid) / url).resolve()
        if (_pdir(pid) / "stems").resolve() not in local.parents or not local.is_file():
            raise HTTPException(404, "Stem no encontrado.")
        return FileResponse(local)                               # soporta Range
    if not url or not _local_url(url):
        raise HTTPException(404, "Stem no encontrado.")
    headers = {"Range": request.headers["range"]} if request.headers.get("range") else {}
    try:
        up = urlopen(UrlRequest(url, headers=headers), timeout=30)
    except Exception as e:
        code = getattr(e, "code", None)
        if code == 416:
            raise HTTPException(416, "Rango no satisfacible.")
        raise HTTPException(502, f"No se pudo leer el stem '{name}' en {url}: {e}")
    out = {"Accept-Ranges": "bytes"}
    for h in ("Content-Length", "Content-Range"):
        if up.headers.get(h):
            out[h] = up.headers[h]

    def body():
        try:
            while True:
                chunk = up.read(1 << 16)
                if not chunk:
                    break
                yield chunk
        finally:
            up.close()
    return StreamingResponse(body(), status_code=up.status, headers=out,
                             media_type=up.headers.get("Content-Type") or "audio/mpeg")


MIXER_FILE = BASE / "static" / "mixer.html"
# La pagina del mezclador es de solo lectura: no contiene codigo de guardado, y esta politica impide
# formularios y conexiones a otros origenes. (Mismo origen que la API: no puede impedir un fetch propio.)
MIXER_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
             "img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; form-action 'none'; "
             "base-uri 'none'; frame-ancestors 'none'")


@app.get("/mixer", include_in_schema=False)
@app.get("/mixer.html", include_in_schema=False)
def mixer():
    html = MIXER_FILE.read_text(encoding="utf-8").replace("__PAGE_VERSION__", _page_hash())
    return HTMLResponse(html, headers={"Cache-Control": "no-cache", "Content-Security-Policy": MIXER_CSP})


@app.get("/api/projects/{pid}/pdf")
def project_pdf(pid: str):
    f = _pdir(pid) / "project.json"
    if not f.exists():
        raise HTTPException(404, "Proyecto no encontrado.")
    p = json.loads(f.read_text(encoding="utf-8"))
    r = p["result"]
    data = pipeline.render_pdf(r["measures"], p.get("title") or "Tablatura de bajo", r.get("bpm"),
                               r.get("extras"), r.get("arts"), r.get("times"), r.get("t0"), r.get("step"),
                               r.get("barras"))
    return Response(data, media_type="application/pdf",
                    headers=_pdf_headers(p.get("title")))


@app.get("/api/projects/{pid}/txt")
def project_txt(pid: str):
    f = _pdir(pid) / "project.json"
    if not f.exists():
        raise HTTPException(404, "Proyecto no encontrado.")
    p = json.loads(f.read_text(encoding="utf-8"))
    r = p["result"]
    text = pipeline.render_text(r["measures"], p.get("title") or "Tablatura de bajo", r.get("bpm"),
                                r.get("extras"), r.get("arts"))
    return Response(text, media_type="text/plain; charset=utf-8", headers=_pdf_headers(p.get("title"), "txt"))


def _pdf_headers(title: str, ext: str = "pdf") -> dict:
    """Content-Disposition con el titulo del proyecto como nombre de archivo (UTF-8)."""
    base = _safe_name(title) or "tablatura-bajo"
    ascii_name = base.encode("ascii", "replace").decode().replace("?", "_")
    value = "attachment; filename=\"%s.%s\"; filename*=UTF-8''%s.%s" % (ascii_name, ext, quote(base), ext)
    return {"Content-Disposition": value}


class PdfRequest(BaseModel):
    title: str = "Tablatura de bajo"
    bpm: Optional[float] = None
    measures: List[List[Optional[List[int]]]]
    extras: Optional[List[List[Optional[List[int]]]]] = None
    arts: Optional[List[List[Optional[str]]]] = None
    times: Optional[List[List[Optional[List[float]]]]] = None   # inicio y fin reales: dan el ritmo
    t0: Optional[float] = None
    step: Optional[float] = None
    barras: Optional[List[float]] = None   # instante real de cada barra (tempo por tramos)


@app.post("/api/pdf")
def make_pdf(req: PdfRequest):
    data = pipeline.render_pdf(req.measures, req.title, req.bpm, req.extras, req.arts,
                               req.times, req.t0, req.step, req.barras)
    return Response(
        data,
        media_type="application/pdf",
        headers=_pdf_headers(req.title),
    )


@app.post("/api/txt")
def make_txt(req: PdfRequest):
    """La misma tab que /api/pdf, en texto ASCII (pipeline.render_text)."""
    text = pipeline.render_text(req.measures, req.title, req.bpm, req.extras, req.arts)
    return Response(text, media_type="text/plain; charset=utf-8", headers=_pdf_headers(req.title, "txt"))


class RefretRequest(BaseModel):
    measures: List[List[Optional[List[int]]]]
    extras: Optional[List[List[Optional[List[int]]]]] = None
    move: float = 1.0


@app.post("/api/refret")
def refret(req: RefretRequest):
    if not 0.1 <= req.move <= 10:
        raise HTTPException(422, "move debe estar entre 0.1 y 10.")
    try:
        measures, extras = pipeline.refret(req.measures, req.move, req.extras)
    except ValueError as e:
        raise HTTPException(422, str(e))
    log.info("Digitación recalculada con move=%.2f", req.move)
    return {"measures": measures, "extras": extras}


app.mount("/", StaticFiles(directory=BASE / "static", html=True), name="static")

def open_browser(url: str):
    """Abre el navegador cuando el servidor ya acepta conexiones (lo usa arrancar.bat)."""
    import socket
    import webbrowser

    for _ in range(60):
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
                break
        except OSError:
            time.sleep(0.5)
    else:
        log.warning("El servidor no respondio a tiempo; no se abre el navegador.")
        return
    try:
        webbrowser.open(url)
        log.info("Navegador abierto en %s", url)
    except Exception as e:
        log.warning("No se pudo abrir el navegador (%s). Abre %s a mano.", e, url)


if __name__ == "__main__":
    log_environment()
    url = f"http://127.0.0.1:{PORT}"
    log.info("Abre %s en tu navegador. Log en %s", url, LOG_FILE)
    if os.environ.get("BASSTAB_OPEN") == "1":
        threading.Thread(target=open_browser, args=(url,), daemon=True).start()
    # En Docker se define BASSTAB_HOST=0.0.0.0; el puerto se publica solo en 127.0.0.1 (ver compose).
    # log_config=None: sin esto uvicorn reconfigura logging y cierra el fichero de logs,
    # con lo que logs.txt solo guardaba el arranque y no los errores de cada trabajo.
    uvicorn.run(app, host=os.environ.get("BASSTAB_HOST", "0.0.0.0"), port=PORT, log_config=None)
