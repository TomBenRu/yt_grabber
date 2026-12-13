"""Ermittelt Firefox-Profile, aus denen yt-dlp Cookies lesen kann."""

import configparser
import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class BrowserProfile:
    """Ein Browser-Profil mit Cookie-Datenbank."""

    name: str  # Anzeigename aus profiles.ini (sonst Ordnername)
    path: Path  # Profilordner – wird so an yt-dlp übergeben
    is_default: bool = False  # Standardprofil der Firefox-Installation


def _firefox_roots() -> list[Path]:
    """Ordner, in denen Firefox-Profile liegen (wie in yt-dlp)."""
    if sys.platform in ("win32", "cygwin"):
        candidates = [
            os.path.expandvars(R"%APPDATA%\Mozilla\Firefox\Profiles"),
            os.path.expandvars(
                R"%LOCALAPPDATA%\Packages\Mozilla.Firefox_n80bbvh6b1yt2"
                R"\LocalCache\Roaming\Mozilla\Firefox\Profiles"
            ),
        ]
    elif sys.platform == "darwin":
        candidates = [os.path.expanduser("~/Library/Application Support/Firefox/Profiles")]
    else:
        config_home = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        candidates = [
            os.path.join(config_home, "mozilla/firefox"),
            os.path.expanduser("~/.mozilla/firefox"),
        ]
    return [Path(c) for c in candidates if Path(c).is_dir()]


def _read_profiles_ini(ini_path: Path) -> tuple[dict[Path, str], set[Path]]:
    """Liest Anzeigenamen und Standardprofile aus profiles.ini (Pfad → Name)."""
    names: dict[Path, str] = {}
    defaults: set[Path] = set()
    if not ini_path.is_file():
        return names, defaults

    parser = configparser.ConfigParser(interpolation=None)
    try:
        parser.read(ini_path, encoding="utf-8")
    except configparser.Error:
        return names, defaults

    base = ini_path.parent

    def resolve(raw: str, is_relative: bool) -> Path:
        path = base / raw if is_relative else Path(raw)
        return path.resolve()

    for section in parser.sections():
        entry = parser[section]
        if section.startswith("Profile") and entry.get("Path"):
            is_relative = entry.get("IsRelative", "1") == "1"
            names[resolve(entry["Path"], is_relative)] = entry.get("Name", "")
        elif section.startswith("Install") and entry.get("Default"):
            # Install-Abschnitte enthalten immer relative Pfade
            defaults.add(resolve(entry["Default"], True))

    return names, defaults


def firefox_profiles() -> list[BrowserProfile]:
    """
    Listet alle Firefox-Profile mit Cookie-Datenbank auf.

    Das Standardprofil der Installation steht vorne, danach alphabetisch.
    """
    profiles: dict[Path, BrowserProfile] = {}

    for root in _firefox_roots():
        # profiles.ini liegt im Profil-Ordner selbst (Linux) oder eine Ebene höher
        names, defaults = _read_profiles_ini(root / "profiles.ini")
        if not names:
            names, defaults = _read_profiles_ini(root.parent / "profiles.ini")

        for folder in root.iterdir():
            if not (folder / "cookies.sqlite").is_file():
                continue
            path = folder.resolve()
            profiles[path] = BrowserProfile(
                name=names.get(path) or folder.name,
                path=path,
                is_default=path in defaults,
            )

    return sorted(profiles.values(), key=lambda p: (not p.is_default, p.name.lower()))
