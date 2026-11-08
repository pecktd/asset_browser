@echo off
rem Launch the asset browser standalone (outside Maya).
rem Requires a Python with qtpy + PySide6 (or PySide2): pip install qtpy PySide6
rem Run from the parent folder: inside this folder, asset_browser.py would shadow the package.
cd /d "%~dp0.."
start "" pythonw -m asset_browser %*
