"""Locate the KDE QML layer-shell module, including the local vendor fallback."""
from __future__ import annotations

import ctypes
import os
import re
import shutil
from pathlib import Path

from ...identity import project_root

_libraries = []
# QML import root where org/kde/layershell was found (None: local vendor copy).
_found_root: Path | None = None


def _system_qml_roots() -> list[Path]:
    roots: list[Path] = []
    try:
        from PyQt6.QtCore import QLibraryInfo

        roots.append(Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.QmlImportsPath)))
    except Exception:  # noqa: BLE001 - fall back to well-known distro layouts
        pass
    # Arch/CachyOS, Fedora (lib64) and Debian/Ubuntu (multiarch triplet).
    roots += [Path("/usr/lib/qt6/qml"), Path("/usr/lib64/qt6/qml")]
    roots += sorted(Path("/usr/lib").glob("*-linux-gnu*/qt6/qml"))
    return roots


def configure_layer_shell(engine):
    for root in _system_qml_roots():
        if (root / "org/kde/layershell/qmldir").is_file():
            global _found_root
            _found_root = root
            engine.addImportPath(str(root))
            return True
    local_lib = project_root() / ".vendor/layer-shell-qt/usr/lib"
    library = local_lib / "libLayerShellQtInterface.so.6"
    if library.is_file():
        # Preload its SONAME so the QML plugin can resolve the local library
        # without changing the loader paths of unrelated Qt plugins.
        _libraries.append(ctypes.CDLL(str(library), mode=ctypes.RTLD_GLOBAL))
        engine.addImportPath(str(local_lib / "qt6/qml"))
        return True
    return False


# LayerShell.Window properties added after LayerShellQt 6.3 (Debian 13).
COMPAT_PROPERTIES = ("screen", "activateOnShow", "wantsToBeOnActiveScreen")


def missing_layer_shell_properties(root: Path | None = None) -> set[str]:
    """Window properties the installed QML layer-shell module does not declare."""
    root = root if root is not None else _found_root
    if root is None:
        return set()
    module = root / "org/kde/layershell"
    text = "".join(path.read_text(encoding="utf-8", errors="replace") for path in module.glob("*.qmltypes"))
    if not text:
        # Without type info only very old builds are expected: assume none.
        return set(COMPAT_PROPERTIES)
    return {name for name in COMPAT_PROPERTIES if f'name: "{name}"' not in text}


_PROPERTY_LINE = re.compile(r"^[ \t]*LayerShell\.Window\.(\w+)[ \t]*:.*\n?", re.MULTILINE)


def strip_layer_shell_properties(text: str, missing: set[str]) -> str:
    return _PROPERTY_LINE.sub(lambda match: "" if match.group(1) in missing else match.group(0), text)


def compat_qml_root(qml_root: Path, missing: set[str] | None = None) -> Path:
    """QML tree to load: the original, or a copy without unsupported properties.

    Older LayerShellQt (6.3 in Debian 13) refuses to load a whole window when
    one LayerShell.Window property is unknown. Instead of patching every QML
    file in git (and colliding with every Jugoo prime change), the runtime
    loads a copy with those lines removed; the compositor then picks the screen.
    """
    missing = missing_layer_shell_properties() if missing is None else missing
    if not missing:
        return qml_root
    cache = Path(os.environ.get("XDG_RUNTIME_DIR") or Path.home() / ".cache") / "jugoo" / "qml-layershell-compat"
    shutil.rmtree(cache, ignore_errors=True)
    shutil.copytree(qml_root, cache, ignore=shutil.ignore_patterns("__pycache__", "*.aidycos-backup"))
    for path in cache.rglob("*.qml"):
        original = path.read_text(encoding="utf-8")
        updated = strip_layer_shell_properties(original, missing)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
    print(f"Jugoo Qt: LayerShellQt sin {', '.join(sorted(missing))}; QML adaptado en {cache}", flush=True)
    return cache

