"""A failed Wi-Fi switch goes back to the network that was working."""

from __future__ import annotations

from types import SimpleNamespace

from shell.eventbus import EventBus
from shell.servicios.red import network
from shell.servicios.red.network import NetworkService

UP_HOME = ["--wait", "30", "connection", "up", "id", "Home", "ifname", "wlan0"]


def _switch(monkeypatch, *, hotspot: bool = False):
    """Start a switch Home -> Cafe; return the service, the nmcli chains and the panel's view."""
    service = NetworkService(EventBus())
    wifi = SimpleNamespace(interface="wlan0", connection_name="Home", connected=True)
    service._snapshot = SimpleNamespace(wifi=wifi, hotspot=SimpleNamespace(active=hotspot))
    shown: list[tuple[str, str]] = []
    service._schedule_refresh = lambda *_args: None
    service._schedule_connectivity_followup = lambda *, trigger: None
    service._saved_wifi_profiles = lambda: {}
    service._refresh_snapshot = lambda **_kwargs: shown.append(
        (service._wifi_connection_target, service._wifi_connection_error)
    )
    chains: list[tuple[list[list[str]], object]] = []
    monkeypatch.setattr(
        network,
        "run_nmcli_chain",
        lambda commands, on_done, ignore_failures=0: chains.append((commands, on_done)),
    )
    service.connect_wifi("/ap/1", "clave-mala", "Cafe")
    # A refresh while Home is still up clears the target before nmcli ends.
    service._wifi_connection_target = ""
    return service, chains, shown


def test_failed_switch_restores_previous_network(monkeypatch) -> None:
    service, chains, shown = _switch(monkeypatch)
    chains[0][1](False, "", "Error: Secrets were required")
    assert chains[1][0][-1] == UP_HOME
    assert shown[0][0] == "Cafe" and "contraseña" in shown[0][1]
    assert service._wifi_connection_target == ""
    assert "Cafe" in service._wifi_connection_error


def test_successful_switch_restores_nothing(monkeypatch) -> None:
    _service, chains, _shown = _switch(monkeypatch)
    chains[0][1](True, "", "")
    assert len(chains) == 1


def test_user_disconnect_is_not_undone(monkeypatch) -> None:
    service, chains, _shown = _switch(monkeypatch)
    service.disconnect_wifi()
    chains[0][1](False, "", "")
    assert [chain[0][0][:2] for chain in chains[1:]] == [["device", "disconnect"]]


def test_failed_switch_never_restores_the_hotspot(monkeypatch) -> None:
    _service, chains, _shown = _switch(monkeypatch, hotspot=True)
    chains[0][1](False, "", "")
    assert chains[1][0] == [["device", "set", "wlan0", "autoconnect", "yes"]]
