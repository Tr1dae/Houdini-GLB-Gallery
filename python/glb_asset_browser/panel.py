"""Main PySide UI for the GLB Asset Browser Python Panel."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional

try:
    from PySide6.QtCore import Qt, QSize, QTimer
    from PySide6.QtGui import QIcon, QPixmap, QColor, QPainter, QFont
    from PySide6.QtWidgets import (
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QLineEdit,
        QPushButton,
        QLabel,
        QFileDialog,
        QListWidget,
        QListWidgetItem,
        QComboBox,
        QCheckBox,
        QAbstractItemView,
        QSizePolicy,
        QMessageBox,
        QFrame,
    )
except ImportError:  # pragma: no cover
    from PySide2.QtCore import Qt, QSize, QTimer  # type: ignore
    from PySide2.QtGui import QIcon, QPixmap, QColor, QPainter, QFont  # type: ignore
    from PySide2.QtWidgets import (  # type: ignore
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QLineEdit,
        QPushButton,
        QLabel,
        QFileDialog,
        QListWidget,
        QListWidgetItem,
        QComboBox,
        QCheckBox,
        QAbstractItemView,
        QSizePolicy,
        QMessageBox,
        QFrame,
    )

from glb_asset_browser.scanner import GlbAsset, filter_assets, scan_glb_folder, sort_assets
from glb_asset_browser.settings import BrowserSettings
from glb_asset_browser.preview import open_glb_in_browser
from glb_asset_browser.importer import import_glb

ROLE_ASSET_PATH = int(Qt.UserRole) + 1
ICON_SIZE = 128


def _placeholder_icon(size: int = ICON_SIZE) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(QColor(55, 55, 55))
    painter = QPainter(pix)
    painter.setPen(QColor(140, 140, 140))
    font = QFont()
    font.setPointSize(11)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pix.rect(), Qt.AlignCenter, "GLB")
    painter.end()
    return QIcon(pix)


def _icon_for_asset(asset: GlbAsset, size: int = ICON_SIZE) -> QIcon:
    thumb = asset.thumbnail_path
    if thumb is not None:
        pix = QPixmap(str(thumb))
        if not pix.isNull():
            return QIcon(
                pix.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
    return _placeholder_icon(size)


class GlbAssetBrowserPanel(QWidget):
    """Folder browser + import controls (3D preview opens externally)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._settings = BrowserSettings()
        self._assets: List[GlbAsset] = []
        self._selected: Optional[GlbAsset] = None
        self._last_scan: Optional[datetime] = None
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(200)
        self._search_timer.timeout.connect(self._apply_filter)

        self._build_ui()
        self._restore_settings()
        if self._settings.base_folder:
            self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        top = QHBoxLayout()
        top.addWidget(QLabel("Base folder:"))
        self._folder_edit = QLineEdit()
        self._folder_edit.setPlaceholderText("ComfyUI / GLB export folder…")
        self._folder_edit.editingFinished.connect(self._on_folder_edited)
        top.addWidget(self._folder_edit, 1)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_folder)
        top.addWidget(browse_btn)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)
        top.addWidget(refresh_btn)
        root.addLayout(top)

        tools = QHBoxLayout()
        tools.addWidget(QLabel("Search:"))
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Filter by name…")
        self._search_edit.textChanged.connect(self._on_search_changed)
        tools.addWidget(self._search_edit, 1)
        tools.addWidget(QLabel("Sort:"))
        self._sort_combo = QComboBox()
        self._sort_combo.addItem("Name", "name")
        self._sort_combo.addItem("Modified", "mtime")
        self._sort_combo.addItem("Size", "size")
        self._sort_combo.currentIndexChanged.connect(self._apply_filter)
        tools.addWidget(self._sort_combo)
        self._sort_desc = QCheckBox("Desc")
        self._sort_desc.stateChanged.connect(self._apply_filter)
        tools.addWidget(self._sort_desc)
        root.addLayout(tools)

        self._list = QListWidget()
        self._list.setViewMode(QListWidget.IconMode)
        self._list.setIconSize(QSize(ICON_SIZE, ICON_SIZE))
        self._list.setResizeMode(QListWidget.Adjust)
        self._list.setMovement(QListWidget.Static)
        self._list.setSpacing(10)
        self._list.setSelectionMode(QAbstractItemView.SingleSelection)
        self._list.setUniformItemSizes(True)
        self._list.itemSelectionChanged.connect(self._on_selection_changed)
        self._list.itemDoubleClicked.connect(lambda _i: self._import_selected())
        root.addWidget(self._list, 1)

        meta_frame = QFrame()
        meta_frame.setFrameShape(QFrame.StyledPanel)
        meta = QVBoxLayout(meta_frame)
        self._meta_name = QLabel("—")
        self._meta_name.setWordWrap(True)
        font = self._meta_name.font()
        font.setBold(True)
        self._meta_name.setFont(font)
        self._meta_path = QLabel("")
        self._meta_path.setWordWrap(True)
        self._meta_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._meta_info = QLabel("")
        meta.addWidget(self._meta_name)
        meta.addWidget(self._meta_path)
        meta.addWidget(self._meta_info)
        root.addWidget(meta_frame)

        opts = QHBoxLayout()
        self._yup_check = QCheckBox("Y-up → Z-up")
        self._yup_check.setChecked(True)
        self._yup_check.setToolTip("Rotate −90° on X after import (glTF → Houdini)")
        self._subnet_check = QCheckBox("Under /obj/GLB_IMPORTS")
        self._subnet_check.setChecked(True)
        opts.addWidget(self._yup_check)
        opts.addWidget(self._subnet_check)
        opts.addStretch(1)
        root.addLayout(opts)

        btns = QHBoxLayout()
        self._preview_btn = QPushButton("Open 3D Preview")
        self._preview_btn.setEnabled(False)
        self._preview_btn.setToolTip("Turntable in your system browser (WebGL works there)")
        self._preview_btn.clicked.connect(self._open_preview)
        btns.addWidget(self._preview_btn)
        self._import_btn = QPushButton("Import")
        self._import_btn.setEnabled(False)
        self._import_btn.clicked.connect(self._import_selected)
        btns.addWidget(self._import_btn)
        root.addLayout(btns)

        self._status = QLabel("Set a base folder to begin.")
        self._status.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        root.addWidget(self._status)

    def _restore_settings(self) -> None:
        self._folder_edit.setText(self._settings.base_folder)
        self._search_edit.setText(self._settings.search_query)
        key = self._settings.sort_key
        idx = self._sort_combo.findData(key)
        if idx >= 0:
            self._sort_combo.setCurrentIndex(idx)
        self._sort_desc.setChecked(self._settings.sort_descending)
        self._yup_check.setChecked(self._settings.y_up_to_z_up)
        self._subnet_check.setChecked(self._settings.use_imports_subnet)

    def _persist_settings(self) -> None:
        self._settings.base_folder = self._folder_edit.text().strip()
        self._settings.search_query = self._search_edit.text()
        self._settings.sort_key = str(self._sort_combo.currentData() or "name")
        self._settings.sort_descending = self._sort_desc.isChecked()
        self._settings.y_up_to_z_up = self._yup_check.isChecked()
        self._settings.use_imports_subnet = self._subnet_check.isChecked()

    def _browse_folder(self) -> None:
        start = self._folder_edit.text().strip() or str(Path.home())
        path = QFileDialog.getExistingDirectory(self, "Select GLB base folder", start)
        if path:
            self._folder_edit.setText(path)
            self._persist_settings()
            self.refresh()

    def _on_folder_edited(self) -> None:
        self._persist_settings()
        self.refresh()

    def refresh(self) -> None:
        folder = self._folder_edit.text().strip()
        self._persist_settings()
        if not folder:
            self._assets = []
            self._list.clear()
            self._status.setText("Set a base folder to begin.")
            return
        root = Path(folder)
        if not root.is_dir():
            self._assets = []
            self._list.clear()
            self._status.setText(f"Folder not found: {folder}")
            return
        self._assets = scan_glb_folder(root)
        self._last_scan = datetime.now()
        self._apply_filter()

    def _on_search_changed(self, _text: str) -> None:
        self._search_timer.start()

    def _apply_filter(self) -> None:
        self._persist_settings()
        query = self._search_edit.text()
        key = str(self._sort_combo.currentData() or "name")
        desc = self._sort_desc.isChecked()
        visible = sort_assets(filter_assets(self._assets, query), key=key, descending=desc)
        self._populate_list(visible)
        when = self._last_scan.strftime("%H:%M:%S") if self._last_scan else "—"
        self._status.setText(
            f"{len(visible)} / {len(self._assets)} assets · scanned {when}"
        )

    def _populate_list(self, assets: List[GlbAsset]) -> None:
        current_path = self._selected.path if self._selected else None
        self._list.blockSignals(True)
        self._list.clear()
        for asset in assets:
            item = QListWidgetItem(_icon_for_asset(asset), asset.name)
            tip = f"{asset.rel_path}\n{asset.size_label} · {asset.mtime_label} · import .{asset.format_label}"
            if asset.preview_path != asset.path:
                tip += f"\npreview: {asset.preview_path.name}"
            if asset.thumbnail_path is not None:
                tip += f"\nthumb: {asset.thumbnail_path.name}"
            item.setToolTip(tip)
            item.setData(ROLE_ASSET_PATH, str(asset.path))
            item.setSizeHint(QSize(ICON_SIZE + 24, ICON_SIZE + 36))
            self._list.addItem(item)
            if current_path is not None and asset.path == current_path:
                item.setSelected(True)
                self._list.setCurrentItem(item)
        self._list.blockSignals(False)
        if self._list.currentItem() is None:
            self._set_selected(None)
        else:
            self._on_selection_changed()

    def _asset_from_item(self, item: QListWidgetItem) -> Optional[GlbAsset]:
        if item is None:
            return None
        path = item.data(ROLE_ASSET_PATH)
        if not path:
            return None
        target = Path(path)
        for asset in self._assets:
            if asset.path == target:
                return asset
        return None

    def _on_selection_changed(self) -> None:
        items = self._list.selectedItems()
        asset = self._asset_from_item(items[0]) if items else None
        self._set_selected(asset)

    def _set_selected(self, asset: Optional[GlbAsset]) -> None:
        self._selected = asset
        enabled = asset is not None
        self._import_btn.setEnabled(enabled)
        self._preview_btn.setEnabled(enabled)
        if asset is None:
            self._meta_name.setText("—")
            self._meta_path.setText("")
            self._meta_info.setText("")
            return
        self._meta_name.setText(asset.name)
        self._meta_path.setText(str(asset.path))
        thumb = asset.thumbnail_path
        thumb_line = f"thumb: {thumb.name}" if thumb else "thumb: (none)"
        preview_line = (
            f"preview: {asset.preview_path.name}"
            if asset.preview_path != asset.path
            else f"preview: {asset.path.name}"
        )
        self._meta_info.setText(
            f"import .{asset.format_label} · {asset.size_label} · {asset.mtime_label}\n"
            f"{asset.rel_path}\n{preview_line}\n{thumb_line}"
        )

    def _open_preview(self) -> None:
        if self._selected is None:
            return
        try:
            url = open_glb_in_browser(self._selected.preview_path)
            self._status.setText(f"Opened preview: {url}")
        except Exception as exc:
            self._status.setText(f"Preview failed: {exc}")
            QMessageBox.warning(self, "GLB Preview Failed", str(exc))

    def _import_selected(self) -> None:
        if self._selected is None:
            return
        self._persist_settings()
        try:
            _geo, message = import_glb(
                self._selected.path,
                use_imports_subnet=self._subnet_check.isChecked(),
                y_up_to_z_up=self._yup_check.isChecked(),
                frame=True,
            )
            self._status.setText(message)
        except Exception as exc:
            self._status.setText(f"Import failed: {exc}")
            QMessageBox.warning(self, "GLB Import Failed", str(exc))

    def onActivate(self) -> None:
        pass

    def onDeactivate(self) -> None:
        self._persist_settings()

    def onDestroy(self) -> None:
        self._persist_settings()
