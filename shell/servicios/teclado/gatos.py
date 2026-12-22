"""Gatos del teclado: cada carpeta de ``assets/cat/keyboard/`` es un gato.

Una carpeta cuenta como gato si tiene el sprite de reposo; añadir uno es solo
meter su carpeta aquí (tal cual sale del zip). El nombre que se muestra sale
del de la carpeta, sin el sufijo ``_svg`` (``demonio_negro_svg`` -> «Demonio negro»).

Una carpeta con ``mascota.json`` es una mascota con estados (ver ``mascota``):
sale en el mismo selector, con el nombre de su manifiesto.
"""

from __future__ import annotations

from pathlib import Path

from ...identity import assets_dir
from .mascota import cargar_mascota, es_mascota

STANDY = "keyboard_standy.svg"
FRAMES = ("keyboard_frame1.svg", "keyboard_frame2.svg")


def cats_root() -> Path:
    return assets_dir() / "cat" / "keyboard"


def available_cats() -> tuple[str, ...]:
    try:
        return tuple(sorted(
            p.name for p in cats_root().iterdir() if (p / STANDY).is_file() or es_mascota(p)
        ))
    except OSError:
        return ()


def cat_dir(name: object) -> Path:
    """Carpeta del gato pedido; si no existe, la del primero que haya."""
    cats = available_cats()
    chosen = str(name or "")
    if chosen not in cats:
        chosen = cats[0] if cats else chosen
    return cats_root() / chosen


def cat_label(name: str) -> str:
    words = name.replace("-", " ").replace("_", " ").split()
    if len(words) > 1 and words[-1].lower() == "svg":
        words.pop()
    return " ".join(words).capitalize()


def _choice_label(name: str) -> str:
    mascota = cargar_mascota(cats_root() / name) if es_mascota(cats_root() / name) else None
    return mascota.nombre if mascota is not None else cat_label(name)


def cat_choices() -> tuple[tuple[str, str], ...]:
    return tuple((name, _choice_label(name)) for name in available_cats())


def standy_uri(name: str) -> str:
    """Sprite de reposo de un gato existente (vista previa en Configuración)."""
    if name not in available_cats():
        return ""
    folder = cats_root() / name
    if not (folder / STANDY).is_file():
        mascota = cargar_mascota(folder)
        return (folder / mascota.reposo).as_uri() if mascota is not None else ""
    return (folder / STANDY).as_uri()
