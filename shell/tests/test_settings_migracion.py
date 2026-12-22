"""Ajustes que se fueron: su valor guardado pasa al ajuste que los sustituye."""
import json

from shell.settings.store import SettingsStore


def _store(tmp_path, values):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"version": 1, "values": values}))
    store = SettingsStore(path)
    store.load()
    return store


def test_old_wallpaper_moves_to_the_desktop_wallpaper(tmp_path):
    store = _store(tmp_path, {"escritorio.wallpaper_path": "/fondos/a.jpg", "escritorio.wallpaper_fill": "fit"})
    assert store.get("pantalla.desktop_wallpaper_path") == "/fondos/a.jpg"


def test_new_wallpaper_wins_over_the_old_one(tmp_path):
    store = _store(tmp_path, {"escritorio.wallpaper_path": "/fondos/a.jpg",
                              "pantalla.desktop_wallpaper_path": "/fondos/b.jpg"})
    assert store.get("pantalla.desktop_wallpaper_path") == "/fondos/b.jpg"
