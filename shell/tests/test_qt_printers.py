"""Configuración → Impresoras: host actions, bridge contract and the QML page."""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from shell.qt.bridge.protocol import BridgeError, Message, encode_message
from shell.qt.host.printers import QtPrintersPanel


class _PrintersError(RuntimeError):
    pass


def _printer(name, *, default=False, enabled=True, uri="usb://Xprinter/POS-58"):
    return SimpleNamespace(name=name, enabled=enabled, accepting=True, is_default=default,
                           state_text="está inactiva.  activada desde hoy", device_uri=uri)


class _Service:
    """Stand-in for shell.servicios.impresoras: records calls, no CUPS."""

    PrintersError = _PrintersError

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.fail: str | None = None
        self.printers = [_printer("HP_WiFi", default=True, uri="ipp://hp.local/ipp/print"), _printer("Tickets")]

    def _record(self, *call):
        self.calls.append(call)
        if self.fail:
            raise _PrintersError(self.fail)

    def list_printers(self):
        default = next((p.name for p in self.printers if p.is_default), None)
        return SimpleNamespace(printers=tuple(self.printers), default_name=default, error=None)

    def is_directly_shareable_uri(self, uri):
        return uri.startswith("ipp://")

    def ensure_shared_printers(self):
        self.calls.append(("ensure",))
        return None

    def set_default_printer(self, name):
        self._record("default", name)

    def set_printer_enabled(self, name, enabled):
        self._record("enabled", name, enabled)

    def cancel_jobs(self, name):
        self._record("cancel", name)

    def launch_printer_manager(self):
        self._record("manager")


def _panel(*, run_now=True):
    pushes: list[Message] = []
    pending: list = []
    host = SimpleNamespace(_dispatch_main=lambda work: work(), _server=SimpleNamespace(broadcast=pushes.append))
    service = _Service()
    start = (lambda work: work()) if run_now else pending.append
    return QtPrintersPanel(host, service=service, start_thread=start), service, pushes, pending


def test_first_status_reads_cups_once_and_checks_the_shared_catalog():
    panel, service, pushes, _ = _panel()

    state = panel.run("status")

    assert state["loaded"] and not state["busy"]
    assert [p["name"] for p in state["printers"]] == ["HP_WiFi", "Tickets"]
    assert state["printers"][0]["network"] and not state["printers"][1]["network"]
    assert state["default"] == "HP_WiFi"
    assert state["printers"][0]["detail"] == "Está inactiva. activada desde hoy · Red (se puede compartir)"
    assert state["message"] == "2 impresora(s), 1 de red. Predeterminada: HP_WiFi."
    assert [push.op for push in pushes] == ["printers.changed"]
    assert service.calls == [("ensure",)]

    panel.run("status")  # already loaded: no new CUPS round trip
    assert len(pushes) == 1


def test_actions_need_a_printer_and_report_what_they_did():
    panel, service, pushes, _ = _panel()

    state = panel.run("default", {"name": ""})
    assert state["ok"] is False and "Falta el nombre" in state["message"]
    assert not pushes

    state = panel.run("default", {"name": "Tickets"})
    assert service.calls[-1] == ("default", "Tickets")
    assert state["ok"] and state["message"] == "«Tickets» es ahora la impresora predeterminada."

    panel.run("disable", {"name": "Tickets"})
    assert service.calls[-1] == ("enabled", "Tickets", False)
    panel.run("clear", {"name": "Tickets"})
    assert service.calls[-1] == ("cancel", "Tickets")


def test_a_cups_error_is_shown_and_the_list_still_refreshes():
    panel, service, pushes, _ = _panel()
    service.fail = "lpoptions: impresora desconocida"

    state = panel.run("default", {"name": "Fantasma"})

    assert state["ok"] is False
    assert state["message"] == "lpoptions: impresora desconocida"
    assert len(state["printers"]) == 2
    assert pushes[-1].payload["ok"] is False


def test_a_running_action_answers_busy_and_starts_nothing_else():
    panel, service, pushes, pending = _panel(run_now=False)

    assert panel.run("manager")["busy"] is True
    assert panel.run("default", {"name": "Tickets"})["busy"] is True
    assert len(pending) == 1 and service.calls == []

    pending.pop()()
    assert service.calls == [("manager",)]
    assert pushes[-1].payload["busy"] is False
    assert pushes[-1].payload["message"] == "Se abrió el gestor de impresoras del sistema."


def test_bridge_accepts_printer_actions_and_rejects_anything_else():
    encode_message(Message(op="printers.action", payload={"kind": "default", "name": "Tickets"}))
    encode_message(Message(op="printers.action", payload={"kind": "publish", "include_local": True}))
    encode_message(Message(op="printers.changed", payload={"printers": []}))
    for bad in ({"kind": "lpadmin"}, {"kind": "default", "name": 3}, {"kind": "publish", "include_local": "sí"}):
        with pytest.raises(BridgeError):
            encode_message(Message(op="printers.action", payload=bad))


def test_settings_menu_lists_impresoras_last():
    from shell.qt.bridge.serialize import serialize_settings_catalog
    from shell.settings.schema import build_settings_catalog

    catalog = build_settings_catalog()
    pages = serialize_settings_catalog(catalog, {item.key: item.default for item in catalog})["categories"]
    assert pages[-1]["id"] == "impresoras"
    assert pages[-1]["title"] == "Impresoras" and pages[-1]["settings"] == []


def _find(item, name):
    if item.objectName() == name:
        return item
    for child in item.childItems():
        found = _find(child, name)
        if found is not None:
            return found
    return None


def test_settings_page_lists_printers_and_sends_the_action():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QUrl
    from PyQt6.QtQml import QQmlApplicationEngine, qmlRegisterSingletonInstance
    from PyQt6.QtTest import QTest

    from shell.qt.runtime.api import CenterApi
    from shell.qt.runtime.icons_provider import ThemeIconProvider
    from shell.tests.qt_support import gui_application

    qml = Path(__file__).parents[1] / "qt/qml"
    app = gui_application()
    registered = CenterApi()
    qmlRegisterSingletonInstance("Jugoo.Center", 1, 0, "CenterApi", registered)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(qml))
    engine.addImageProvider("themeIcon", ThemeIconProvider())
    warnings: list[str] = []
    engine.warnings.connect(lambda rows: warnings.extend(row.toString() for row in rows))

    api = registered
    api._connected = True
    sent: list[tuple[str, dict]] = []
    state = {
        "loaded": True, "busy": False, "ok": True, "default": "HP_WiFi",
        "message": "2 impresora(s), 1 de red. Predeterminada: HP_WiFi.",
        "printers": [
            {"name": "HP_WiFi", "enabled": True, "accepting": True, "is_default": True, "network": True,
             "uri": "ipp://hp.local/ipp/print", "detail": "inactiva · Red (se puede compartir)"},
            {"name": "Tickets", "enabled": False, "accepting": True, "is_default": False, "network": False,
             "uri": "usb://Xprinter/POS-58", "detail": "inactiva · Local"},
        ],
    }

    def fake_request(op, payload):
        sent.append((op, dict(payload)))
        return state if op == "printers.action" else {}

    api._safe_request = fake_request
    engine.loadData(b'''
import QtQuick
import "settings"
Window { width: 760; height: 900; visible: true; color: "#14142a"
    PrintersEditor { objectName: "page"; width: parent.width - 20; x: 10; y: 10 }
}''', QUrl.fromLocalFile(str(qml / "PrintersProbe.qml")))
    assert engine.rootObjects(), warnings
    window = engine.rootObjects()[0]
    QTest.qWait(50)
    try:
        assert sent[0] == ("printers.action", {"kind": "status", "name": "", "path": "", "include_local": False})
        assert _find(window.contentItem(), "printer-HP_WiFi") is not None
        assert _find(window.contentItem(), "default-HP_WiFi").property("visible") is False
        toggle = _find(window.contentItem(), "toggle-Tickets")
        assert toggle.property("text") == "Activar"
        assert _find(window.contentItem(), "printers-status").property("text").startswith("2 impresora(s)")

        toggle.clicked.emit()
        assert sent[-1] == ("printers.action", {"kind": "enable", "name": "Tickets", "path": "", "include_local": False})

        api.printersChanged.emit(json.dumps(state | {"ok": False, "message": "CUPS no responde"}))
        QTest.qWait(20)
        assert _find(window.contentItem(), "printers-status").property("text") == "CUPS no responde"

        shots = os.environ.get("JUGOO_PAGES_SHOTS")
        if shots:
            window.grabWindow().save(f"{shots}/impresoras.png")
        assert not warnings, warnings
    finally:
        window.hide()
        engine.deleteLater()
        app.processEvents()
