"""Yerel sunucu başlatıcı — Akarsu Vadisi 3B Gelişim Simülasyonu (internetsiz statik paket)."""

from __future__ import annotations

import functools
import http.server
import os
import socket
import sys
import threading
import webbrowser


DIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist")


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".svg": "image/svg+xml",
        ".bin": "application/octet-stream",
        ".vdem": "application/octet-stream",
        ".html": "text/html; charset=utf-8",
    }

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass


def find_free_port(start_port: int = 8080, max_tries: int = 40) -> int:
    for port in range(start_port, start_port + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def main() -> None:
    if not os.path.isfile(os.path.join(DIST_DIR, "index.html")):
        print("Hata: 'dist/index.html' bulunamadı. Önce 'npm run build' komutunu çalıştırın.")
        sys.exit(1)

    no_browser = "--no-browser" in sys.argv
    requested_port = 8080
    for arg in sys.argv[1:]:
        if arg.isdigit():
            requested_port = int(arg)

    port = find_free_port(requested_port)
    url = f"http://127.0.0.1:{port}/"
    handler = functools.partial(QuietHandler, directory=DIST_DIR)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)

    print("============================================================")
    print("  Akarsu Vadisi 3B Gelişim Simülasyonu (Yerel Sunucu)")
    print(f"  Adres: {url}")
    print("  Kapatmak için bu pencereyi kapatın veya Ctrl+C tuşlayın.")
    print("============================================================")

    if not no_browser:
        threading.Timer(0.45, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu kapatıldı.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
