"""Transparent window and pointer input region of the desktop icons."""

from __future__ import annotations

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, Gtk


def prepare_transparent_toplevel(window: Gtk.Window) -> None:
    """Enable per-pixel alpha on a toplevel. Must run before the window realizes."""
    screen = window.get_screen()
    if screen is None:
        return
    visual = screen.get_rgba_visual()
    if visual is not None:
        window.set_visual(visual)
    window.set_app_paintable(True)
    window.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(0, 0, 0, 0))


def apply_input_region(widget: Gtk.Widget, region: cairo.Region) -> None:
    gdk_window = widget.get_window()
    if gdk_window is None:
        return
    gdk_window.input_shape_combine_region(region, 0, 0)
