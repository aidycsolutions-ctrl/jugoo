"""The shared catalog must never break a printer plugged into this PC."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from shell.qt.host.printers import _auto_catalog_message
from shell.servicios.impresoras import service

USB = "usb://YICHIP3121/POS-58%20Printer?serial=B120300001"
OWN = service.SharedPrinterEntry("XPRINTER", "ipp://CAJA1.local/printers/XPRINTER", True, "cups-shared")
WIFI = service.SharedPrinterEntry("HP", "ipp://HP64.local:631/ipp/print")


@pytest.fixture
def pc(monkeypatch):
    """A fake PC: returns (needs_apply, result, queues written with lpadmin)."""

    def apply(hostname, queues, entries):
        written: list[tuple[str, str]] = []
        printers = tuple(
            service.PrinterInfo(name=name, enabled=True, accepting=True, is_default=False,
                                state_text="idle", device_uri=uri)
            for name, uri in queues.items()
        )
        catalog = service.ShareCatalog(printers=tuple(entries), source_host="CAJA1.local", exported_at="")
        monkeypatch.setattr(service.socket, "gethostname", lambda: hostname)
        monkeypatch.setattr(service, "list_printers",
                            lambda: service.PrintersSnapshot(printers=printers, default_name=None))
        monkeypatch.setattr(service, "resolve_catalog_path", lambda path=None: "catalog")
        monkeypatch.setattr(service, "load_share_catalog", lambda path=None: catalog)
        monkeypatch.setattr(service, "add_or_update_printer", lambda name, uri: written.append((name, uri)))
        monkeypatch.setattr(service, "set_printer_enabled", lambda *_: None)
        monkeypatch.setattr(service, "set_default_printer", lambda *_: None)
        return service.catalog_needs_apply(), service.import_share_catalog(catalog=catalog), written

    return apply


def test_own_catalog_leaves_the_usb_queue_alone(pc):
    needs, result, written = pc("CAJA1", {"XPRINTER": USB}, [OWN])
    assert not needs
    assert (result.protected, result.default_set, written) == (("XPRINTER",), None, [])


def test_usb_queue_wins_over_another_pc_and_the_rest_still_applies(pc):
    needs, result, written = pc("CAJA2", {"XPRINTER": USB}, [OWN, WIFI])
    assert needs
    assert (result.protected, result.added) == (("XPRINTER",), ("HP",))
    assert written == [("HP", WIFI.device_uri)]


def test_a_pc_without_the_printer_gets_it(pc):
    needs, result, _ = pc("CAJA2", {}, [OWN])
    assert needs and result.added == ("XPRINTER",)


def test_changed_queues_are_announced():
    result = service.ImportResult(added=("HP",), updated=("Tickets",), skipped=())
    message = _auto_catalog_message(SimpleNamespace(ensure_shared_printers=lambda: result))
    assert message == "Catálogo AidyCOS aplicado: añadidas HP; actualizadas Tickets."
