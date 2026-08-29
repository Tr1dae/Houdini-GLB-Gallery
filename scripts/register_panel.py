"""Register GLB Asset Browser in the *current* Houdini session (no restart).

Paste in Windows > Python Shell (adjust path if needed):

  exec(open(r"C:/path/to/Houdini-GLB-Gallery/scripts/register_panel.py", encoding="utf-8").read())
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
env_repo = os.environ.get("GLB_ASSET_BROWSER", "").strip()
if env_repo:
    REPO = Path(env_repo)

PYTHON_DIR = REPO / "python"
PANEL_FILE = REPO / "houdini" / "python_panels" / "GlbAssetBrowser.pypanel"
MENU_FILE = REPO / "houdini" / "python_panels" / "glb_toolbar_menu.pypanel"

if str(PYTHON_DIR) not in sys.path:
    sys.path.insert(0, str(PYTHON_DIR))

os.environ.setdefault("GLB_ASSET_BROWSER", REPO.as_posix())

import hou  # noqa: E402

if not PANEL_FILE.is_file():
    raise RuntimeError(f"Missing panel file: {PANEL_FILE}")

hou.pypanel.installFile(PANEL_FILE.as_posix())
if MENU_FILE.is_file():
    hou.pypanel.installFile(MENU_FILE.as_posix())

names = list(hou.pypanel.menuInterfaces())
if "GlbAssetBrowser" not in names:
    if "apexcallbackbrowser" in names:
        i = names.index("apexcallbackbrowser") + 1
        names.insert(i, "GlbAssetBrowser")
    else:
        names.append("GlbAssetBrowser")
    hou.pypanel.setMenuInterfaces(names)

iface = hou.pypanel.interfaceByName("GlbAssetBrowser")
print("Registered:", iface.name() if iface else "MISSING")
print("Menu now:", hou.pypanel.menuInterfaces())
print("Open Misc > Python Panel and pick GLB Asset Browser.")
