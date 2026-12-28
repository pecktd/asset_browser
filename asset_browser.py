import os
from pathlib import Path

from qtpy import QtCore, QtGui, QtWidgets

from asset_browser.host import IN_MAYA, mc
from asset_browser.models import WorkFile
from asset_browser.utils import (
    copy_folder,
    current_user,
    get_maya_scene_path,
    load_prefs,
    load_session_state,
    open_folder,
    save_prefs,
    save_session_state,
)
from asset_browser.widgets import (
    LineEditWidget,
    ListItemWidget,
    SettingsDialog,
    SpinBoxWidget,
    TypeToFilterListWidget,
)


class AssetBrowser(QtWidgets.QMainWindow):
    window = None

    def __init__(self, parent=None):
        super().__init__(parent)

        self.selected_path = Path(os.getenv("PROJ_ROOT"))
        self.prefs: dict = load_prefs()

        self.setObjectName("AssetBrowser")
        self.setWindowTitle("AssetBrowser" if IN_MAYA else "AssetBrowser (standalone)")
        self.resize(1100, 700)

        self._setup_ui()
        self._connect_signals()
        self._apply_style()
        self._load_initial_state()

    # ------- UI construction -------

    def _setup_ui(self):
        self.central_widget = QtWidgets.QWidget(self)
        self.setCentralWidget(self.central_widget)

        self.central_vl = QtWidgets.QVBoxLayout(self.central_widget)
        self.central_vl.setSpacing(0)
        self.central_vl.setContentsMargins(5, 5, 5, 5)

        self.main_vl = QtWidgets.QVBoxLayout()
        self.main_vl.setSpacing(0)
        self.central_vl.addLayout(self.main_vl)

        self.menu_bar = QtWidgets.QMenuBar(self)
        self.menu_bar.setGeometry(QtCore.QRect(0, 0, 620, 21))
        self.setMenuBar(self.menu_bar)

        self.menu_line = QtWidgets.QFrame(self.central_widget)
        self.menu_line.setFrameShape(QtWidgets.QFrame.HLine)
        self.menu_line.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.main_vl.addWidget(self.menu_line)

        self.main_hl = QtWidgets.QHBoxLayout()
        self.main_hl.setSpacing(0)
        self.main_vl.addLayout(self.main_hl)

        self.tools_hl = QtWidgets.QHBoxLayout()
        self.tools_hl.setSpacing(0)
        self.main_vl.addLayout(self.tools_hl)

        self._setup_browser_columns()
        self._setup_tool_bar()
        self._rebuild_menu_bar()

        if not IN_MAYA:
            for but in (self.save_but, self.launch_workspace_but):
                but.setEnabled(False)
                but.setToolTip("Only available inside Maya.")

    def _setup_browser_columns(self):
        # Project column
        self.project_vl = QtWidgets.QVBoxLayout()
        self.project_vl.setSpacing(0)
        self.main_hl.addLayout(self.project_vl)

        self.project_widget = TypeToFilterListWidget(
            "Projects", Path(os.getenv("PROJ_ROOT")), with_create_button=True
        )
        self.project_vl.addWidget(self.project_widget)

        # Asset / step column
        self.asset_vl = QtWidgets.QVBoxLayout()
        self.asset_vl.setSpacing(0)
        self.main_hl.addLayout(self.asset_vl)

        self.asset_widget = TypeToFilterListWidget("Assets", "", with_create_button=True)
        self.asset_vl.addWidget(self.asset_widget)

        self.asset_step_line = QtWidgets.QFrame(self.central_widget)
        self.asset_step_line.setFrameShape(QtWidgets.QFrame.HLine)
        self.asset_step_line.setFrameShadow(QtWidgets.QFrame.Sunken)
        self.asset_vl.addWidget(self.asset_step_line)

        self.step_widget = ListItemWidget("Steps", "")
        self.asset_vl.addWidget(self.step_widget)

        self.asset_vl.setStretch(0, 3)
        self.asset_vl.setStretch(2, 1)

        # File column
        self.file_vl = QtWidgets.QVBoxLayout()
        self.file_vl.setSpacing(0)
        self.main_hl.addLayout(self.file_vl)

        self.file_widget = TypeToFilterListWidget("Files", "")
        self.file_vl.addWidget(self.file_widget)

        # Rigging column
        self.rigging_component_vl = QtWidgets.QVBoxLayout()
        self.rigging_component_vl.setSpacing(0)
        self.main_hl.addLayout(self.rigging_component_vl)

        self.variant_widget = ListItemWidget("Variants", "")
        self.rigging_component_vl.addWidget(self.variant_widget)

        self.create_variant_but = QtWidgets.QPushButton("Create Variant")
        self.rigging_component_vl.addWidget(self.create_variant_but)

        self.workspace_widget = ListItemWidget("Workspaces", "")
        self.rigging_component_vl.addWidget(self.workspace_widget)

        # Open / Create sit side by side under the workspace list: Open 75%, Create 25%.
        self.launch_workspace_but = QtWidgets.QPushButton("Open Workspace")
        self.create_workspace_but = QtWidgets.QPushButton("Create")
        self.workspace_but_hl = QtWidgets.QHBoxLayout()
        self.workspace_but_hl.setContentsMargins(0, 0, 0, 0)
        self.workspace_but_hl.addWidget(self.launch_workspace_but, 3)
        self.workspace_but_hl.addWidget(self.create_workspace_but, 1)
        self.rigging_component_vl.addLayout(self.workspace_but_hl)

        self.rigging_component_widget = ListItemWidget("Rigging Components", "")
        self.rigging_component_vl.addWidget(self.rigging_component_widget)

        # Buttons keep their natural height; the three lists share the rest.
        self.rigging_component_vl.setStretch(0, 2)  # variants
        self.rigging_component_vl.setStretch(2, 2)  # workspaces
        self.rigging_component_vl.setStretch(4, 3)  # rigging components

        self.main_hl.setStretch(0, 1)
        self.main_hl.setStretch(1, 2)
        self.main_hl.setStretch(2, 5)
        self.main_hl.setStretch(3, 1)

    def _setup_tool_bar(self):
        self.variant_le = LineEditWidget("Variant")
        self.tools_hl.addWidget(self.variant_le)

        self.user_le = LineEditWidget("User")
        self.tools_hl.addWidget(self.user_le)

        self.task_le = LineEditWidget("Task")
        self.tools_hl.addWidget(self.task_le)

        self.main_ver_sb = SpinBoxWidget("Main Version")
        self.main_ver_sb.val_sb.setMinimum(1)
        self.main_ver_sb.val_sb.setMaximum(999)
        self.tools_hl.addWidget(self.main_ver_sb)

        self.sub_ver_sb = SpinBoxWidget("Sub Version")
        self.sub_ver_sb.val_sb.setMinimum(1)
        self.sub_ver_sb.val_sb.setMaximum(99)
        self.tools_hl.addWidget(self.sub_ver_sb)

        self.save_but = QtWidgets.QPushButton("Save")
        self.tools_hl.addWidget(self.save_but)

        for i in range(6):
            self.tools_hl.setStretch(i, 1)
        self.tools_hl.setStretch(6, 2)

    def _rebuild_menu_bar(self):
        self.menu_bar.clear()
        self.file_menu = self.menu_bar.addMenu("&File")

        def add_action(label, handler, shortcut=None, maya_only=False):
            act = QtWidgets.QAction(label, self)
            if shortcut:
                act.setShortcut(QtGui.QKeySequence(shortcut))
            act.triggered.connect(handler)
            act.setEnabled(IN_MAYA or not maya_only)
            self.file_menu.addAction(act)

        add_action("&Open Folder", self._open_folder_triggered)
        self.file_menu.addSeparator()
        add_action("Copy path to clipboard", self._copy_path_clicked)
        add_action("Copy stem to clipboard", self._copy_stem_clicked)
        self.file_menu.addSeparator()
        add_action("&Save", self._save_clicked, maya_only=True)
        add_action("&Open File", self._open_file_triggered)
        self.file_menu.addSeparator()
        add_action("&Import", self._import_triggered, "Ctrl+I", maya_only=True)
        add_action("&Create Reference...", self._ref_triggered, "Ctrl+R", maya_only=True)
        add_action(
            "Open &Workspace", self._open_workspace_triggered, "Ctrl+Shift+O", maya_only=True
        )
        self.file_menu.addSeparator()
        add_action("&Settings...", self._open_settings_triggered)

    def _connect_signals(self):
        def on_click_or_select(list_widget, handler):
            list_widget.itemClicked.connect(handler)
            list_widget.itemSelectionChanged.connect(handler)

        for widget, handler in (
            (self.project_widget, self._project_clicked),
            (self.asset_widget, self._asset_clicked),
            (self.step_widget, self._step_clicked),
            (self.variant_widget, self._variant_clicked),
            (self.workspace_widget, self._workspace_clicked),
        ):
            widget.list.itemSelectionChanged.connect(handler)
            widget.list.itemClicked.connect(lambda _item, h=handler: self._refresh_columns(h))

        on_click_or_select(self.file_widget.list, self._file_clicked)
        on_click_or_select(self.rigging_component_widget.list, self._rigging_component_file_clicked)

        for widget in (self.file_widget, self.rigging_component_widget):
            widget.list.itemDoubleClicked.connect(
                lambda item, w=widget: self._file_double_clicked(w, item)
            )
        self.launch_workspace_but.clicked.connect(self._open_workspace_triggered)
        self.save_but.clicked.connect(self._save_clicked)
        self.project_widget.create_but.clicked.connect(self._create_project_clicked)
        self.asset_widget.create_but.clicked.connect(self._create_asset_clicked)
        self.create_variant_but.clicked.connect(self._create_variant_clicked)
        self.create_workspace_but.clicked.connect(self._create_workspace_clicked)

    def _apply_style(self):
        self.setStyleSheet(
            "QStatusBar, QPushButton, QListWidget, QLabel, "
            "QComboBox, QMenuBar, QSpinBox, QLineEdit{font-size: 11pt;}"
        )

    def _load_initial_state(self):
        self._show_all_rigging_uis(False)
        self.project_widget.pop_folders()

        # Prefer the open scene's location; fall back to the last session on exit.
        scene_path = get_maya_scene_path()
        if not (scene_path and self._restore_selection_from_scene(scene_path)):
            self._restore_session_state()

        self.user_le.line_edit.setText(current_user())

    def _restore_selection_from_scene(self, scene_path: Path) -> bool:
        """Mirror the open Maya scene's location in the browser columns.

        Regular scene layout:    <project>/assets/<asset>/work/<step>/<file>
        Workspace scene layout:  <project>/assets/<asset>/work/<step>/<variant>/<workspace>/<file>

        If part of the path can't be found, the selection stops at the deepest folder that can.
        Returns True if at least the project was selected.
        """
        parts = self._pipeline_parts(scene_path)
        if not parts:
            return False

        names = [parts[0]]
        if len(parts) > 2 and parts[1] == "assets":
            names.append(parts[2])
            if len(parts) > 4 and parts[3] == "work":
                names.extend(parts[4:])

        widgets = [self.project_widget, self.asset_widget, self.step_widget]
        if len(names) == 4:
            widgets.append(self.file_widget)
        else:
            widgets += [self.variant_widget, self.workspace_widget, self.rigging_component_widget]

        return self._select_chain(zip(widgets, names)) > 0

    def _pipeline_parts(self, scene_path: Path) -> tuple:
        """Return the scene path's parts from the project folder down, or () if not in one."""
        try:
            return scene_path.relative_to(self.project_widget.path).parts
        except ValueError:
            pass

        # The project root may be reached through another drive or mount.
        parts = scene_path.parts
        for i in range(1, len(parts) - 2):
            if parts[i] == "assets" and parts[i + 2] == "work":
                return parts[i - 1 :]
        return ()

    @staticmethod
    def _select_chain(pairs) -> int:
        """Select ``(widget, name)`` pairs in order, stopping at the first that isn't found.

        Each selection cascades and populates the next column. Returns how many were selected.
        """
        count = 0
        for widget, name in pairs:
            if not name or not widget.select_by_name(name):
                break
            count += 1
        return count

    # ------- Session persistence (restore last location when no scene is open) -------

    _SESSION_WIDGETS = (
        ("project", "project_widget"),
        ("asset", "asset_widget"),
        ("step", "step_widget"),
        ("variant", "variant_widget"),
        ("workspace", "workspace_widget"),
        ("file", "file_widget"),
        ("rigging_component", "rigging_component_widget"),
    )

    def _save_session_state(self):
        save_session_state(self._get_selection_state())

    def _restore_session_state(self):
        self._apply_selection_state(load_session_state())

    def _get_selection_state(self) -> dict:
        return {key: getattr(self, attr).get_selected() for key, attr in self._SESSION_WIDGETS}

    def _apply_selection_state(self, state: dict):
        """Select the columns named in ``state``, as deep as they still exist."""

        def select(*keys):
            widgets = dict(self._SESSION_WIDGETS)
            pairs = [(getattr(self, widgets[key]), state.get(key)) for key in keys]
            return self._select_chain(pairs) == len(pairs)

        if select("project", "asset", "step"):
            select("file")
            select("variant", "workspace", "rigging_component")

    def closeEvent(self, event):
        self._save_session_state()
        super().closeEvent(event)

    def _show_all_rigging_uis(self, show: bool):
        self._set_layout_widgets_visible(self.rigging_component_vl, show)

    @classmethod
    def _set_layout_widgets_visible(cls, layout: QtWidgets.QLayout, show: bool):
        """Recursively toggle every widget in ``layout`` (including nested layouts)."""
        for i in range(layout.count()):
            item: QtWidgets.QLayoutItem = layout.itemAt(i)
            widget: QtWidgets.QWidget = item.widget()
            if widget is not None:
                widget.setVisible(show)
            elif item.layout() is not None:
                cls._set_layout_widgets_visible(item.layout(), show)

    # ------- Cascade helper -------

    def _cascade(self, source_widget, downstream_widgets, subfolder: str = "") -> Path | None:
        """Resets downstream lists, validates the source selection, returns the resulting path.

        Returns None if there is no selection or the resulting path doesn't exist. Either way
        ``selected_path`` moves to the deepest folder found, never staying on an old selection.
        """
        for w in downstream_widgets:
            w.reset()

        selected = source_widget.get_selected()
        if not selected:
            if source_widget.path:
                self.selected_path = source_widget.path
            return None

        folder = source_widget.path / selected
        path = folder / subfolder
        if not path.exists():
            self.selected_path = folder if folder.exists() else source_widget.path
            return None

        self.selected_path = path
        return path

    def _refresh_columns(self, handler):
        """Re-read the columns below a clicked item, keeping what is selected in them.

        Clicking an already selected item must not lose the selection further down.
        """
        state = self._get_selection_state()
        handler()
        clicked_path = self.selected_path
        self._apply_selection_state(state)
        self.selected_path = clicked_path

    # ------- Column cascade handlers -------

    def _project_clicked(self):
        path = self._cascade(
            self.project_widget,
            [
                self.asset_widget,
                self.step_widget,
                self.file_widget,
                self.variant_widget,
                self.workspace_widget,
                self.rigging_component_widget,
            ],
            subfolder="assets",
        )
        if path is None:
            return
        self.asset_widget.path = path
        self.asset_widget.pop_folders()

    def _create_project_clicked(self):
        self._create_folder(
            self.project_widget, "Create Project", "Project name:", subfolders=("assets",)
        )

    def _create_asset_clicked(self):
        self._create_folder(
            self.asset_widget, "Create Asset", "Asset name:", subfolders=("work", "rig")
        )

    def _create_variant_clicked(self):
        """Create an empty variant folder in the current step's folder."""
        self._create_folder(self.variant_widget, "Create Variant", "Variant name:")

    def _create_workspace_clicked(self):
        """Create a workspace in the selected variant.

        If a workspace template root is configured (``File > Settings...``) and holds template
        folders, the user picks one and it is copied verbatim into the variant. Otherwise an
        empty workspace folder is created.
        """
        title = "Create Workspace"
        dest_root = self.workspace_widget.path
        if not isinstance(dest_root, Path) or not dest_root.exists():
            self._info(title, "Select a variant first.")
            return

        template_src = self._pick_workspace_template(title)
        if template_src is False:  # a template picker was shown but cancelled
            return

        name = self._prompt_name(title, "Workspace name:")
        if not name:
            return

        dest = dest_root / name
        if dest.exists():
            self._info(title, f"'{name}' already exists.")
            return

        if template_src:
            copy_folder(template_src, dest)
        else:
            dest.mkdir(parents=True)
        self.workspace_widget.pop_folders()
        self.workspace_widget.select_by_name(name)

    def _pick_workspace_template(self, title: str):
        """Prompt for a template workspace to copy.

        Returns the chosen template ``Path``, ``None`` if no template root is configured or it
        holds no templates (caller then creates an empty folder), or ``False`` if the user
        cancelled the picker.
        """
        template_root = self.prefs.get("workspace_template_root", "")
        if not template_root:
            return None

        template_root = Path(template_root)
        if not template_root.is_dir():
            return None

        templates = sorted(
            f.name for f in template_root.iterdir() if f.is_dir() and not f.name.startswith(".")
        )
        if not templates:
            return None

        template, ok = QtWidgets.QInputDialog.getItem(
            self, title, "Template workspace:", templates, 0, False
        )
        if not ok:
            return False
        return template_root / template

    def _create_folder(self, widget, title: str, message: str, subfolders: tuple = ()):
        """Prompt for a name and create ``<widget.path>/<name>/<*subfolders>``."""
        base = widget.path
        if not isinstance(base, Path) or not base.exists():
            self._info(title, "Select a parent item first.")
            return

        name = self._prompt_name(title, message)
        if not name:
            return

        new_path = base / name
        if new_path.exists():
            self._info(title, f"'{name}' already exists.")
            return

        new_path.joinpath(*subfolders).mkdir(parents=True)
        widget.pop_folders()
        widget.select_by_name(name)

    def _asset_clicked(self):
        old_step = self.step_widget.get_selected()
        path = self._cascade(
            self.asset_widget,
            [
                self.step_widget,
                self.file_widget,
                self.variant_widget,
                self.workspace_widget,
                self.rigging_component_widget,
            ],
            subfolder="work",
        )
        if path is None:
            return
        self.step_widget.path = path
        self.step_widget.pop_folders()
        if old_step:
            self.step_widget.select_by_name(old_step)

    def _step_clicked(self):
        selected = self.step_widget.get_selected()
        path = self._cascade(
            self.step_widget,
            [
                self.file_widget,
                self.variant_widget,
                self.workspace_widget,
                self.rigging_component_widget,
            ],
        )
        if path is None:
            return
        self.file_widget.path = path
        self.file_widget.pop_files()
        self.variant_widget.path = path
        self.variant_widget.pop_folders()
        self._show_all_rigging_uis(selected == "rig")

    def _variant_clicked(self):
        path = self._cascade(
            self.variant_widget,
            [self.workspace_widget, self.rigging_component_widget],
        )
        if path is None:
            return
        self.workspace_widget.path = path
        self.workspace_widget.pop_folders()

    def _workspace_clicked(self):
        path = self._cascade(
            self.workspace_widget,
            [self.rigging_component_widget],
        )
        if path is None:
            return
        self.rigging_component_widget.path = path
        self.rigging_component_widget.pop_files()

    def _file_clicked(self):
        selected_file = self.file_widget.get_selected()
        if not selected_file:
            return

        self.selected_path = self.file_widget.path / selected_file
        work_file = WorkFile.from_file_path(self.selected_path)
        if not work_file:  # not named to the pipeline convention
            return

        self.variant_le.line_edit.setText(work_file.var)
        self.user_le.line_edit.setText(current_user())
        self.task_le.line_edit.setText(work_file.task)
        self.main_ver_sb.val_sb.setValue(work_file.ver)
        self.sub_ver_sb.val_sb.setValue(work_file.sub_ver)

    def _rigging_component_file_clicked(self):
        selected_file = self.rigging_component_widget.get_selected()
        if selected_file:
            self.selected_path = self.rigging_component_widget.path / selected_file

    def _file_double_clicked(self, widget, item):
        self.selected_path = widget.path / item.name
        self._open_scene(self.selected_path)

    # ------- Menu actions -------

    def _copy_path_clicked(self):
        QtWidgets.QApplication.clipboard().setText(str(self.selected_path))

    def _copy_stem_clicked(self):
        QtWidgets.QApplication.clipboard().setText(Path(self.selected_path).stem)

    def _open_file_triggered(self):
        self._open_scene(str(self.selected_path))

    def _open_folder_triggered(self):
        open_folder(self.selected_path)

    def _import_triggered(self):
        if not self._require_maya("Import"):
            return
        if self._confirm("Import:", self.selected_path):
            mc.file(self.selected_path, i=True)

    def _ref_triggered(self):
        if not self._require_maya("Create Reference"):
            return
        if self._confirm("Create Reference:", self.selected_path):
            mc.file(self.selected_path, r=True, ns=self.selected_path.stem)

    def _open_workspace_triggered(self):
        """Launch the rigging workspace UI chosen in Settings.

        Imported lazily so the browser still loads in environments where the selected UI
        (``pkrig3_ui`` at home / ``megarig_ui`` at the office) is not installed.
        """
        # The workspace UIs import maya.cmds at module level, so they need a Maya session.
        if not self._require_maya("Open Workspace"):
            return

        ui_choice = self.prefs.get("workspace_ui", "pkrig3")
        try:
            if ui_choice == "megarig":
                from megarig_ui import run_workspace
            else:
                from pkrig3_ui import run_workspace
        except ImportError:
            self._info(
                "Open Workspace",
                f"The '{ui_choice}' workspace UI is not available in this environment.",
            )
            return

        workspace = run_workspace.maya_run()
        workspace.folder_browser.line_edit.setText(str(self.workspace_widget.path))
        workspace.workspace_list.select_by_name(self.workspace_widget.get_selected())

    def _open_settings_triggered(self):
        dialog = SettingsDialog(self, self.prefs)
        if dialog.exec_():
            self.prefs = dialog.get_prefs()
            save_prefs(self.prefs)

    # ------- Dialogs (Qt, so they work both inside Maya and standalone) -------

    def _confirm(self, title: str, message) -> bool:
        box = QtWidgets.QMessageBox
        result = box.question(self, title, str(message), box.Yes | box.No, box.No)
        return result == box.Yes

    def _info(self, title: str, message) -> None:
        QtWidgets.QMessageBox.information(self, title, str(message))

    def _prompt_name(self, title: str, message: str) -> str:
        """Ask for a name; returns the stripped text, or "" if cancelled/empty."""
        name, ok = QtWidgets.QInputDialog.getText(self, title, message)
        return name.strip() if ok else ""

    def _require_maya(self, action: str) -> bool:
        if IN_MAYA:
            return True
        self._info(action, f"{action} is only available inside Maya.")
        return False

    # ------- Save / open -------

    def save_warning(self):
        if not IN_MAYA:
            return True
        if not mc.file(q=True, mf=True):
            return True

        box = QtWidgets.QMessageBox
        result = box.warning(
            self,
            "Warning: Scene Not Saved",
            "Save changes?",
            box.Save | box.Discard | box.Cancel,
            box.Cancel,
        )

        if result == box.Save:
            mc.file(s=True, f=True, type="mayaAscii")
            return True
        return result == box.Discard

    def _save_clicked(self):
        if not self._require_maya("Save"):
            return
        cwd = self.file_widget.path
        if not cwd:
            self._info("Save", "Select a step first.")
            return
        file = "{p}_{a}_{v}_{s}_{u}_{pt}.v{mv:03d}_{sv:02d}.ma".format(
            p=self.project_widget.get_selected(),
            a=self.asset_widget.get_selected(),
            v=self.variant_le.text(),
            s=self.step_widget.get_selected(),
            u=self.user_le.text(),
            pt=self.task_le.text(),
            mv=int(self.main_ver_sb.value()),
            sv=int(self.sub_ver_sb.value()),
        )

        if self.save_warning():
            scene_path = cwd / file
            mc.file(rn=str(scene_path))
            mc.file(s=True, f=True, type="mayaAscii")
            self.file_widget.pop_files()

    def _open_scene(self, scene_path):
        if not IN_MAYA:
            # Standalone: hand the scene to the OS, which opens it in the associated Maya.
            open_folder(Path(scene_path))
            return
        if self.save_warning():
            mc.file(str(scene_path), o=True, f=True)
