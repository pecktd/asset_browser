"""Entry points for the asset browser.

Inside Maya:
    from asset_browser import launcher
    launcher.launch_ui()

Standalone (Windows), from ``C:/dev`` or with ``C:/dev`` on PYTHONPATH:
    python -m asset_browser
"""

import sys

from qtpy import QtWidgets

from asset_browser import asset_browser
from asset_browser.host import IN_MAYA, maya_main_window_ptr

_window = None  # keep a reference so the window isn't garbage collected


def _close_existing():
    app = QtWidgets.QApplication.instance()
    if not app:
        return
    for widget in app.topLevelWidgets():
        if widget.objectName() == "AssetBrowser":
            widget.close()
            widget.deleteLater()


def _maya_main_window() -> QtWidgets.QWidget:
    try:
        from shiboken6 import wrapInstance
    except ImportError:
        from shiboken2 import wrapInstance
    return wrapInstance(int(maya_main_window_ptr()), QtWidgets.QWidget)


def launch_ui():
    """Show the browser. Parents to Maya's main window inside Maya, otherwise runs standalone.

    Standalone, this starts (and blocks on) the Qt event loop if one isn't already running.
    """
    global _window

    if IN_MAYA:
        _close_existing()
        _window = asset_browser.AssetBrowser(parent=_maya_main_window())
        _window.show()
        return _window

    app = QtWidgets.QApplication.instance()
    owns_app = app is None
    if owns_app:
        app = QtWidgets.QApplication(sys.argv)

    _close_existing()
    _window = asset_browser.AssetBrowser()
    _window.show()

    if owns_app:
        sys.exit(app.exec_())
    return _window
