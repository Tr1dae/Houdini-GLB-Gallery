"""Scan a folder tree for Comfy extracted-saver / GLB assets."""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class GlbAsset:
    """One gallery entry.

    Matches ComfyUI-3D-Extracted-Saver layout when present:
      {stem}.gltf + {stem}.bin + textures  → import this (.gltf)
      {stem}.glb                           → browser preview (embedded textures)
      thumbnail_{stem}.jpg                 → gallery thumb
    """

    path: Path  # import path (.gltf preferred over .glb)
    preview_path: Path  # browser turntable (.glb preferred)
    name: str
    size_bytes: int
    mtime: float
    rel_path: str

    @property
    def size_label(self) -> str:
        n = float(self.size_bytes)
        for unit in ("B", "KB", "MB", "GB"):
            if n < 1024.0 or unit == "GB":
                if unit == "B":
                    return f"{int(n)} {unit}"
                return f"{n:.1f} {unit}"
            n /= 1024.0
        return f"{self.size_bytes} B"

    @property
    def mtime_label(self) -> str:
        return datetime.fromtimestamp(self.mtime).strftime("%Y-%m-%d %H:%M")

    @property
    def thumbnail_path(self) -> Optional[Path]:
        """Still for gallery icons — matches Save3DExtracted naming."""
        parent = self.path.parent
        stem = self.path.stem
        candidates = (
            parent / f"thumbnail_{stem}.jpg",
            parent / f"thumbnail_{stem}.jpeg",
            parent / f"thumbnail_{stem}.png",
            parent / f"{stem}.jpg",
            parent / f"{stem}.jpeg",
            parent / f"{stem}.png",
            self.path.with_suffix(".glb.png"),
            parent / f"{stem}.glb.png",
        )
        for cand in candidates:
            if cand.is_file():
                return cand
        return None

    @property
    def sidecar_png(self) -> Optional[Path]:
        return self.thumbnail_path

    @property
    def format_label(self) -> str:
        return self.path.suffix.lstrip(".").lower() or "?"


def _stat_size_mtime(path: Path) -> Tuple[int, float]:
    try:
        st = path.stat()
        return st.st_size, st.st_mtime
    except OSError:
        return 0, 0.0


def scan_glb_folder(base: Path | str) -> List[GlbAsset]:
    """Find assets under *base*.

    Dedupes by folder+stem. When both `.gltf` and `.glb` exist (Extracted Saver),
    one entry is created: import `.gltf`, preview `.glb`.
    """
    root = Path(base)
    if not root.is_dir():
        return []

    root_resolved = root.resolve()
    # (parent_resolved, stem) -> {"gltf": Path, "glb": Path}
    groups: Dict[Tuple[Path, str], Dict[str, Path]] = {}

    for dirpath, _dirnames, filenames in os.walk(root):
        parent = Path(dirpath)
        for filename in filenames:
            lower = filename.lower()
            if lower.endswith(".gltf"):
                kind = "gltf"
            elif lower.endswith(".glb"):
                kind = "glb"
            else:
                continue
            full = (parent / filename).resolve()
            stem = full.stem
            key = (full.parent, stem)
            groups.setdefault(key, {})[kind] = full

    assets: List[GlbAsset] = []
    for (_parent, stem), files in groups.items():
        # Houdini: prefer external-texture glTF from the Extracted Saver
        import_path = files.get("gltf") or files.get("glb")
        if import_path is None:
            continue
        # Browser turntable: prefer embedded GLB textures when available
        preview_path = files.get("glb") or import_path
        size_bytes, mtime = _stat_size_mtime(import_path)
        try:
            rel = str(import_path.relative_to(root_resolved))
        except ValueError:
            rel = str(import_path)
        assets.append(
            GlbAsset(
                path=import_path,
                preview_path=preview_path,
                name=stem,
                size_bytes=size_bytes,
                mtime=mtime,
                rel_path=rel.replace("\\", "/"),
            )
        )
    return assets


def filter_assets(
    assets: Iterable[GlbAsset],
    query: str = "",
) -> List[GlbAsset]:
    q = (query or "").strip().lower()
    if not q:
        return list(assets)
    out: List[GlbAsset] = []
    for asset in assets:
        hay = f"{asset.name} {asset.rel_path} {asset.format_label}".lower()
        if q in hay:
            out.append(asset)
    return out


def sort_assets(
    assets: Iterable[GlbAsset],
    key: str = "name",
    descending: bool = False,
) -> List[GlbAsset]:
    key = (key or "name").lower()
    if key == "mtime":
        return sorted(assets, key=lambda a: a.mtime, reverse=descending)
    if key == "size":
        return sorted(assets, key=lambda a: a.size_bytes, reverse=descending)
    return sorted(assets, key=lambda a: a.name.lower(), reverse=descending)
