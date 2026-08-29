# Houdini GLB Gallery

Browse ComfyUI (and other) glTF/GLB export folders inside Houdini: gallery thumbnails, search, one-click import, and an external-browser 3D turntable.

Designed for **ComfyUI-3D-Extracted-Saver**-style folders (`.gltf` + external textures + `thumbnail_{stem}.jpg`), and plain `.glb` files too.

Portable Houdini **package** — clone anywhere, run `install.py`, never copies into Program Files / `$HFS`.

Repo: [Tr1dae/Houdini-GLB-Gallery](https://github.com/Tr1dae/Houdini-GLB-Gallery)

## Requirements

- Houdini **19.5+** (developed on **22.0** / Py3.13)
- Built-in **USD Import** SOP (`usdimport`) and glTF USD support (shipped with recent Houdini)
- Python 3 for `install.py` (system Python or `hython` is fine)

## Install

### 1. Clone

```bash
git clone https://github.com/Tr1dae/Houdini-GLB-Gallery.git
cd Houdini-GLB-Gallery
```

### 2. Register with Houdini

```bash
python install.py
```

Useful variants:

```bash
python install.py --houdini-version 22.0   # only that prefs version
python install.py --all                    # every houdiniX.Y found
python install.py --uninstall              # remove pointers + copied panels
```

`install.py` writes into **all** candidate prefs trees it finds:

- `%USERPROFILE%\houdiniX.Y`
- `%USERPROFILE%\Documents\houdiniX.Y`
- `%USERPROFILE%\OneDrive\Documents\houdiniX.Y` (common when OneDrive redirects Documents)

For each prefs dir it:

1. Writes `packages/glb_asset_browser.json` (`GLB_ASSET_BROWSER`, `PYTHONPATH`, `HOUDINI_PATH`)
2. Copies `GlbAssetBrowser.pypanel` + `glb_toolbar_menu.pypanel` into `python_panels/`

### 3. Restart Houdini

**File → Exit**, then reopen (a soft restart is not enough for packages).

### 4. Open the panel

1. Pane **`+`** → **New Pane Tab Type** → **Misc** → **Python Panel**
2. Interface dropdown → **GLB Asset Browser**

Optional: shelf set **GLB Asset Browser** → **GLB Browser**.

### Register without restart (optional)

In **Windows → Python Shell** (after `install.py`, with the package on disk):

```python
import os, sys
repo = r"C:/path/to/Houdini-GLB-Gallery"  # your clone
sys.path.insert(0, os.path.join(repo, "python"))
os.environ["GLB_ASSET_BROWSER"] = repo
exec(open(os.path.join(repo, "scripts", "register_panel.py"), encoding="utf-8").read())
```

Or, from that clone:

```python
exec(open(r"C:/path/to/Houdini-GLB-Gallery/scripts/register_panel.py", encoding="utf-8").read())
```

## Usage

Point **Base folder** at your ComfyUI `output/` tree (or a subfolder of Extracted Saver exports).

Each Extracted Saver run looks like:

```
overgrown_vines_00001/
  overgrown_vines_00001.glb      # browser preview (embedded textures)
  overgrown_vines_00001.gltf     # Houdini import (external texture URIs)
  overgrown_vines_00001.bin
  baseColor.png / metallicRoughness.png / …
  thumbnail_overgrown_vines_00001.jpg
```

The gallery **dedupes** `.glb`+`.gltf` into one card:

| Action | File used |
|---|---|
| Gallery thumb | `thumbnail_{stem}.jpg` (then older sidecars) |
| **Import** | `.gltf` when present, else `.glb` |
| **Open 3D Preview** | `.glb` when present, else `.gltf` |

1. Search / sort the grid; select an asset.
2. Optional: **Y-up → Z-up**, **Under /obj/GLB_IMPORTS**.
3. **Import** (double-click also imports) or **Open 3D Preview**.

Import creates `/obj/GLB_IMPORTS/<name>` with a `usdimport` SOP and an optional `xform` (−90° X) for glTF Y-up → Houdini Z-up.

## Troubleshooting

### Panel missing from the dropdown

Houdini “registration” is prefs + packages + Python Panel menus — not the Windows Registry.

**Wrong prefs folder:** `hython` and the GUI may use different `$HOUDINI_USER_PREF_DIR`. Re-run `python install.py`, then fully quit/reopen Houdini.

Check inside Houdini:

```python
import hou, os
print(hou.getenv("HOUDINI_USER_PREF_DIR") or os.environ.get("HOUDINI_USER_PREF_DIR"))
print(os.environ.get("GLB_ASSET_BROWSER"))
print(hou.pypanel.interfaceByName("GlbAssetBrowser"))
print(hou.pypanel.menuInterfaces())
```

**Toolbar menu:** if any `.pypanel` defines `<interfacesMenu>`, menu hints are ignored. This repo ships `glb_toolbar_menu.pypanel` listing `GlbAssetBrowser`.

### Embedded WebGL in Houdini

WebGL inside Houdini’s `QWebEngineView` usually fails (GPU context conflict). This tool does **not** embed a 3D view — use **Open 3D Preview** (system browser).

## Upgrade / later Houdini versions

```bash
cd Houdini-GLB-Gallery
git pull
python install.py --houdini-version 23.0   # or --all
```

Restart that Houdini version. Do **not** copy this package into `$HFS`.

## Layout

```
Houdini-GLB-Gallery/
  install.py
  scripts/register_panel.py
  packages/glb_asset_browser.json
  houdini/
    python_panels/GlbAssetBrowser.pypanel
    python_panels/glb_toolbar_menu.pypanel
    toolbar/glb_asset_browser.shelf
  python/glb_asset_browser/
  resources/preview/          # vendored three.js turntable
```

## License

MIT — see [LICENSE](LICENSE). Preview uses [three.js](https://threejs.org/) (MIT) under `resources/preview/vendor/`.
