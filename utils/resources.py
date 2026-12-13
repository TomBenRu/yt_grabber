"""Pfade zu mitgelieferten Dateien im Ordner resources/."""

import sys
from pathlib import Path


def resource_path(name: str) -> Path:
    """
    Pfad zu einer Datei in resources/ – beim Start mit uv wie in der gebauten exe.

    PyInstaller legt resources/ in den Ordner _internal (sys._MEIPASS).
    """
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base / "resources" / name


def read_resource_text(name: str) -> str:
    """Liest eine Textdatei aus resources/ (UTF-8)."""
    return resource_path(name).read_text(encoding="utf-8")
