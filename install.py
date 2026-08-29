#!/usr/bin/env python3
"""Install the GLB Asset Browser package into Houdini user prefs.

Writes:
  1) packages/glb_asset_browser.json pointer (HOUDINI_PATH + PYTHONPATH)
  2) python_panels copies + toolbar menu (so the dropdown lists the panel)

On Windows prefs are often %%USERPROFILE%%/houdiniX.Y (not Documents).

Usage:
  python install.py
  python install.py --houdini-version 22.0
  python install.py --all
  python install.py --uninstall
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

PACKAGE_NAME = "glb_asset_browser.json"
MENU_NAME = "glb_toolbar_menu.pypanel"
PANEL_NAME = "GlbAssetBrowser.pypanel"
REPO_ROOT = Path(__file__).resolve().parent
CANONICAL_PACKAGE = REPO_ROOT / "packages" / PACKAGE_NAME
PANEL_SRC = REPO_ROOT / "houdini" / "python_panels" / PANEL_NAME
MENU_SRC = REPO_ROOT / "houdini" / "python_panels" / MENU_NAME
PREF_NAME = re.compile(r"^houdini(\d+\.\d+)$")


def documents_dirs() -> list[Path]:
    home = Path.home()
    out: list[Path] = []
    for cand in (
        home / "Documents",
        home / "OneDrive" / "Documents",
        home / "OneDrive" / "Documents",
    ):
        if cand.is_dir() and cand.resolve() not in {p.resolve() for p in out}:
            out.append(cand)
    return out


def _scan_parent_for_prefs(parent: Path) -> list[Path]:
    found: list[Path] = []
    if not parent.is_dir():
        return found
    try:
        children = list(parent.iterdir())
    except OSError:
        return found
    for child in sorted(children):
        if child.is_dir() and PREF_NAME.match(child.name):
            found.append(child)
    return found


def discover_houdini_pref_dirs() -> list[Path]:
    home = Path.home()
    seen: set[Path] = set()
    found: list[Path] = []

    env_pref = os.environ.get("HOUDINI_USER_PREF_DIR", "").strip()
    if env_pref:
        p = Path(env_pref)
        if p.is_dir():
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(p)

    parents = [home, *documents_dirs()]
    for parent in parents:
        for pref in _scan_parent_for_prefs(parent):
            rp = pref.resolve()
            if rp not in seen:
                seen.add(rp)
                found.append(pref)
    return found


def pref_dirs_for_version(version: str) -> list[Path]:
    home = Path.home()
    candidates = [home / f"houdini{version}"]
    for docs in documents_dirs():
        candidates.append(docs / f"houdini{version}")
    existing = [p for p in candidates if p.is_dir()]
    if existing:
        seen: set[Path] = set()
        out: list[Path] = []
        for p in existing:
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                out.append(p)
        return out
    return [home / f"houdini{version}"]


def write_pointer(packages_dir: Path) -> Path:
    packages_dir.mkdir(parents=True, exist_ok=True)
    repo = REPO_ROOT.as_posix()
    data = {
        "env": [
            {"GLB_ASSET_BROWSER": repo},
            {
                "PYTHONPATH": {
                    "method": "prepend",
                    "value": f"{repo}/python",
                }
            },
            {
                # WebGL inside Houdini's QWebEngineView often fails against
                # Houdini's OpenGL context; ANGLE/D3D11 avoids that conflict.
                "QTWEBENGINE_CHROMIUM_FLAGS": {
                    "method": "prepend",
                    "value": "--use-angle=d3d11 --ignore-gpu-blocklist --enable-webgl",
                }
            },
        ],
        "path": "$GLB_ASSET_BROWSER/houdini",
    }
    dest = packages_dir / PACKAGE_NAME
    dest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return dest


def install_python_panels(pref: Path) -> list[Path]:
    """Copy panel + toolbar menu into prefs so the dropdown always sees them."""
    dest_dir = pref / "python_panels"
    dest_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for src in (PANEL_SRC, MENU_SRC):
        if not src.is_file():
            continue
        dest = dest_dir / src.name
        shutil.copy2(src, dest)
        written.append(dest)
    return written


def remove_pointer(packages_dir: Path) -> bool:
    dest = packages_dir / PACKAGE_NAME
    if dest.is_file():
        dest.unlink()
        return True
    return False


def uninstall_python_panels(pref: Path) -> list[Path]:
    removed: list[Path] = []
    dest_dir = pref / "python_panels"
    for name in (PANEL_NAME, MENU_NAME):
        dest = dest_dir / name
        if dest.is_file():
            dest.unlink()
            removed.append(dest)
    return removed


def main() -> int:
    parser = argparse.ArgumentParser(description="Install GLB Asset Browser into Houdini packages.")
    parser.add_argument("--houdini-version", help="Target prefs version, e.g. 22.0")
    parser.add_argument(
        "--all",
        action="store_true",
        help="Install into every houdiniX.Y prefs dir found under HOME and Documents",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove the package pointer and copied python_panels files",
    )
    args = parser.parse_args()

    if not CANONICAL_PACKAGE.is_file():
        print(f"Missing canonical package file: {CANONICAL_PACKAGE}", file=sys.stderr)
        return 1

    targets: list[Path] = []
    if args.all:
        targets = discover_houdini_pref_dirs()
        if not targets:
            targets = pref_dirs_for_version("22.0")
            print("No houdiniX.Y prefs found; will use", targets[0])
    elif args.houdini_version:
        targets = pref_dirs_for_version(args.houdini_version)
    else:
        existing = discover_houdini_pref_dirs()
        targets = existing if existing else pref_dirs_for_version("22.0")
        if not existing:
            print("No houdiniX.Y prefs found; will use", targets[0])

    for pref in targets:
        packages = pref / "packages"
        if args.uninstall:
            if remove_pointer(packages):
                print(f"Removed {packages / PACKAGE_NAME}")
            else:
                print(f"Nothing to remove in {packages}")
            for path in uninstall_python_panels(pref):
                print(f"Removed {path}")
        else:
            dest = write_pointer(packages)
            print(f"Installed pointer -> {dest}")
            print(f"  GLB_ASSET_BROWSER = {REPO_ROOT.as_posix()}")
            for path in install_python_panels(pref):
                print(f"Installed panel  -> {path}")

    if not args.uninstall:
        print("\nFully quit Houdini (File > Exit), then reopen.")
        print("Pane + > New Pane Tab Type > Misc > Python Panel")
        print("-> interface dropdown -> GLB Asset Browser")
        print("\nOr register in a running session:")
        print(
            '  exec(open(r"%s", encoding="utf-8").read())'
            % (REPO_ROOT / "scripts" / "register_panel.py").as_posix()
        )    return 0


if __name__ == "__main__":
    raise SystemExit(main())
