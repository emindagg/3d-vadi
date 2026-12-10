"""Birleşik Yerel Portal Sunucusu — Tüm 4 adet 3B Coğrafya Laboratuvarını tek adresten sunar."""

from __future__ import annotations

import http.server
import os
import posixpath
import socket
import sys
import threading
import urllib.parse
import webbrowser


ROOT = os.path.dirname(os.path.abspath(__file__))

PREFIX_ROUTES: dict[str, str] = {
    "/yagis-fohn/": os.path.join(ROOT, "YAGIS_FOHN_3D_TUNELI", "web", "dist"),
    "/mavi-vatan/": os.path.join(ROOT, "MAVI_VATAN_SU_YONETIMI_SIMULASYONU", "web", "dist"),
    "/canak-vadi/": os.path.join(ROOT, "CANAK_VADI_TERSELME_SIMULASYONU", "web", "dist"),
    "/akarsu-vadisi/": os.path.join(ROOT, "AKARSU_VADISI_SIMULASYONU", "web", "dist"),
}

EXACT_FILES: dict[str, str] = {
    "/": os.path.join(ROOT, "portal", "index.html"),
    "/index.html": os.path.join(ROOT, "portal", "index.html"),
    "/thumbs/yagis-fohn.png": os.path.join(ROOT, "YAGIS_FOHN_3D_TUNELI", "renders", "stage_02_fohn_ruzgari.png"),
    "/thumbs/mavi-vatan.png": os.path.join(ROOT, "MAVI_VATAN_SU_YONETIMI_SIMULASYONU", "renders", "stage_01_mavi_vatan_batimetri.png"),
    "/thumbs/canak-vadi.png": os.path.join(ROOT, "CANAK_VADI_TERSELME_SIMULASYONU", "renders", "stage_03_inversion_trap.png"),
    "/thumbs/akarsu-vadisi.png": os.path.join(ROOT, "AKARSU_VADISI_SIMULASYONU", "renders", "stage_04_floodplain.png"),
}


class PortalHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "application/javascript; charset=utf-8",
        ".mjs": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".json": "application/json; charset=utf-8",
        ".svg": "image/svg+xml",
        ".png": "image/png",
        ".vdem": "application/octet-stream",
        ".html": "text/html; charset=utf-8",
    }

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        raw_path = urllib.parse.urlsplit(self.path).path
        for prefix in PREFIX_ROUTES:
            if raw_path == prefix.rstrip("/"):
                self.send_response(301)
                self.send_header("Location", prefix)
                self.end_headers()
                return
        super().do_GET()

    def translate_path(self, path: str) -> str:
        clean_path = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
        if clean_path in EXACT_FILES:
            return EXACT_FILES[clean_path]

        for prefix, target_dir in PREFIX_ROUTES.items():
            if clean_path.startswith(prefix):
                rel = posixpath.normpath(clean_path[len(prefix):]).lstrip("/")
                if rel in ("", "."):
                    return os.path.join(target_dir, "index.html")
                parts = [p for p in rel.split("/") if p and p not in (".", "..")]
                candidate = os.path.join(target_dir, *parts)
                if os.path.isdir(candidate):
                    return os.path.join(candidate, "index.html")
                return candidate

        return os.path.join(ROOT, "__nonexistent__")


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
    no_browser = "--no-browser" in sys.argv
    requested_port = 8080
    for arg in sys.argv[1:]:
        if arg.isdigit():
            requested_port = int(arg)

    port = find_free_port(requested_port)
    url = f"http://localhost:{port}/"
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), PortalHandler)

    print("============================================================")
    print("  3B Coğrafya Simülasyon Laboratuvarı — Birleşik Portal")
    print(f"  Ana Portal  : {url}")
    print(f"  Yağış & Föhn: {url}yagis-fohn/")
    print(f"  Mavi Vatan  : {url}mavi-vatan/")
    print(f"  Çanak Vadi  : {url}canak-vadi/")
    print(f"  Akarsu Vadi : {url}akarsu-vadisi/")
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
