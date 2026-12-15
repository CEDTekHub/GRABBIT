"""
Grabbit desktop app.

Starts the download helper (server.py) in the background and shows Grabbit in
its own window - no browser, no console. Closing the window quits Grabbit.
Downloads go straight into the user's Downloads folder.

Needs: pip install pywebview "yt-dlp[default,curl-cffi]"
"""
import os
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
ICON_ICO = os.path.join(ROOT, "grabbit.ico")
ICON_PNG = os.path.join(ROOT, "grabbit.png")
DATA_DIR = os.path.join(tempfile.gettempdir(), "Grabbit")
os.makedirs(DATA_DIR, exist_ok=True)

# Windowless (pythonw / Finder launch): keep a log instead of printing nowhere.
if sys.stdout is None or sys.stderr is None or not sys.stdout.isatty():
    _log = open(os.path.join(DATA_DIR, "grabbit-app.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log

import server  # noqa: E402  (after the log is set up)

server.APP_MODE = True
URL = f"http://{server.HOST}:{server.PORT}"
UPDATE_EVERY_HOURS = 12


def update_ytdlp():
    """Keep yt-dlp current in the background: sites change often."""
    stamp = os.path.join(os.path.expanduser("~"), ".grabbit-last-update")
    try:
        if time.time() - os.path.getmtime(stamp) < UPDATE_EVERY_HOURS * 3600:
            return
    except OSError:
        pass
    try:
        p = subprocess.run(
            [server.PY_CHILD, "-m", "pip", "install", "-U", "-q", "--disable-pip-version-check",
             "yt-dlp[default,curl-cffi]"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900, **server.NO_WINDOW)
        if p.returncode == 0:
            with open(stamp, "w"):
                pass
            server.VERSION = server.ytdlp_version() or server.VERSION
            print("yt-dlp up to date:", server.VERSION)
        else:
            print("yt-dlp update failed:", p.stderr[-500:])
    except Exception as e:  # noqa: BLE001
        print("yt-dlp update failed:", e)


def prepare_platform():
    """Make Grabbit look like its own app in the taskbar / Dock."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Grabbit.VideoDownloader")
        except Exception:  # noqa: BLE001
            pass
    elif sys.platform == "darwin":
        try:
            from Foundation import NSBundle
            info = NSBundle.mainBundle().infoDictionary()
            info["CFBundleName"] = "Grabbit"
            from AppKit import NSApplication, NSImage
            img = NSImage.alloc().initWithContentsOfFile_(ICON_PNG)
            NSApplication.sharedApplication().setApplicationIconImage_(img)
        except Exception as e:  # noqa: BLE001
            print("mac icon:", e)


def set_windows_icon(window):
    """Give the window (and taskbar button) the Grabbit icon instead of Python's."""
    try:
        import clr  # pythonnet, installed with pywebview on Windows
        clr.AddReference("System.Drawing")
        from System import Action
        from System.Drawing import Icon
        form = window.native
        icon = Icon(ICON_ICO)
        form.Invoke(Action(lambda: setattr(form, "Icon", icon)))
    except Exception as e:  # noqa: BLE001
        print("window icon:", e)


def main():
    srv = server.make_server()  # None if another Grabbit is already running
    if srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=update_ytdlp, daemon=True).start()

    try:
        import webview
    except ImportError:
        # No window library: fall back to the browser and keep the helper running.
        print("pywebview missing - using the browser instead")
        webbrowser.open(URL)
        threading.Event().wait()
        return

    prepare_platform()
    window = webview.create_window(
        "Grabbit", URL, width=900, height=880, min_size=(440, 600),
        background_color="#0d0f14")
    if os.name == "nt":
        window.events.shown += lambda: set_windows_icon(window)
    webview.start()
    # Window closed: stop the helper and quit.
    if srv:
        srv.shutdown()


if __name__ == "__main__":
    main()
