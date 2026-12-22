"""qt-center.log survives a reboot and cannot grow without limit."""

from __future__ import annotations

from pathlib import Path

from shell.qt.host import process


def test_log_lives_in_state_dir_not_in_ram(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "run"))
    assert process.qt_center_log_path() == tmp_path / "state" / "jugoo" / "qt-center.log"


def test_log_defaults_to_local_state(monkeypatch):
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    assert process.qt_center_log_path() == Path.home() / ".local" / "state" / "jugoo" / "qt-center.log"


def test_big_log_moves_to_dot_one_and_starts_again(tmp_path):
    log = tmp_path / "jugoo" / "qt-center.log"
    log.parent.mkdir()
    log.write_text("x" * 100)
    (tmp_path / "jugoo" / "qt-center.log.1").write_text("viejo")
    with process.open_qt_center_log(log, max_bytes=100) as handle:
        handle.write("nuevo\n")
    assert log.read_text() == "nuevo\n"
    assert (tmp_path / "jugoo" / "qt-center.log.1").read_text() == "x" * 100


def test_small_log_keeps_growing(tmp_path):
    log = tmp_path / "qt-center.log"
    log.write_text("uno\n")
    with process.open_qt_center_log(log, max_bytes=100) as handle:
        handle.write("dos\n")
    assert log.read_text() == "uno\ndos\n"
    assert not (tmp_path / "qt-center.log.1").exists()
