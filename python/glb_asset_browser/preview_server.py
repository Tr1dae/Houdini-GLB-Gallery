"""Tiny localhost server so the GLB/glTF preview can load over http://."""

from __future__ import annotations

import mimetypes
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional
from urllib.parse import unquote

_lock = threading.Lock()
_server: Optional["PreviewServer"] = None


class PreviewServer:
    def __init__(self, resources_root: Path) -> None:
        self.resources_root = resources_root.resolve()
        self._model: Optional[Path] = None
        self._model_lock = threading.Lock()
        handler = self._make_handler()
        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def _make_handler(self):
        server_self = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):  # quiet
                return

            def do_GET(self):
                path = unquote(self.path.split("?", 1)[0])
                if path in ("/", "/index.html"):
                    return self._file(server_self.resources_root / "index.html", "text/html")
                if path.startswith("/vendor/"):
                    rel = path[len("/vendor/") :]
                    return self._file(server_self.resources_root / "vendor" / rel)
                if path in ("/model.glb", "/model.gltf"):
                    with server_self._model_lock:
                        model = server_self._model
                    if model is None or not model.is_file():
                        self.send_error(404, "No model selected")
                        return
                    ctype = (
                        "model/gltf-binary"
                        if model.suffix.lower() == ".glb"
                        else "model/gltf+json"
                    )
                    return self._file(model, ctype)

                # Sidecar textures / .bin next to an extracted .gltf
                if path.startswith("/") and ".." not in path and "/" not in path[1:]:
                    name = path[1:]
                    with server_self._model_lock:
                        model = server_self._model
                    if model is not None:
                        cand = model.parent / name
                        if cand.is_file():
                            return self._file(cand)

                self.send_error(404, "Not found")

            def _file(self, file_path: Path, content_type: Optional[str] = None):
                file_path = Path(file_path)
                if not file_path.is_file():
                    self.send_error(404, "Missing file")
                    return
                data = file_path.read_bytes()
                if content_type is None:
                    content_type = (
                        mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
                    )
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(data)

        return Handler

    def set_glb(self, path: Optional[Path]) -> None:
        with self._model_lock:
            self._model = Path(path).resolve() if path else None

    def preview_url(self, with_model: bool = True) -> str:
        if with_model:
            return f"http://127.0.0.1:{self.port}/index.html?src=/model.glb"
        return f"http://127.0.0.1:{self.port}/index.html"


def get_preview_server(resources_root: Path) -> PreviewServer:
    global _server
    with _lock:
        if _server is None:
            _server = PreviewServer(resources_root)
        return _server
