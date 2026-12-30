"""AidyCOS: names and places of the windows of its own that are still GTK."""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import gi

gi.require_version("Gdk", "3.0")
gi.require_version("Gtk", "3.0")

from gi.repository import Gdk, GLib, Gtk

from .popup_spawn import publish_absolute_spawn
from .window_identity import (
    BarAnchor,
    _hyprland_classic,
    _popup_move_sources,
    _popup_move_tokens,
    anchor_button_geometry,
    cancel_hyprland_popup_move,
    compute_popup_top_left,
    is_wayland_session,
    monitor_containing_point,
)

_popup_move_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="jugoo-popup-move")


def configure_toplevel(
    window: Gtk.Window,
    *,
    title: str,
    application: Gtk.Application | None = None,
) -> None:
    """Set Hyprland-visible metadata for a shell toplevel."""
    window.set_title(title)
    app = application if application is not None else Gtk.Application.get_default()
    if app is not None:
        window.set_application(app)


def register_shell_popup(window: Gtk.Window, parent: object) -> None:
    """Attach popup windows to the Gtk.Application of the shell."""
    application = parent.get_application()
    if application is not None:
        window.set_application(application)


def configure_interactive_popup(window: Gtk.Window) -> None:
    """GTK defaults for interactive shell popups (may accept keyboard focus)."""
    window.set_decorated(False)
    window.set_resizable(False)
    window.set_skip_taskbar_hint(True)
    window.set_skip_pager_hint(True)
    window.set_accept_focus(True)
    window.set_focus_on_map(True)
    window.set_keep_above(True)
    window.set_type_hint(Gdk.WindowTypeHint.UTILITY)
    window.add_events(
        Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK
    )


def popup_window_size(window: Gtk.Window) -> tuple[int, int]:
    """Best-effort popup size after GTK layout."""
    allocation = window.get_allocation()
    width = int(allocation.width)
    height = int(allocation.height)
    if width <= 1:
        width = int(window.get_preferred_width()[0])
    if height <= 1:
        height = int(window.get_preferred_height()[1])
    return max(width, 1), max(height, 1)


def _place(window: Gtk.Window, anchor: BarAnchor, offset: int, fixed_top: int | None = None) -> tuple[int, int, int, int] | None:
    """x, y, width and height of a popup under its block of the bar."""
    geometry = anchor_button_geometry(anchor)
    if geometry is None:
        return None
    width, height = popup_window_size(window)
    left, top = compute_popup_top_left(
        button_center_x=geometry.center_x,
        button_bottom=geometry.bottom,
        popup_width=width,
        popup_height=height,
        offset=offset,
        fixed_top=fixed_top,
        monitor=monitor_containing_point(geometry.center_x, geometry.bottom),
        floor_top=geometry.bottom,
    )
    return left, top, width, height


def publish_popup_spawn(window: Gtk.Window, anchor: BarAnchor, *, title: str, offset: int) -> None:
    """Tell Hyprland where it goes before it maps."""
    place = _place(window, anchor, offset)
    # Hyprland animates it (present_popup): it must not fade as well.
    window._jugoo_bar_spawn = place and publish_absolute_spawn(
        title=title, x=place[0], y=place[1], width=place[2], height=place[3])


def position_popup_below_anchor(
    window: Gtk.Window, anchor: BarAnchor, *, title: str, offset: int, fixed_top: int | None = None
) -> int | None:
    """Position a popup from anchor geometry and popup size; return the top edge used."""
    place = _place(window, anchor, offset, fixed_top)
    if place is None:
        return None
    window.move(place[0], place[1])
    if is_wayland_session():
        schedule_hyprland_popup_move(title, place[0], place[1])
    return place[1]


def schedule_popup_position(callback: Callable[[], bool | None]) -> None:
    """Run positioning after map and retry once the compositor finishes placement."""

    def run_once() -> bool:
        callback()
        return False

    GLib.idle_add(run_once)
    GLib.timeout_add(50, run_once)
    GLib.timeout_add(150, run_once)


def schedule_hyprland_popup_move(title: str, x: int, y: int) -> None:
    """Move a floating shell popup through Hyprland after map.

    The first dispatch often runs before the client exists. Later repeats of
    the same point are what place the notification group beside its parent.
    """

    cancel_hyprland_popup_move(title)
    token = object()
    _popup_move_tokens[title] = token
    sources: list[int] = []
    _popup_move_sources[title] = sources

    def dispatch() -> None:
        # The single worker preserves ordering. Replaced requests never reach IPC.
        if _popup_move_tokens.get(title) is not token:
            return
        try:
            _hyprland_move_popup(title, x, y)
        except (OSError, subprocess.SubprocessError):
            pass

    def move_once() -> bool:
        _popup_move_executor.submit(dispatch)
        return False

    move_once()
    for delay_ms in (50, 100, 150):
        def retry(delay: int = delay_ms) -> bool:
            move_once()
            if delay == 150:
                _popup_move_sources.pop(title, None)
            return False

        sources.append(GLib.timeout_add(delay_ms, retry))


def _hyprland_move_expression(title: str, x: int, y: int) -> str:
    safe_title = title.replace("\\", "\\\\").replace('"', '\\"')
    return (
        f'hl.dsp.window.move({{ window = "title:^{safe_title}$", '
        f"x = {x}, y = {y}, relative = false }})"
    )


def _hyprland_move_popup(title: str, x: int, y: int) -> None:
    expression = _hyprland_move_expression(title, x, y)
    if _hyprland_classic(expression):
        return
    subprocess.run(
        ["hyprctl", "dispatch", expression],
        check=False,
        capture_output=True,
        text=True,
        timeout=1.0,
    )
