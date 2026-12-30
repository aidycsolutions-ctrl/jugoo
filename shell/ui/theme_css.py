"""AidyCOS: the theme as CSS, for the windows of its own that are still GTK."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, GLib, Gtk

from ..eventbus import EventBus
from .theme import THEME_CHANGED, ThemeManager, _rgb
from .theme_model import Theme

_STYLE = Path(__file__).parents[1] / "style.css"
_RADIUS_PROPERTY = re.compile(r"(border-radius\s*:\s*)([^;]+)(;)")
_PIXEL_VALUE = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)px")


class GtkTheme:
    def __init__(self, event_bus: EventBus, themes: ThemeManager, ui_font: Callable[[], str]) -> None:
        self._themes, self._ui_font = themes, ui_font
        self._provider: Gtk.CssProvider | None = None
        event_bus.subscribe(THEME_CHANGED, self.apply)

    def apply(self, *_args) -> None:
        theme, screen = self._themes.theme, Gdk.Screen.get_default()
        if theme is None or screen is None:
            return
        provider = Gtk.CssProvider()
        try:
            css = compile_gtk_css(theme, _STYLE.read_text(encoding="utf-8"),
                                  ui_font=self._ui_font(), radius=self._themes.corner_radius)
            provider.load_from_data(css.encode("utf-8"))
        except (OSError, UnicodeError, ValueError, GLib.Error) as error:
            print(f"Jugoo theme: GTK style rejected: {error}")
            return
        Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        if self._provider is not None:
            Gtk.StyleContext.remove_provider_for_screen(screen, self._provider)
        self._provider = provider
        Gtk.StyleContext.reset_widgets(screen)


def compile_gtk_css(
    theme: Theme,
    structural_css: str,
    *,
    ui_font: str = "",
    radius: int | None = None,
) -> str:
    """Compile semantic colors and scalable shape values into GTK3 CSS."""
    opacity = theme.effects.opacity
    colors = theme.colors
    definitions = {
        "theme_background": colors.background,
        "theme_surface": colors.surface,
        "theme_surface_alt": colors.surface_alt,
        "theme_surface_hover": colors.surface_hover,
        "theme_surface_active": colors.surface_active,
        "theme_primary": colors.primary,
        "theme_secondary": colors.secondary,
        "theme_accent": colors.accent,
        "theme_text": colors.text,
        "theme_text_muted": colors.text_muted,
        "theme_text_disabled": colors.text_disabled,
        "theme_border": colors.border,
        "theme_border_active": colors.border_active,
        "theme_success": colors.success,
        "theme_warning": colors.warning,
        "theme_error": colors.error,
        "theme_info": colors.info,
        "shell_surface_bg": _rgba(colors.surface, opacity * 0.92),
        "shell_bar_bg": _rgba(colors.background, opacity),
        "shell_bar_border": _rgba(colors.border, 0.72),
        "shell_surface_bg_elevated": _rgba(colors.surface_alt, min(1.0, opacity + 0.02)),
        "shell_surface_bg_panel": _rgba(colors.surface_alt, min(1.0, opacity + 0.04)),
        "shell_text_primary": colors.text,
        "shell_text_secondary": colors.text_muted,
        "shell_text_muted": colors.text_disabled,
        "shell_accent": colors.primary,
        "shell_accent_soft": _rgba(colors.primary, 0.22),
        "shell_secondary": colors.secondary,
        "shell_special": colors.accent,
        "shell_special_soft": _rgba(colors.accent, 0.12),
        "shell_special_active": _rgba(colors.accent, 0.22),
        "shell_border_subtle": _rgba(colors.border, 0.68),
        "shell_border_medium": _rgba(colors.border, 0.84),
        "shell_border_strong": colors.border_active,
        "shell_hover_bg": colors.surface_hover,
        "shell_hover_bg_soft": _rgba(colors.surface_hover, 0.82),
        "shell_hover_bg_faint": _rgba(colors.surface_hover, 0.56),
        "shell_danger": colors.error,
        "shell_success": colors.success,
        "shell_warning": colors.warning,
        "shell_info": colors.info,
        "shell_on_accent": colors.text,
        "shell_backdrop": _rgba(colors.background, 0.72),
        "shell_shadow_soft": _rgba(colors.background, 0.35),
        "shell_shadow": _rgba(colors.background, 0.55),
        "shell_shadow_strong": _rgba(colors.background, 0.78),
        "shell_glass_highlight": _rgba(colors.text, 0.16),
        "shell_temp_cold": colors.info,
        "shell_temp_normal": colors.success,
        "shell_temp_warm": colors.warning,
        "shell_temp_hot": colors.error,
    }
    prelude = [
        f"/* Generated from theme: {theme.key}. Do not define palette values below. */"
    ]
    prelude.extend(
        f"@define-color {name} {value};" for name, value in definitions.items()
    )
    shape_radius = theme.shape.radius if radius is None else radius
    body = _scale_radii(structural_css, shape_radius)
    family = (ui_font or "").strip()
    if family:
        quoted = css_font_family(family)
        body += f"""

/* Runtime UI font (apariencia.ui_font) */
* {{
    font-family: {quoted}, sans-serif;
}}
textview.clipboard-detail-text,
textview.clipboard-detail-text text,
label.volume-osd-bar-text {{
    font-family: monospace;
}}
"""
    return "\n".join(prelude) + "\n\n" + body


def _rgba(color: str, alpha: float) -> str:
    red, green, blue = _rgb(color)
    return f"rgba({red}, {green}, {blue}, {max(0.0, min(1.0, alpha)):.3f})"


def _scale_radii(css: str, radius: int) -> str:
    scale = 0.0 if radius <= 0 else radius / 12.0

    def property_replacement(match: re.Match[str]) -> str:
        value = match.group(2)

        def pixel_replacement(pixel_match: re.Match[str]) -> str:
            original = float(pixel_match.group(1))
            if original >= 100:
                return pixel_match.group(0)
            if radius <= 0 or original == 0:
                return "0px"
            scaled = max(1, round(original * scale))
            return f"{scaled}px"

        return match.group(1) + _PIXEL_VALUE.sub(pixel_replacement, value) + match.group(3)

    return _RADIUS_PROPERTY.sub(property_replacement, css)


def css_font_family(family: str) -> str:
    """Quote a font family for GTK CSS ``font-family``."""
    cleaned = family.strip().replace("\\", "").replace('"', "")
    if not cleaned:
        return "sans-serif"
    return f'"{cleaned}"'
