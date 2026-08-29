"""Persistent settings for the GLB Asset Browser (QSettings)."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

try:
    from PySide6.QtCore import QSettings
except ImportError:  # pragma: no cover - older Houdini
    try:
        from PySide2.QtCore import QSettings  # type: ignore
    except ImportError:
        QSettings = None  # type: ignore


ORG = "GlbAssetBrowser"
APP = "HoudiniPanel"


class BrowserSettings:
    """Thin wrapper around QSettings with plain defaults when Qt is absent."""

    def __init__(self) -> None:
        self._qs = QSettings(ORG, APP) if QSettings is not None else None
        self._memory: dict = {}

    def _get(self, key: str, default=None):
        if self._qs is not None:
            val = self._qs.value(key, default)
            return default if val is None else val
        return self._memory.get(key, default)

    def _set(self, key: str, value) -> None:
        if self._qs is not None:
            self._qs.setValue(key, value)
        else:
            self._memory[key] = value

    @property
    def base_folder(self) -> str:
        return str(self._get("base_folder", "") or "")

    @base_folder.setter
    def base_folder(self, path: str) -> None:
        self._set("base_folder", str(path or ""))

    @property
    def search_query(self) -> str:
        return str(self._get("search_query", "") or "")

    @search_query.setter
    def search_query(self, query: str) -> None:
        self._set("search_query", str(query or ""))

    @property
    def sort_key(self) -> str:
        return str(self._get("sort_key", "name") or "name")

    @sort_key.setter
    def sort_key(self, key: str) -> None:
        self._set("sort_key", str(key or "name"))

    @property
    def sort_descending(self) -> bool:
        val = self._get("sort_descending", False)
        if isinstance(val, str):
            return val.lower() in ("1", "true", "yes")
        return bool(val)

    @sort_descending.setter
    def sort_descending(self, value: bool) -> None:
        self._set("sort_descending", bool(value))

    @property
    def y_up_to_z_up(self) -> bool:
        val = self._get("y_up_to_z_up", True)
        if isinstance(val, str):
            return val.lower() in ("1", "true", "yes")
        return bool(val)

    @y_up_to_z_up.setter
    def y_up_to_z_up(self, value: bool) -> None:
        self._set("y_up_to_z_up", bool(value))

    @property
    def use_imports_subnet(self) -> bool:
        val = self._get("use_imports_subnet", True)
        if isinstance(val, str):
            return val.lower() in ("1", "true", "yes")
        return bool(val)

    @use_imports_subnet.setter
    def use_imports_subnet(self, value: bool) -> None:
        self._set("use_imports_subnet", bool(value))

    def resolved_base_folder(self) -> Optional[Path]:
        raw = self.base_folder.strip()
        if not raw:
            return None
        path = Path(raw)
        return path if path.is_dir() else None
