"""Import glTF/GLB into Houdini via USD Import SOP.

For ComfyUI-3D-Extracted-Saver exports, pass the `.gltf` (external textures),
not the embedded `.glb`.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional, Tuple

IMPORTS_SUBNET = "GLB_IMPORTS"


def _sanitize_node_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    if not cleaned:
        cleaned = "glb_asset"
    if cleaned[0].isdigit():
        cleaned = f"glb_{cleaned}"
    return cleaned[:64]


def _unique_name(parent, base: str) -> str:
    if parent.node(base) is None:
        return base
    i = 1
    while parent.node(f"{base}_{i}") is not None:
        i += 1
    return f"{base}_{i}"


def _find_usdimport_type() -> Optional[str]:
    """Return the SOP type name for USD Import, if available."""
    import hou

    sop = hou.sopNodeTypeCategory()
    candidates = (
        "usdimport",
        "usd_import",
        "kinefx::usdimport",
        "sop::usdimport",
    )
    for name in candidates:
        if sop.nodeType(name) is not None:
            return name
    # Fuzzy fallback
    for nt in sop.nodeTypes().values():
        n = nt.name().lower()
        if "usdimport" in n.replace(":", "") or n.endswith("usdimport"):
            return nt.name()
    return None


def _set_file_parm(node, path: str) -> bool:
    """Set the first plausible file path parameter on *node*."""
    candidates = (
        "filepath1",
        "filepath",
        "file",
        "usdfile",
        "inputfilepath",
        "filename",
    )
    for name in candidates:
        parm = node.parm(name)
        if parm is not None:
            parm.set(path)
            return True
    # Any string parm whose name suggests a path
    for parm in node.parms():
        pn = parm.name().lower()
        if "file" in pn or "path" in pn:
            try:
                parm.set(path)
                return True
            except Exception:
                continue
    return False


def _frame_node(node) -> None:
    import hou

    try:
        viewers = [
            p
            for p in hou.ui.paneTabs()
            if p.type() == hou.paneTabType.SceneViewer
        ]
        if not viewers:
            return
        viewer = viewers[0]
        node.setSelected(True, clear_all_selected=True)
        viewer.frameSelected()
    except Exception:
        pass


def import_glb(
    glb_path: Path | str,
    *,
    use_imports_subnet: bool = True,
    y_up_to_z_up: bool = True,
    frame: bool = True,
) -> Tuple[object, str]:
    """
    Create /obj[/GLB_IMPORTS]/<name> geo with a usdimport SOP.

    Prefer a `.gltf` path from Comfy Extracted Saver (external texture URIs).
    Returns (geo_node, message).
    """
    import hou

    path = Path(glb_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Model not found: {path}")

    type_name = _find_usdimport_type()
    if type_name is None:
        raise RuntimeError(
            "No USD Import SOP found (usdimport). "
            "This package expects Houdini's built-in usdimport node."
        )

    abs_path = path.as_posix()
    base_name = _sanitize_node_name(path.stem)

    with hou.undos.group("Import GLB"):
        obj = hou.node("/obj")
        if obj is None:
            raise RuntimeError("/obj not found")

        parent = obj
        if use_imports_subnet:
            subnet = obj.node(IMPORTS_SUBNET)
            if subnet is None:
                subnet = obj.createNode("subnet", IMPORTS_SUBNET)
                subnet.moveToGoodPosition()
            parent = subnet

        geo_name = _unique_name(parent, base_name)
        geo = parent.createNode("geo", geo_name)
        # Remove default file1 if present
        for child in list(geo.children()):
            if child.type().name() in ("file", "filecache"):
                try:
                    child.destroy()
                except Exception:
                    pass

        usd = geo.createNode(type_name, "usdimport1")
        if not _set_file_parm(usd, abs_path):
            raise RuntimeError(
                f"Could not set file path on {type_name}; "
                f"parms={[p.name() for p in usd.parms()]}"
            )

        display = usd
        if y_up_to_z_up:
            xform = geo.createNode("xform", "y_up_to_z_up")
            xform.setInput(0, usd)
            # Rotate -90 around X: Y-up (glTF) -> Z-up (Houdini)
            rx = xform.parm("rx")
            if rx is not None:
                rx.set(-90)
            display = xform

        display.setDisplayFlag(True)
        display.setRenderFlag(True)
        usd.moveToGoodPosition()
        if display is not usd:
            display.moveToGoodPosition()
        geo.layoutChildren()
        geo.moveToGoodPosition()
        if use_imports_subnet and parent is not obj:
            try:
                parent.layoutChildren()
            except Exception:
                pass

        if frame:
            _frame_node(geo)

    return geo, f"Imported to {geo.path()}"
