# AGENTS.md — glb_asset_browser

Agent notes for this Houdini package. Human-facing install steps: [README.md](README.md). Broader machine prefs lore: [`../AGENTS.md`](../AGENTS.md).

## Do not touch `$HFS`

Never install into Program Files. Use `install.py` → user prefs `packages/` + `python_panels/`.

## Prefs / “registry” gotcha (solved Aug 2026)

Houdini does not use a single Windows registry key for tools. Discovery is:

1. **Package JSON** in `$HOUDINI_USER_PREF_DIR/packages/`
2. **`.pypanel` files** on `HOUDINI_PATH/python_panels/`
3. **Toolbar menu** (`<interfacesMenu type="toolbar">`) controlling the Python Panel dropdown

### Trap 1 — wrong prefs directory

On this user’s machine:

- `hython` used `%USERPROFILE%\houdini22.0`
- The **GUI** used `%USERPROFILE%\OneDrive\Documents\houdini22.0` (active `houdini.pref`)

Installing only under `Documents\houdini22.0` or only under `%USERPROFILE%\houdini22.0` made the panel invisible in the GUI even though `hython` diagnostics looked fine.

`install.py` must target **HOME + Documents + OneDrive Documents** `houdiniX.Y` trees. Confirm live prefs with:

```python
import hou, os
print(hou.getenv("HOUDINI_USER_PREF_DIR") or os.environ.get("HOUDINI_USER_PREF_DIR"))
```

### Trap 2 — dropdown menu ignores `includeInToolbarMenu`

If any loaded `.pypanel` defines `<interfacesMenu>`, Houdini **ignores** menu hints on individual interfaces. A panel can be installed (`hou.pypanel.interfaceByName("GlbAssetBrowser")` works) and still missing from the dropdown.

This package ships `houdini/python_panels/glb_toolbar_menu.pypanel` listing `GlbAssetBrowser`, and `install.py` copies it into prefs `python_panels/`.

### Live session without restart

```python
exec(open(r"<repo>/scripts/register_panel.py").read())
```

Uses `hou.pypanel.installFile` + `setMenuInterfaces`.

## Layout to preserve

```
packages/glb_asset_browser.json   # relocatable template
houdini/python_panels/            # on HOUDINI_PATH via package "path"
houdini/toolbar/
python/glb_asset_browser/         # PYTHONPATH (version-agnostic)
resources/preview/                # vendored three.js, offline WebGL
install.py
scripts/register_panel.py
```

## Verify after changes

```python
import hou, os
print("pref", hou.getenv("HOUDINI_USER_PREF_DIR"))
print("env", os.environ.get("GLB_ASSET_BROWSER"))
print("iface", hou.pypanel.interfaceByName("GlbAssetBrowser"))
print("menu", hou.pypanel.menuInterfaces())
```

Import smoke (hython): `from glb_asset_browser.importer import import_glb` — node type is `usdimport`.

## ComfyUI-3D-Extracted-Saver alignment

Saver writes per-run folders with `{stem}.glb`, `{stem}.gltf`+`.bin`+PNG maps, optional `thumbnail_{stem}.jpg`.

Browser behavior:

- **Import** → `.gltf` (external textures; what Houdini needs)
- **Open 3D Preview** → `.glb` (embedded textures for three.js)
- **Gallery thumb** → `thumbnail_{stem}.jpg`

Do not import the embedded `.glb` into Houdini when a sibling `.gltf` exists.
