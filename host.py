"""Detects whether the browser is running inside a Maya GUI session or as a standalone app.

Importing ``maya.cmds`` is not enough: IDE stubs (or mayapy) can make it importable outside
a Maya GUI. Only a live Maya main window counts as "in Maya".
"""


def _maya_main_window_ptr():
    try:
        from maya import OpenMayaUI

        return OpenMayaUI.MQtUtil.mainWindow()
    except Exception:
        return None


IN_MAYA: bool = bool(_maya_main_window_ptr())

if IN_MAYA:
    import maya.cmds as mc
else:
    mc = None


def maya_main_window_ptr():
    """Return the Maya main window pointer (only valid when ``IN_MAYA``)."""
    return _maya_main_window_ptr()
