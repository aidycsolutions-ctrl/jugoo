"""The phone (KDE Connect) and the remote control, in a popup that hangs from the bar."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "3.0")

from gi.repository import Gtk

from ...config import (
    CONTROL_CENTER_POPUP_MAX_HEIGHT,
    CONTROL_CENTER_POPUP_OFFSET,
    CONTROL_CENTER_POPUP_WIDTH,
)
from ...gtk_windows import (
    configure_interactive_popup,
    configure_toplevel,
    position_popup_below_anchor,
    publish_popup_spawn,
    register_shell_popup,
    schedule_popup_position,
)
from ...identity import TITLE_PHONE_PANEL
from ...popup_handle import hide_popup, pointer_inside_widget, present_popup
from ...servicios.movil.kdeconnect import PhoneService
from ...servicios.movil.remoto.servidor import RemoteControlService
from ...ui.starfield import install_starfield, resolve_event_bus
from ...window_identity import BarAnchor
from .phone_section import ControlCenterPhoneSection
from .remote_section import ControlCenterRemoteSection


class PhonePanel(Gtk.Window):
    def __init__(self, shell_window: object, phone_service: PhoneService, remote_service: RemoteControlService) -> None:
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._phone_service = phone_service
        self._remote_service = remote_service
        self._anchor_button: BarAnchor | None = None
        self._fixed_popup_top: int | None = None
        self._last_height = 0

        self.set_name("shell-phone-panel")
        register_shell_popup(self, shell_window)
        configure_toplevel(self, title=TITLE_PHONE_PANEL)
        configure_interactive_popup(self)
        self.set_default_size(CONTROL_CENTER_POPUP_WIDTH, -1)
        self.connect("size-allocate", self._on_size_allocate)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer.get_style_context().add_class("control-center-popup-content")
        install_starfield(self, outer, resolve_event_bus(shell_window))

        header = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        header.get_style_context().add_class("control-center-popup-header")
        title = Gtk.Label(label="Teléfono", xalign=0)
        title.get_style_context().add_class("control-center-popup-title")
        header.pack_start(title, False, False, 0)
        outer.pack_start(header, False, False, 0)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_propagate_natural_height(True)
        scrolled.set_max_content_height(CONTROL_CENTER_POPUP_MAX_HEIGHT)
        scrolled.get_style_context().add_class("control-center-popup-scroll")
        outer.pack_start(scrolled, False, False, 0)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        body.get_style_context().add_class("control-center-popup-body")
        scrolled.add(body)
        self._phone_section = ControlCenterPhoneSection(phone_service)
        body.pack_start(self._phone_section, False, False, 0)
        self._remote_section = ControlCenterRemoteSection(remote_service)
        body.pack_start(self._remote_section, False, False, 0)

    def open_for(self, anchor_button: BarAnchor) -> None:
        self._anchor_button = anchor_button
        self._fixed_popup_top = None
        self._last_height = 0
        self._remote_service.refresh_address()
        self.refresh()
        publish_popup_spawn(self, anchor_button, title=TITLE_PHONE_PANEL, offset=CONTROL_CENTER_POPUP_OFFSET)
        present_popup(self)
        schedule_popup_position(self._position_after_show)

    def close_popup(self) -> None:
        self._anchor_button = None
        self._fixed_popup_top = None
        self._last_height = 0
        hide_popup(self)

    def pointer_is_inside(self) -> bool:
        return pointer_inside_widget(self)

    def refresh(self) -> None:
        self._phone_section.refresh(self._phone_service.snapshot)
        self._remote_section.refresh(self._remote_service.snapshot)
        # Height changes are caught by size-allocate; keep the top edge locked.
        if self.get_visible():
            self.queue_resize()

    def _on_size_allocate(self, _widget: Gtk.Widget, allocation: Gtk.Allocation) -> None:
        height = int(allocation.height)
        if height <= 1 or height == self._last_height:
            return
        self._last_height = height
        self._reposition()

    def _reposition(self) -> None:
        if self.get_visible() and self._anchor_button is not None:
            schedule_popup_position(self._position_after_show)

    def _position_after_show(self) -> bool:
        if self._anchor_button is None:
            return False
        top = position_popup_below_anchor(
            self,
            self._anchor_button,
            title=TITLE_PHONE_PANEL,
            offset=CONTROL_CENTER_POPUP_OFFSET,
            fixed_top=self._fixed_popup_top,
        )
        if self._fixed_popup_top is None and top is not None:
            self._fixed_popup_top = top
        return False
