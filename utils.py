import getpass
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from asset_browser.host import IN_MAYA, mc
from asset_browser.models import WorkFile

# Prefs/session live in JSON files so they are shared between Maya and standalone runs.
# Older versions stored them in Maya optionVars; those are migrated on first load in Maya.
_SESSION_OPTION_VAR = "assetBrowserLastSession"
_PREFS_OPTION_VAR = "assetBrowserPrefs"

_CONFIG_DIR = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "asset_browser"
_SESSION_FILE = _CONFIG_DIR / "session.json"
_PREFS_FILE = _CONFIG_DIR / "prefs.json"


def get_maya_scene_path() -> Path | None:
    """Returns the current Maya scene file path, or None when there is none / not in Maya."""
    if not IN_MAYA:
        return None

    scene_path_str = mc.file(q=True, sn=True)
    if not scene_path_str:
        location_list = mc.file(q=True, l=True)
        if location_list:
            scene_path_str = location_list[0]

    return Path(scene_path_str) if scene_path_str else None


def group_files(folder_path: Path) -> dict[str, dict[str, str] | list[str]]:
    """Groups work files in a folder by `variant:task`, then by `ver:sub_ver:user`.

    Files that fail to parse are collected under the "error" key.
    """
    result: dict[str, dict[str, str] | list[str]] = {"error": []}
    files = [f for f in folder_path.iterdir() if f.is_file() and f.suffix in (".ma", ".mb")]

    for file in files:
        work_file = WorkFile.from_file_path(file)

        if not work_file:
            result["error"].append(file.name)
            continue

        var_task = f"{work_file.var}:{work_file.task}"
        ver_user = f"{work_file.ver:03d}:{work_file.sub_ver:02d}:{work_file.user}"

        if var_task not in result:
            result[var_task] = {}

        result[var_task][ver_user] = file.name

    return result


def current_user() -> str:
    """Returns the current OS user, cross-platform."""
    return getpass.getuser()


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _read_json(path: Path, legacy_option_var: str) -> dict:
    """Read a JSON dict from ``path``, migrating from a Maya optionVar if the file is missing."""
    text = None
    if path.is_file():
        text = path.read_text(encoding="utf-8")
    elif IN_MAYA and mc.optionVar(exists=legacy_option_var):
        text = mc.optionVar(q=legacy_option_var)

    if not text:
        return {}
    try:
        data = json.loads(text)
    except (ValueError, TypeError):
        return {}
    return data if isinstance(data, dict) else {}


def save_session_state(state: dict) -> None:
    """Persist the browser's last column selection across sessions."""
    _write_json(_SESSION_FILE, state)


def load_session_state() -> dict:
    """Return the browser's last persisted column selection, or an empty dict."""
    return _read_json(_SESSION_FILE, _SESSION_OPTION_VAR)


def save_prefs(prefs: dict) -> None:
    """Persist the browser's user preferences across sessions."""
    _write_json(_PREFS_FILE, prefs)


def load_prefs() -> dict:
    """Return the browser's persisted user preferences, or an empty dict."""
    return _read_json(_PREFS_FILE, _PREFS_OPTION_VAR)


def copy_folder(src: Path, dst: Path) -> None:
    """Recursively copy the folder ``src`` to a new folder ``dst`` (which must not yet exist)."""
    shutil.copytree(str(src), str(dst))


def open_folder(path: Path) -> None:
    """Open a folder (or file, with its associated app) via the OS, cross-platform."""
    if sys.platform == "win32":
        os.startfile(str(path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])
