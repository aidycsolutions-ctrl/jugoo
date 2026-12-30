"""«Ver contraseña»: la clave del PC la comprueba PAM y la del Wi-Fi la da NetworkManager."""
from types import SimpleNamespace

from gi.repository import GLib

from shell.eventbus import EventBus
from shell.servicios.red import network


def test_saved_password_is_the_one_of_the_connected_network(monkeypatch):
    service = network.NetworkService(EventBus())
    monkeypatch.setattr(service, "_wifi_device_path", lambda: "/wifi")
    monkeypatch.setattr(service, "_device_active_connection", {"/wifi": "/activa"}.get)
    monkeypatch.setattr(service, "_connection_path_for_active", {"/activa": "/perfil"}.get)

    def call_sync(_name, path, _iface, method, args, *_rest):
        assert method == "GetSecrets"
        return GLib.Variant("(a{sa{sv}})", ({args.unpack()[0]: {"psk": GLib.Variant("s", "de " + path)}},))
    service._bus = SimpleNamespace(call_sync=call_sync)
    assert service.wifi_password() == "de /perfil"


def test_pc_password_is_checked_by_pam_helper(monkeypatch):
    runs = []

    def run(command, **options):
        runs.append((command, options["input"]))
        return SimpleNamespace(returncode=0 if options["input"] == b"buena\0" else 7)
    monkeypatch.setattr(network.shutil, "which", lambda *_, **__: "/usr/bin/unix_chkpwd")
    monkeypatch.setattr(network.subprocess, "run", run)
    assert network.pc_password_ok("buena")
    assert not network.pc_password_ok("mala")
    assert all("buena" not in part for part in runs[0][0])  # Nunca en los argumentos: se ven en ps.
    monkeypatch.setattr(network.shutil, "which", lambda *_, **__: None)
    assert not network.pc_password_ok("buena")
