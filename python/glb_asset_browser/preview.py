"""Open a GLB turntable in the system browser (WebGL works outside Houdini)."""

from __future__ import annotations

import os
import webbrowser
from pathlib import Path
from typing import Optional

from glb_asset_browser.preview_server import get_preview_server


def _package_root() -> Path:
    env = os.environ.get("GLB_ASSET_BROWSER", "").strip()
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2]


def preview_resources_dir() -> Path:
    return _package_root() / "resources" / "preview"


def open_glb_in_browser(path: Path | str) -> str:
    """Serve a .glb/.gltf via the local preview server and open the system browser."""
    model = Path(path).resolve()
    if not model.is_file():
        raise FileNotFoundError(f"Model not found: {model}")
    server = get_preview_server(preview_resources_dir())
    server.set_glb(model)
    url = server.preview_url(with_model=True)
    webbrowser.open(url)
    return url
