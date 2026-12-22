"""Apply a fixed Hyprland wallpaper without changing compositor configuration.

The image is pushed through hyprpaper's IPC. hyprpaper is not autostarted by the
Hyprland config (waywallen used to own the desktop), so when its socket is missing
we spawn it detached with an empty Jugoo-owned config and wait for the socket.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

_SOCKET_WAIT_S = 2.5


def _hyprpaper_socket() -> Path | None:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if not runtime or not signature:
        return None
    return Path(runtime) / "hypr" / signature / ".hyprpaper.sock"


def _hyprpaper_running() -> bool:
    try:
        return subprocess.run(
            ["pgrep", "-x", "hyprpaper"], capture_output=True, timeout=2,
        ).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def _empty_config() -> Path:
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "jugoo"
    cache.mkdir(parents=True, exist_ok=True)
    config = cache / "hyprpaper.conf"
    # splash = false: hyprpaper no dibuja las frases de Hyprland sobre el fondo.
    content = "# Generado por Jugoo: el fondo se fija por IPC.\nsplash = false\n"
    if not config.exists() or config.read_text(encoding="utf-8") != content:
        config.write_text(content, encoding="utf-8")
    return config


def ensure_hyprpaper() -> str | None:
    """Start hyprpaper when needed. Returns an error message, or None when ready."""
    socket = _hyprpaper_socket()
    if _hyprpaper_running() and (socket is None or socket.exists()):
        return None
    if shutil.which("hyprpaper") is None:
        return "hyprpaper no está instalado (pacman -S hyprpaper)."
    if not _hyprpaper_running():
        try:
            subprocess.Popen(
                ["hyprpaper", "-c", str(_empty_config())],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as error:
            return f"No se pudo iniciar hyprpaper: {error}"
    deadline = time.monotonic() + _SOCKET_WAIT_S
    while time.monotonic() < deadline:
        if socket is None or socket.exists():
            time.sleep(0.15)  # socket file appears just before it accepts
            return None
        time.sleep(0.1)
    return "hyprpaper no respondió a tiempo."


def _hyprpaper_pid() -> int:
    try:
        done = subprocess.run(
            ["pgrep", "-o", "-x", "-u", str(os.getuid()), "hyprpaper"],
            capture_output=True, text=True, timeout=2,
        )
        return int(done.stdout.split()[0])
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return 0


def _state_file() -> Path:
    return Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "jugoo" / "fondo.json"


def _wanted_state(image: Path, monitors: list[str]) -> dict[str, object]:
    return {"pid": _hyprpaper_pid(), "image": str(image),
            "mtime": image.stat().st_mtime_ns, "monitors": sorted(monitors)}


def _already_applied(image: Path, monitors: list[str]) -> bool:
    """The live hyprpaper already shows this image on these monitors."""
    wanted = _wanted_state(image, monitors)
    try:
        return bool(wanted["pid"]) and json.loads(_state_file().read_text(encoding="utf-8")) == wanted
    except (OSError, ValueError):
        return False


def _remember(image: Path, monitors: list[str]) -> None:
    try:
        _state_file().parent.mkdir(parents=True, exist_ok=True)
        _state_file().write_text(json.dumps(_wanted_state(image, monitors)), encoding="utf-8")
    except OSError:
        pass


def _stop_hyprpaper() -> None:
    """hyprpaper 0.8.4 crashes when a monitor that has a wallpaper gets another."""
    for sig in ("-TERM", "-KILL"):
        if not _hyprpaper_pid():
            break
        subprocess.run(["pkill", sig, "-x", "-u", str(os.getuid()), "hyprpaper"], timeout=2)
        deadline = time.monotonic() + 1.5
        while _hyprpaper_pid() and time.monotonic() < deadline:
            time.sleep(0.05)
    socket = _hyprpaper_socket()
    if socket is not None:
        socket.unlink(missing_ok=True)


def apply_desktop_wallpaper(path: str) -> dict[str, object]:
    """Set the image on each active monitor through the hyprpaper daemon."""
    if not path.strip():
        return {"ok": False, "error": "Elige una imagen primero."}
    image = Path(path.strip()).expanduser().resolve()
    if not image.is_file():
        return {"ok": False, "error": "No se encuentra el archivo de imagen."}
    try:
        monitors = subprocess.run(
            ["hyprctl", "-j", "monitors"], capture_output=True, text=True, timeout=3, check=True,
        )
        names = [item.get("name", "") for item in json.loads(monitors.stdout) if item.get("name")]
        if not names:
            return {"ok": False, "error": "Hyprland no reportó monitores activos."}
        if _already_applied(image, names):
            return {"ok": True, "path": str(image)}
        _stop_hyprpaper()
        error = ensure_hyprpaper()
        if error:
            return {"ok": False, "error": error}
        for monitor in names:
            result = subprocess.run(
                # timeout(1): if Jugoo restarts meanwhile, hyprctl must not stay
                # spinning at 100 % CPU waiting for a dead hyprpaper.
                ["timeout", "5", "hyprctl", "hyprpaper", "wallpaper", f"{monitor},{image}"],
                capture_output=True, text=True, timeout=7,
            )
            output = (result.stdout + result.stderr).strip()
            # hyprctl may print "error: …" with exit code 0 on some versions.
            if result.returncode or output.lower().startswith("error"):
                return {"ok": False, "error": output or "hyprpaper rechazó la imagen."}
        _remember(image, names)
        return {"ok": True, "path": str(image)}
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        return {"ok": False, "error": f"No se pudo aplicar el fondo: {error}"}
