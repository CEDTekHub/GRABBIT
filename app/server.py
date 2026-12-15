"""
Grabbit - local helper for the video downloader.

A web page alone cannot download from YouTube / Facebook / Instagram / X / TikTok
(browsers block it), so this tiny server runs on YOUR computer and uses
yt-dlp to do the real work. It only listens on 127.0.0.1 (this PC).

Run:  python server.py      then open http://127.0.0.1:8765
Needs: pip install -U yt-dlp      (optional: ffmpeg for best quality / MP3)
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

HOST, PORT = "127.0.0.1", 8765
ROOT = os.path.dirname(os.path.abspath(__file__))
# Working folder for downloads, before the browser saves them where the user wants.
# It sits in the system temp folder because its path is short: Windows refuses
# file paths over 260 characters, and Grabbit may be unzipped somewhere deep.
DL_DIR = os.path.join(tempfile.gettempdir(), "Grabbit")
os.makedirs(DL_DIR, exist_ok=True)
KEEP_HOURS = 6
# Make yt-dlp print UTF-8, so titles with emoji or accents survive on Windows.
UTF8_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")

# Set to True by app.py: the desktop app saves files straight into Downloads
# instead of handing them to a browser.
APP_MODE = False

# Child processes: never flash a console window on Windows, and run yt-dlp with
# the console python.exe even when the app itself runs windowless (pythonw.exe).
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
PY_CHILD = sys.executable
if os.path.basename(PY_CHILD).lower() == "pythonw.exe":
    _console = os.path.join(os.path.dirname(PY_CHILD), "python.exe")
    if os.path.isfile(_console):
        PY_CHILD = _console


def downloads_dir():
    """The user's real Downloads folder (Windows lets people move it)."""
    if os.name == "nt":
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                 r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
            val, _ = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")
            path = os.path.expandvars(val)
            if os.path.isdir(path):
                return path
        except OSError:
            pass
    path = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(path, exist_ok=True)
    return path


def save_to_downloads(path):
    """Move a finished file into Downloads without overwriting anything."""
    folder = downloads_dir()
    base, ext = os.path.splitext(os.path.basename(path))
    dest = os.path.join(folder, base + ext)
    n = 1
    while os.path.exists(dest):
        dest = os.path.join(folder, f"{base} ({n}){ext}")
        n += 1
    shutil.move(path, dest)
    return dest


def reveal(path):
    """Show a file in Explorer / Finder."""
    if os.name == "nt":
        subprocess.Popen(["explorer", "/select,", path])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])


def clean_old_files():
    """Delete working files older than KEEP_HOURS (the browser already saved them)."""
    cutoff = time.time() - KEEP_HOURS * 3600
    for name in os.listdir(DL_DIR):
        path = os.path.join(DL_DIR, name)
        try:
            if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                os.remove(path)
        except OSError:
            pass

def find_tool(name):
    """Find a tool on PATH, or where winget puts it (PATH may not be refreshed yet)."""
    hit = shutil.which(name)
    if hit:
        return hit
    home = os.path.expanduser("~")
    if os.name != "nt":  # macOS / Linux: Homebrew and Deno's own folder
        candidates = [os.path.join(d, name) for d in
                      ("/opt/homebrew/bin", "/usr/local/bin", os.path.join(home, ".deno", "bin"))]
        return next((c for c in candidates if os.path.isfile(c)), None)
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        os.path.join(local, "Microsoft", "WinGet", "Links", name + ".exe"),
        os.path.join(home, ".deno", "bin", name + ".exe"),
    ]
    pkgs = os.path.join(local, "Microsoft", "WinGet", "Packages")
    if local and os.path.isdir(pkgs):
        for root, _dirs, files in os.walk(pkgs):
            if name + ".exe" in files:
                candidates.append(os.path.join(root, name + ".exe"))
    return next((c for c in candidates if os.path.isfile(c)), None)


FFMPEG = find_tool("ffmpeg")
DENO = find_tool("deno")
HAS_FFMPEG = FFMPEG is not None
YTDLP = [PY_CHILD, "-m", "yt_dlp"]
if FFMPEG:
    YTDLP += ["--ffmpeg-location", os.path.dirname(FFMPEG)]
if DENO:  # YouTube needs a JavaScript runtime to unlock its video formats
    YTDLP += ["--js-runtimes", "deno:" + DENO]
ALLOWED = ("youtube.com", "youtu.be", "facebook.com", "fb.watch",
           "instagram.com", "x.com", "twitter.com", "tiktok.com")
SELF_ORIGINS = {f"http://{HOST}:{PORT}", f"http://localhost:{PORT}", "null"}

jobs = {}
jobs_lock = threading.Lock()


def ytdlp_version():
    try:
        p = subprocess.run(YTDLP + ["--version"], capture_output=True, text=True, timeout=60,
                           stdin=subprocess.DEVNULL, **NO_WINDOW)
        return p.stdout.strip() if p.returncode == 0 else None
    except Exception:
        return None


def is_allowed(url):
    try:
        u = urlparse(url)
    except Exception:
        return False
    if u.scheme not in ("http", "https"):
        return False
    host = (u.hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in ALLOWED)


def format_args(quality):
    if quality == "audio":
        if HAS_FFMPEG:
            return ["-f", "ba/b", "-x", "--audio-format", "mp3"]
        return ["-f", "ba[ext=m4a]/ba/b"]
    h = {"1080": 1080, "720": 720, "480": 480, "360": 360}.get(quality)
    if HAS_FFMPEG:
        f = f"bv*[height<={h}]+ba/b[height<={h}]/b" if h else "bv*+ba/b"
        return ["-f", f, "--merge-output-format", "mp4"]
    f = f"b[height<={h}][ext=mp4]/b[height<={h}]/b" if h else "b[ext=mp4]/b"
    return ["-f", f]


BOT_CHECK = re.compile(r"confirm you.{1,3}re not a bot", re.IGNORECASE)
BOT_CHECK_HELP = (
    "YouTube is asking this computer to prove it's not a bot. This is usually "
    "temporary. Turn off any VPN, wait a few hours and try again. "
    "Other sites may still work.")


def clean_error(text):
    lines = [l for l in (text or "").splitlines() if l.strip()]
    errs = [l for l in lines if "ERROR" in l]
    msg = (errs or lines or ["Unknown error"])[-1]
    if BOT_CHECK.search(msg):
        return BOT_CHECK_HELP
    return re.sub(r"^.*?ERROR:\s*", "", msg)[:400]


def get_info(url):
    p = subprocess.run(
        YTDLP + ["-J", "--no-playlist", "--no-warnings", "--", url],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        env=UTF8_ENV, stdin=subprocess.DEVNULL, **NO_WINDOW)
    if p.returncode != 0:
        raise RuntimeError(clean_error(p.stderr))
    d = json.loads(p.stdout)
    heights = sorted({f.get("height") for f in (d.get("formats") or [])
                      if isinstance(f.get("height"), int)}, reverse=True)
    return {
        "title": d.get("title") or d.get("description", "")[:80] or "Untitled",
        "thumbnail": d.get("thumbnail"),
        "duration": d.get("duration"),
        "uploader": d.get("uploader") or d.get("channel"),
        "site": d.get("extractor_key"),
        "heights": heights,
    }


def find_finished_file(since):
    """Newest finished download in DL_DIR written after `since` (fallback when
    the printed path was mangled)."""
    best = None
    for name in os.listdir(DL_DIR):
        path = os.path.join(DL_DIR, name)
        if name.endswith((".part", ".ytdl", ".temp")) or ".part-Frag" in name or not os.path.isfile(path):
            continue
        mtime = os.path.getmtime(path)
        if mtime >= since and (best is None or mtime > best[0]):
            best = (mtime, path)
    return best[1] if best else None


def run_job(jid, url, quality):
    job = jobs[jid]
    clean_old_files()
    started = time.time() - 2
    template = os.path.join(DL_DIR, "%(title).70B [%(id)s].%(ext)s")
    cmd = YTDLP + [
        "--no-playlist", "--newline", "--no-warnings", "--progress",
        "--progress-template", "download:PROG %(progress._percent_str)s",
        "--print", "after_move:filepath",
        "-o", template,
    ] + format_args(quality) + ["--", url]
    try:
        for attempt in range(1, ATTEMPTS + 1):
            ok, error = run_ytdlp(job, cmd, started)
            if ok:
                if APP_MODE:
                    job["path"] = save_to_downloads(job["path"])
                    job["saved"] = True
                job.update(status="done", percent=100.0,
                           filename=os.path.basename(job["path"]))
                return
            if attempt == ATTEMPTS or not TRANSIENT.search(error):
                break
            # Servers (TikTok's especially) sometimes fail briefly: try again.
            job.update(status="starting", percent=0.0)
            time.sleep(2 * attempt)
        job.update(status="error", error=error)
    except Exception as e:  # noqa: BLE001
        job.update(status="error", error=str(e))


ATTEMPTS = 3
TRANSIENT = re.compile(r"CERTIFICATE_VERIFY_FAILED|SSL|timed out|Connection|"
                       r"HTTP Error 5\d\d|unable to download video data|Read timed out",
                       re.IGNORECASE)


def run_ytdlp(job, cmd, started):
    """Run yt-dlp once. Returns (ok, error message)."""
    tail = []
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env=UTF8_ENV,
                            stdin=subprocess.DEVNULL, **NO_WINDOW)
    for line in proc.stdout:
        line = line.strip()
        if not line:
            continue
        if line.startswith("PROG"):
            m = re.search(r"([\d.]+)%", line)
            if m:
                job["percent"] = float(m.group(1))
                job["status"] = "downloading"
        elif os.path.isfile(line):
            job["path"] = line
        else:
            tail.append(line)
            tail = tail[-20:]
            if "Merging" in line or "ExtractAudio" in line:
                job["status"] = "processing"
    proc.wait()
    if proc.returncode == 0 and not job.get("path"):
        job["path"] = find_finished_file(started)
    if proc.returncode == 0 and job.get("path"):
        return True, None
    return False, clean_error("\n".join(tail))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if sys.stdout:  # None when the desktop app runs without a console
            sys.stdout.write("  " + (fmt % args) + "\n")

    # --- helpers -------------------------------------------------------
    def cors(self):
        origin = self.headers.get("Origin")
        if origin in SELF_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.cors()
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return {}

    # --- routes --------------------------------------------------------
    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            with open(os.path.join(ROOT, "index.html"), "rb") as f:
                body = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path == "/api/health":
            self.send_json({"ok": True, "ytdlp": VERSION, "ffmpeg": HAS_FFMPEG, "app": APP_MODE})
        elif u.path == "/api/progress":
            job = jobs.get((q.get("id") or [""])[0])
            if not job:
                return self.send_json({"error": "Unknown job"}, 404)
            self.send_json({k: job.get(k) for k in ("status", "percent", "error", "filename", "saved")})
        elif u.path == "/api/reveal":
            job = jobs.get((q.get("id") or [""])[0])
            if not job or not job.get("saved") or not os.path.exists(job["path"]):
                return self.send_json({"error": "File not found"}, 404)
            reveal(job["path"])
            self.send_json({"ok": True})
        elif u.path == "/api/file":
            job = jobs.get((q.get("id") or [""])[0])
            if not job or job.get("status") != "done":
                return self.send_json({"error": "File not ready"}, 404)
            path = job["path"]
            name = os.path.basename(path)
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(os.path.getsize(path)))
            self.send_header("Content-Disposition",
                             "attachment; filename=\"download\"; filename*=UTF-8''" + quote(name))
            self.cors()
            self.end_headers()
            with open(path, "rb") as f:
                shutil.copyfileobj(f, self.wfile, 1024 * 256)
        else:
            self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        data = self.read_json()
        url = (data.get("url") or "").strip()
        if u.path not in ("/api/info", "/api/download"):
            return self.send_json({"error": "Not found"}, 404)
        if not VERSION:
            return self.send_json({"error": "yt-dlp is not installed. Run: pip install -U yt-dlp"}, 500)
        if not is_allowed(url):
            return self.send_json({"error": "Paste a YouTube, Facebook, Instagram, X or TikTok link."}, 400)
        if u.path == "/api/info":
            try:
                self.send_json(get_info(url))
            except Exception as e:  # noqa: BLE001
                self.send_json({"error": str(e)}, 502)
        else:
            jid = uuid.uuid4().hex[:12]
            with jobs_lock:
                jobs[jid] = {"status": "starting", "percent": 0.0}
            threading.Thread(target=run_job, args=(jid, url, str(data.get("quality") or "best")),
                             daemon=True).start()
            self.send_json({"id": jid})


VERSION = ytdlp_version()


def make_server():
    """Start listening, or return None if Grabbit is already running."""
    # On Windows, address reuse would let a second copy bind the same port
    # silently; turning it off makes a second launch detect the first one.
    if os.name == "nt":
        ThreadingHTTPServer.allow_reuse_address = False
    try:
        return ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError:
        return None


if __name__ == "__main__":
    print("\n  Grabbit video downloader")
    print("  ------------------------")
    print(f"  yt-dlp : {VERSION or 'NOT INSTALLED  ->  pip install -U yt-dlp'}")
    print(f"  ffmpeg : {'found' if HAS_FFMPEG else 'not found (best quality + MP3 need it; still works without)'}")
    print(f"  deno   : {'found' if DENO else 'not found (some YouTube videos may fail)'}")
    print(f"  Temp   : {DL_DIR}  (cleared after {KEEP_HOURS} hours)")
    print("  Saved  : your browser's Downloads folder")
    print(f"\n  Open   : http://{HOST}:{PORT}   (Ctrl+C to stop)\n")
    server = make_server()
    if server is None:
        print("  Grabbit is already running - opening it in your browser.")
        webbrowser.open(f"http://{HOST}:{PORT}")
        sys.exit(0)
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(f"http://{HOST}:{PORT}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Grabbit stopped.")
