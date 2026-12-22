"""Desktop wallpaper through hyprpaper: never re-apply the same image.

hyprpaper 0.8.4 crashes when a monitor that already has a wallpaper gets
another one, and Jugoo applied it on every restart.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import shell.servicios.escritorio.wallpaper as wallpaper


class _Hyprctl:
    """Fake subprocess.run: answers `hyprctl -j monitors`, records the rest."""

    def __init__(self, monitors: list[str]) -> None:
        self.monitors = monitors
        self.calls: list[list[str]] = []

    def __call__(self, args, **_kwargs):
        self.calls.append(list(args))
        stdout = json.dumps([{"name": name} for name in self.monitors]) if "monitors" in args else "ok"
        return subprocess.CompletedProcess(args, 0, stdout=stdout, stderr="")

    def wallpaper_calls(self) -> list[list[str]]:
        return [call for call in self.calls if "wallpaper" in call]


def _setup(monkeypatch, tmp_path: Path, monitors: list[str]):
    image = tmp_path / "fondo.png"
    image.write_bytes(b"png")
    fake = _Hyprctl(monitors)
    stops: list[int] = []
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    monkeypatch.setattr(wallpaper.subprocess, "run", fake)
    monkeypatch.setattr(wallpaper, "_hyprpaper_pid", lambda: 4242)
    monkeypatch.setattr(wallpaper, "ensure_hyprpaper", lambda: None)
    monkeypatch.setattr(wallpaper, "_stop_hyprpaper", lambda: stops.append(1))
    return image, fake, stops


def test_same_image_on_same_monitors_is_not_applied_again(monkeypatch, tmp_path) -> None:
    image, fake, stops = _setup(monkeypatch, tmp_path, ["HDMI-A-1"])

    assert wallpaper.apply_desktop_wallpaper(str(image)) == {"ok": True, "path": str(image)}
    assert len(fake.wallpaper_calls()) == 1
    assert stops == [1]

    assert wallpaper.apply_desktop_wallpaper(str(image))["ok"] is True
    assert len(fake.wallpaper_calls()) == 1
    assert stops == [1]


def test_new_hyprpaper_or_new_monitor_applies_on_a_clean_daemon(monkeypatch, tmp_path) -> None:
    image, fake, stops = _setup(monkeypatch, tmp_path, ["HDMI-A-1"])
    wallpaper.apply_desktop_wallpaper(str(image))

    monkeypatch.setattr(wallpaper, "_hyprpaper_pid", lambda: 5151)
    wallpaper.apply_desktop_wallpaper(str(image))
    assert len(fake.wallpaper_calls()) == 2

    fake.monitors = ["HDMI-A-1", "eDP-1"]
    wallpaper.apply_desktop_wallpaper(str(image))
    assert len(fake.wallpaper_calls()) == 4
    assert stops == [1, 1, 1]


def test_hyprctl_wallpaper_is_bounded_by_timeout(monkeypatch, tmp_path) -> None:
    image, fake, _stops = _setup(monkeypatch, tmp_path, ["HDMI-A-1"])
    wallpaper.apply_desktop_wallpaper(str(image))
    assert fake.wallpaper_calls()[0][:2] == ["timeout", "5"]


def test_no_hyprpaper_running_is_never_already_applied(monkeypatch, tmp_path) -> None:
    image, _fake, _stops = _setup(monkeypatch, tmp_path, ["HDMI-A-1"])
    wallpaper.apply_desktop_wallpaper(str(image))
    monkeypatch.setattr(wallpaper, "_hyprpaper_pid", lambda: 0)
    assert wallpaper._already_applied(image, ["HDMI-A-1"]) is False
