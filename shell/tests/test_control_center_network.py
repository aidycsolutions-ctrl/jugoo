"""Tests for control center network helpers, panel views, and navigation."""

from __future__ import annotations

from collections import defaultdict


import gi

gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")

from gi.repository import Gio, GLib

from shell.eventbus import EventBus
from shell.models import (
    NetworkConnectivitySnapshot,
    NetworkInterfaceSnapshot,
    WifiAccessPointSnapshot,
    WifiCredentials,
)
from shell.servicios.red.network import (
    NetworkService,
    _decode_ssid,
    _wifi_connection_settings_variant,
    _wifi_settings_with_password,
    compose_network_snapshot,
    merge_access_points_by_ssid,
    nmcli_wifi_error_message,
    parse_nmcli_wifi_credentials,
    read_wireless_radio_state,
    wifi_qr_payload,
    wifi_qr_security,
    wifi_scan_allowed,
)
from shell.window_identity import BarAnchor



def _iface(
    *,
    interface: str,
    device_type: str = "ethernet",
    state: str = "connected",
    device_path: str = "/org/freedesktop/NetworkManager/Devices/2",
) -> NetworkInterfaceSnapshot:
    return NetworkInterfaceSnapshot(
        interface=interface,
        device_type=device_type,
        state=state,
        connection_name="Profile",
        ip_address="192.168.1.9" if state == "connected" else "",
        link_up=state == "connected",
        speed_mbps=100 if device_type == "ethernet" and state == "connected" else None,
        mac_address="00:11:22:33:44:55",
        device_path=device_path,
    )


def test_decode_ssid_from_bytes() -> None:
    assert _decode_ssid([70, 111, 111]) == "Foo"
    assert _decode_ssid(b"Bar") == "Bar"


def test_compose_network_snapshot_includes_wifi_metadata() -> None:
    snapshot = compose_network_snapshot(
        (
            _iface(interface="enp42s0"),
            _iface(
                interface="wlan0",
                device_type="wifi",
                state="disconnected",
                device_path="/org/freedesktop/NetworkManager/Devices/3",
            ),
        ),
        connectivity=NetworkConnectivitySnapshot(level="full"),
        wireless_enabled=True,
        wireless_hardware_enabled=True,
        wifi_access_points=(
            WifiAccessPointSnapshot(
                path="/ap/1",
                ssid="Home",
                strength=80,
                secured=True,
                frequency_mhz=5180,
            ),
        ),
    )
    assert snapshot.wireless_enabled is True
    assert snapshot.wifi is not None
    assert snapshot.wifi.interface == "wlan0"
    assert len(snapshot.wifi_access_points) == 1
    assert snapshot.wifi_access_points[0].ssid == "Home"


def test_wifi_scan_allowed_requires_ready_interface() -> None:
    unavailable = compose_network_snapshot(
        (
            _iface(
                interface="wlan0",
                device_type="wifi",
                state="unavailable",
                device_path="/org/freedesktop/NetworkManager/Devices/3",
            ),
        ),
        connectivity=NetworkConnectivitySnapshot(level="unknown"),
        wireless_enabled=True,
        wireless_hardware_enabled=True,
    )
    ready = compose_network_snapshot(
        (
            _iface(
                interface="wlan0",
                device_type="wifi",
                state="disconnected",
                device_path="/org/freedesktop/NetworkManager/Devices/3",
            ),
        ),
        connectivity=NetworkConnectivitySnapshot(level="unknown"),
        wireless_enabled=True,
        wireless_hardware_enabled=True,
    )
    assert wifi_scan_allowed(unavailable) is False
    assert wifi_scan_allowed(ready) is True


def test_request_wifi_scan_skips_unavailable_interface() -> None:
    service = NetworkService(EventBus())
    service._snapshot = compose_network_snapshot(
        (
            _iface(
                interface="wlan0",
                device_type="wifi",
                state="unavailable",
                device_path="/org/freedesktop/NetworkManager/Devices/3",
            ),
        ),
        connectivity=NetworkConnectivitySnapshot(level="unknown"),
        wireless_enabled=True,
        wireless_hardware_enabled=True,
    )
    service._bus = object()
    assert service._request_wifi_scan_idle() is False


def test_read_wireless_radio_state_from_nm_proxy() -> None:
    nm_proxy = type("NM", (), {})()
    nm_proxy.get_cached_property = lambda name: {
        "WirelessEnabled": GLib.Variant("b", True),
        "WirelessHardwareEnabled": GLib.Variant("b", True),
    }[name]
    enabled, hardware = read_wireless_radio_state(nm_proxy)
    assert enabled is True
    assert hardware is True


def test_set_wireless_enabled_uses_dbus_properties_set() -> None:
    service = NetworkService(EventBus())
    calls: list[tuple] = []

    class Bus:
        def call_sync(
            self,
            _name,
            _path,
            _iface,
            method,
            params,
            reply_type,
            flags,
            timeout,
        ):
            calls.append((method, params.unpack(), reply_type, flags, timeout))
            return None

    service._bus = Bus()
    service._nm_proxy = object()
    assert service._set_wireless_enabled_idle(True) is False
    assert calls[0][0] == "Set"
    assert calls[0][1][1] == "WirelessEnabled"
    assert calls[0][1][2] is True
    assert calls[0][2] is None
    assert calls[0][3] == Gio.DBusCallFlags.NONE


def test_wifi_connection_settings_variant_includes_security() -> None:
    variant = _wifi_connection_settings_variant("Cafe", "secret")
    settings = variant.unpack()
    assert "802-11-wireless-security" in settings
    security = settings["802-11-wireless-security"]
    psk = security["psk"]
    if isinstance(psk, GLib.Variant):
        psk = psk.unpack()
    assert psk == "secret"
    ssid = settings["802-11-wireless"]["ssid"]
    if isinstance(ssid, GLib.Variant):
        ssid = ssid.unpack()
    assert _decode_ssid(ssid) == "Cafe"


def test_wifi_settings_with_password_preserves_profile_and_updates_security() -> None:
    settings = {
        "connection": {
            "id": GLib.Variant("s", "Cafe"),
            "uuid": GLib.Variant("s", "profile-uuid"),
        },
        "802-11-wireless": {
            "ssid": GLib.Variant("ay", b"Cafe"),
            "mode": GLib.Variant("s", "infrastructure"),
        },
    }

    updated = _wifi_settings_with_password(settings, "new-secret")
    unpacked = updated.unpack()

    assert unpacked["connection"]["uuid"] == "profile-uuid"
    assert _decode_ssid(unpacked["802-11-wireless"]["ssid"]) == "Cafe"
    security = unpacked["802-11-wireless-security"]
    assert security["key-mgmt"] == "wpa-psk"
    assert security["psk"] == "new-secret"


def test_parse_nmcli_wifi_credentials() -> None:
    credentials = parse_nmcli_wifi_credentials("Cafe: 2\nwpa-psk\nno\npa:ss\\word\n")
    assert credentials == WifiCredentials(
        ssid="Cafe: 2",
        password="pa:ss\\word",
        security="WPA",
        hidden=False,
    )
    assert parse_nmcli_wifi_credentials("") is None


def test_nmcli_wifi_error_message_detects_bad_password() -> None:
    message = nmcli_wifi_error_message(
        "Home",
        "Error: Connection activation failed: Secrets were required, but not provided.\n",
    )
    assert "contraseña" in message
    assert nmcli_wifi_error_message("Home", "Error: No network with SSID 'Home' found.\n") == (
        "No se pudo conectar a Home: No network with SSID 'Home' found."
    )


def test_connect_wifi_uses_saved_profile_or_recreates_with_password() -> None:
    import shell.servicios.red.network as network

    calls: list[tuple[list[list[str]], int]] = []
    original = network.run_nmcli_chain
    network.run_nmcli_chain = lambda commands, _done, ignore_failures=0: calls.append(
        (commands, ignore_failures),
    )
    try:
        service = NetworkService(EventBus())
        service._snapshot = compose_network_snapshot(
            (_iface(interface="wlo1", device_type="wifi", state="disconnected"),),
            connectivity=NetworkConnectivitySnapshot(level="none"),
            wireless_enabled=True,
        )
        service._saved_wifi_profiles = lambda: {"Home": ("uuid-1",)}

        service.connect_wifi("/ap/1", "", "Home")
        service.connect_wifi("/ap/1", "secret123", "Home")
        service.connect_wifi("/ap/2", "", "Cafe")
    finally:
        network.run_nmcli_chain = original

    assert calls[0][0] == [["--wait", "30", "connection", "up", "uuid", "uuid-1", "ifname", "wlo1"]]
    assert calls[1][0] == [
        ["connection", "delete", "uuid", "uuid-1"],
        ["--wait", "30", "device", "wifi", "connect", "Home", "ifname", "wlo1", "password", "secret123"],
    ]
    assert calls[1][1] == 1
    assert calls[2][0] == [["--wait", "30", "device", "wifi", "connect", "Cafe", "ifname", "wlo1"]]


def test_merge_access_points_dedupes_ssid_and_marks_saved() -> None:
    points = merge_access_points_by_ssid(
        [
            WifiAccessPointSnapshot("/ap/1", "Home", 40, True, 2412),
            WifiAccessPointSnapshot("/ap/2", "Home", 70, True, 5180),
            WifiAccessPointSnapshot("/ap/3", "Cafe", 90, False, 2412),
            WifiAccessPointSnapshot("/ap/4", "Office", 20, True, 2412, active=True),
        ],
        saved_ssids={"Home", "Office"},
    )
    assert [point.ssid for point in points] == ["Office", "Home", "Cafe"]
    assert points[1].path == "/ap/2"
    assert points[1].saved is True
    assert points[2].saved is False


def test_wifi_qr_payload_escapes_special_characters() -> None:
    payload = wifi_qr_payload(
        WifiCredentials(ssid='My;Net', password='p:a"ss\\', security="WPA"),
    )
    assert payload == 'WIFI:T:WPA;S:My\\;Net;P:p\\:a\\"ss\\\\;;'
    assert wifi_qr_payload(WifiCredentials(ssid="Open", security="nopass")) == (
        "WIFI:T:nopass;S:Open;;"
    )
    assert wifi_qr_security("sae") == "SAE"
    assert wifi_qr_security("wpa-psk") == "WPA"
    assert wifi_qr_security("") == "nopass"


def test_the_phone_panel_opens_closes_and_refreshes() -> None:
    from types import SimpleNamespace
    from unittest.mock import Mock, patch

    from shell.controllers import control_center
    from shell.servicios.movil.kdeconnect import PHONE_CHANGED

    bus = EventBus()
    qt = SimpleNamespace(current_view="network", is_visible=True, hide=Mock(), toggle=Mock())
    panel = Mock(**{"get_visible.return_value": False})
    with patch.object(control_center, "PhonePanel", return_value=panel), patch.object(control_center, "PopupOutsideDismiss"):
        controller = control_center.ControlCenterController(
            defaultdict(BarAnchor), SimpleNamespace(qt_center=qt), bus, Mock(), Mock())
        bus.emit(PHONE_CHANGED, None)  # not built yet
        controller.toggle_phone_panel()
        qt.hide.assert_called_once()
        panel.open_for.assert_called_once()
        panel.get_visible.return_value = True
        bus.emit(PHONE_CHANGED, None)
        panel.refresh.assert_called_once()
        controller.toggle_phone_panel()
        panel.close_popup.assert_called_once()
        panel.open_for.assert_called_once()
