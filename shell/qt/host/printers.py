"""Configuración → Impresoras for the Qt settings: CUPS state and actions.

Every CUPS call can take seconds and a bridge request gives up after 5 s, so nothing slow runs on
the request: ``run`` answers at once with the last known state and a
``printers.changed`` broadcast brings the result.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Callable

from ..bridge.protocol import PRINTER_ACTIONS, Message
_NEEDS_NAME = frozenset({"default", "enable", "disable", "clear"})


def _load_service():
    from ...servicios import impresoras

    return impresoras


def _start_thread(target: Callable[[], None]) -> None:
    threading.Thread(target=target, name="jugoo-impresoras", daemon=True).start()


class QtPrintersPanel:
    def __init__(
        self,
        host: Any,
        *,
        service: Any = None,
        start_thread: Callable[[Callable[[], None]], None] = _start_thread,
    ) -> None:
        self._host = host
        self._service = service
        self._start_thread = start_thread
        self._busy = False
        self._loaded = False
        self._catalog_checked = False
        self._printers: list[dict[str, Any]] = []
        self._default = ""
        self._ok = True
        self._message = ""

    # —— state ——
    def state(self) -> dict[str, Any]:
        message = self._message
        if self._busy:
            message = "Consultando CUPS…" if not self._loaded else "Aplicando…"
        return {
            "loaded": self._loaded,
            "busy": self._busy,
            "ok": self._ok,
            "message": message,
            "default": self._default,
            "printers": list(self._printers),
        }

    def run(self, kind: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        """Start ``kind`` off the main thread; ``printers.changed`` brings the result."""
        payload = payload or {}
        if kind not in PRINTER_ACTIONS:
            return self.state()
        if self._busy:
            return self.state()
        if kind == "status" and self._loaded:
            return self.state()
        name = str(payload.get("name") or "").strip()
        if kind in _NEEDS_NAME and not name:
            self._ok, self._message = False, "Falta el nombre de la impresora."
            return self.state()
        options = {
            "name": name,
            "path": str(payload.get("path") or "").strip(),
            "include_local": bool(payload.get("include_local")),
        }
        self._busy = True

        def work() -> None:
            result = self._work(kind, options)
            self._host._dispatch_main(lambda: self._finish(result))

        self._start_thread(work)
        return self.state()

    # —— worker thread ——
    def _work(self, kind: str, options: dict[str, Any]) -> dict[str, Any]:
        service = self._service or _load_service()
        ok, message = True, ""
        try:
            if kind in {"status", "refresh"}:
                if not self._catalog_checked:
                    self._catalog_checked = True
                    message = _auto_catalog_message(service)
            elif kind == "default":
                service.set_default_printer(options["name"])
                message = f"«{options['name']}» es ahora la impresora predeterminada."
            elif kind in {"enable", "disable"}:
                service.set_printer_enabled(options["name"], kind == "enable")
                state = "activada" if kind == "enable" else "desactivada"
                message = f"Impresora «{options['name']}» {state}."
            elif kind == "clear":
                service.cancel_jobs(options["name"])
                message = f"Cola de «{options['name']}» vaciada."
            elif kind == "manager":
                service.launch_printer_manager()
                message = "Se abrió el gestor de impresoras del sistema."
            elif kind == "web":
                service.launch_cups_web()
                message = "Se abrió la interfaz web de CUPS."
            elif kind in {"apply_catalog", "import_catalog"}:
                chosen = Path(options["path"]).expanduser() if kind == "import_catalog" and options["path"] else None
                target = service.resolve_catalog_path(chosen)
                message = _import_message(target, service.import_share_catalog(target, force=True))
            elif kind == "publish":
                message = _publish(service, options["include_local"])
            elif kind == "share_local":
                service.enable_lan_sharing()
                message = (
                    "Compartido CUPS activado para impresoras locales. "
                    "Marca «Incluir locales» y pulsa «Compartir con otros PCs»."
                )
        except service.PrintersError as error:
            ok, message = False, str(error)
        except Exception as error:  # noqa: BLE001 - a CUPS hiccup must not kill the host
            ok, message = False, f"No se pudo completar: {error}"

        snapshot = service.list_printers()
        printers = [_printer_payload(service, item) for item in snapshot.printers]
        if snapshot.error and ok:
            ok, message = False, snapshot.error
        if ok and not message:
            message = _summary(service, snapshot)
        return {
            "ok": ok,
            "message": message,
            "printers": printers,
            "default": snapshot.default_name or "",
        }

    # —— main thread ——
    def _finish(self, result: dict[str, Any]) -> bool:
        self._busy = False
        self._loaded = True
        self._ok = bool(result["ok"])
        self._message = str(result["message"])
        self._printers = list(result["printers"])
        self._default = str(result["default"])
        print(f"Jugoo impresoras: {self._message}", flush=True)
        self._host._server.broadcast(Message(op="printers.changed", payload=self.state()))
        return False


def _printer_payload(service: Any, printer: Any) -> dict[str, Any]:
    uri = printer.device_uri or ""
    network = bool(uri) and service.is_directly_shareable_uri(uri)
    # lpstat says "está inactiva.  activada desde …": one space, capital first letter.
    state = " ".join(str(printer.state_text or "").split())
    parts = [state[:1].upper() + state[1:]]
    if not printer.accepting:
        parts.append("No acepta trabajos")
    if network:
        parts.append("Red (se puede compartir)")
    elif uri:
        parts.append("Local (comparte en LAN para exportarla)")
    return {
        "name": printer.name,
        "enabled": bool(printer.enabled),
        "accepting": bool(printer.accepting),
        "is_default": bool(printer.is_default),
        "network": network,
        "uri": uri,
        "detail": " · ".join(part for part in parts if part),
    }


def _summary(service: Any, snapshot: Any) -> str:
    if not snapshot.printers:
        return "No hay impresoras configuradas. Usa «Abrir gestor» para añadir una."
    network = sum(1 for item in snapshot.printers if service.is_directly_shareable_uri(item.device_uri))
    default = snapshot.default_name or "ninguna"
    return f"{len(snapshot.printers)} impresora(s), {network} de red. Predeterminada: {default}."


def _auto_catalog_message(service: Any) -> str:
    """Create the AidyCOS shared printers this PC is missing, like the GTK page did."""
    result = service.ensure_shared_printers()
    if result is None or not (result.added or result.updated):
        return ""
    parts = []
    if result.added:
        parts.append("añadidas " + ", ".join(result.added))
    if result.updated:
        # A queue that changes address must never go unnoticed.
        parts.append("actualizadas " + ", ".join(result.updated))
    return "Catálogo AidyCOS aplicado: " + "; ".join(parts) + "."


def _import_message(target: Path, result: Any) -> str:
    parts = [f"Catálogo: {target}"]
    if result.added:
        parts.append("Añadidas: " + ", ".join(result.added))
    if result.updated:
        parts.append("Actualizadas: " + ", ".join(result.updated))
    if result.skipped:
        parts.append("Ya listas: " + ", ".join(result.skipped))
    if result.protected:
        parts.append("De este equipo, sin cambios: " + ", ".join(result.protected))
    if result.default_set:
        parts.append(f"Predeterminada: {result.default_set}")
    if not (result.added or result.updated or result.skipped or result.protected):
        parts.append("No se aplicó ninguna impresora.")
    return "\n".join(parts)


def _publish(service: Any, include_local: bool) -> str:
    entries = service.shareable_entries(include_local_via_cups=include_local)
    if not entries:
        raise service.PrintersError(
            "No hay impresoras para compartir. Si solo ves USB o direcciones fe80::, "
            "pulsa «Compartir locales en LAN» y marca «Incluir locales»."
        )
    written = service.publish_share_catalog(include_local_via_cups=include_local)
    names = ", ".join(item.name for item in entries)
    paths = "\n".join(str(path) for path in written)
    return (
        f"Compartidas ({len(entries)}): {names}\n"
        "Los otros PCs AidyCOS las reciben al actualizar, o con «Aplicar catálogo». "
        f"Archivos:\n{paths}"
    )
