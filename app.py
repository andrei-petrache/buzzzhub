"""BuzzzHub as a desktop app (its own window, no browser).

Starts the local server on its own port (a free one if that is taken) and shows it in a WebView2 window (WebKit on macOS).
Run with:  pythonw app.py   (no console)  or through the Desktop shortcut.
Errors go to buzzzhub.log, next to this file.
"""
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
from http.server import ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
OWN_PORT = 4778             # always the same: the window keeps its theme, language and choices per address


def pick_port():
    with socket.socket() as s:
        s.settimeout(1)
        return 0 if s.connect_ex(("127.0.0.1", OWN_PORT)) == 0 else OWN_PORT


def listen(handler):
    try:
        return ThreadingHTTPServer(("127.0.0.1", pick_port()), handler)
    except OSError:                               # reserved by Windows or by another program
        return ThreadingHTTPServer(("127.0.0.1", 0), handler)


def again():
    """Starts BuzzzHub once more and ends this one; the new one waits until this one is gone."""
    flags = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" \
        else {"start_new_session": True}
    subprocess.Popen([sys.executable, str(HERE / "app.py"), "--again"], cwd=HERE, close_fds=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **flags)
    os._exit(0)


def main():
    if "--again" in sys.argv:
        for _ in range(60):
            if pick_port():
                break
            time.sleep(0.5)
        time.sleep(1)                             # its window lets go of the shared profile folder
    import webview
    import server

    server.RESTART = again
    srv = listen(server.H)
    server.PORT = srv.server_address[1]
    server.write_port()                           # for buzz_mcp.py, the bridge agents use to write to each other
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    server.start_watch()

    webview.create_window(
        "BuzzzHub",
        f"http://127.0.0.1:{server.PORT}/",
        width=1320, height=860, min_size=(760, 520),
        background_color="#fbf6ef",
    )
    icon = HERE / "buzzzhub.ico"
    webview.start(
        icon=str(icon) if icon.exists() else None,
        private_mode=False,                       # remembers the chosen project, theme and language
        storage_path=str(HERE / ".webview"),
    )
    srv.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        (HERE / "buzzzhub.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise
