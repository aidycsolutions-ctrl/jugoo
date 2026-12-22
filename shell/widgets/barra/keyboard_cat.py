"""Animated keyboard cat that reacts to typing and clicks and calmly wags on the bar.

It can also swap itself for another cat now and then (by time or by number
of presses); the chosen cat in Settings stays the base one.

Not a ShellModule: sits free on the bar (no capsule), normally to the right of
pinned apps, bottom-aligned with the bar edge.

Typing swaps paw frames on every physical key-down. While idle the cat mostly
rests on the standy pose and only does short, infrequent wag bursts.

A folder with ``mascota.json`` is a pet with states instead (see
``servicios/teclado/mascota.py``): it types, dances while music plays, thinks
while an AI works, greets on the first start of the session, waves goodbye
before shutdown, walks when the workspace changes and is happy when clicked.
"""

from __future__ import annotations

from pathlib import Path
import random

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from ... import config as shell_config
from ...config import KEYBOARD_CAT_VERTICAL_INSET
from ...eventbus import EventBus
from ...servicios.teclado.actividad import (
    KEY_PRESS,
    KEY_RELEASE,
    KEY_RESET,
    KEYBOARD_ACTIVITY,
    KEYBOARD_LISTENER_STATUS,
    is_pointer_button,
)
from ...servicios.teclado.gatos import FRAMES, STANDY, available_cats, cat_dir
from ...servicios.teclado.mascota import (
    CAMINAR,
    CARICIA,
    DESPEDIR,
    ETIQUETAS,
    PENSAR,
    SALUDAR,
    AnimadorMascota,
    Mascota,
    cargar_mascota,
    es_mascota,
)
from ...servicios.teclado.mascota_senales import AvisoApagado, VigiaIA, primer_inicio_de_sesion

MEDIA_CHANGED = "media_changed"
WORKSPACE_CHANGED = "workspace_changed"
# The greeting waits until the bar is up and the configured pet is applied.
_SALUDO_TRAS_MS = 2_000
# Shutdown waits for the goodbye this much longer than the animation itself,
# never more than logind's default InhibitDelayMaxSec (5 s).
_DESPEDIDA_MARGEN_MS = 400
_DESPEDIDA_MAX_MS = 4_500

ROTATION_OFF = "off"
ROTATION_TIME = "time"
ROTATION_PRESSES = "presses"


try:
    from ...controllers.voice_listen import VOICE_LISTEN_STATUS
except ImportError:  # Older Jugoo checkouts without voice listen.
    VOICE_LISTEN_STATUS = "voice_listen_status"

_PROVISIONAL_SIZE = 22
# Safety ceiling only (SVG blow-up guard). Real size tracks the bar height.
_MAX_PIXEL_SIZE = 96
# The paw goes down on press and up on release, so it follows the typing
# rhythm; a tap shorter than this still shows its frame this long.
_MIN_FRAME_MS = 60
# The typing assets include the lowered paw and marks below the bar floor:
# only this fraction of a frame (from the top) sits above it. Each cat gets
# its own value from its file sizes; this is the fallback.
_TYPING_FLOOR = 207 / 299

# Calm idle motion: short wag bursts, long still rests (low CPU).
_DANCE_FRAME_MS = 720
_DANCE_BURST_FRAMES = 3
_DANCE_REST_MS = 9_000
# Wait after the last key-up before the first calm burst.
_DANCE_RESUME_MS = 2_500


def keyboard_cat_assets_dir(name: object = None) -> Path:
    """Folder of the chosen cat (the configured one by default)."""
    return cat_dir(shell_config.KEYBOARD_CAT_STYLE if name is None else name)


def typing_floor(folder: Path) -> float:
    """Part of a typing frame above the bar floor, so the body lines up with
    the idle sprite: (idle height / width) / (frame height / width)."""
    try:
        _fmt, sw, sh = GdkPixbuf.Pixbuf.get_file_info(str(folder / STANDY))
        _fmt, fw, fh = GdkPixbuf.Pixbuf.get_file_info(str(folder / FRAMES[0]))
    except (GLib.Error, TypeError):
        return _TYPING_FLOOR
    if min(sw, sh, fw, fh) <= 0:
        return _TYPING_FLOOR
    return max(0.05, min(1.0, (sh / sw) / (fh / fw)))


def pixel_size_for_bar_height(
    bar_height: int,
    *,
    inset: int = KEYBOARD_CAT_VERTICAL_INSET,
    max_size: int = _MAX_PIXEL_SIZE,
) -> int:
    """Square size from bar height; never larger than the bar itself."""
    height = max(1, int(bar_height))
    size = max(1, height - max(0, inset) * 2)
    return max(1, min(size, max_size, height))


def next_burst_frame(step: int, frame_count: int) -> tuple[int, int]:
    """Advance one calm wag inside a burst: (next_step, frame_index)."""
    count = max(1, int(frame_count))
    nxt = int(step) + 1
    return nxt, nxt % count


class KeyboardCatWidget(Gtk.Box):
    """Idle dance + typing SVG animation; transparent, bottom-aligned."""

    def __init__(self, event_bus: EventBus, bar_host: Gtk.Widget) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.get_style_context().add_class("keyboard-cat-widget")
        self.set_valign(Gtk.Align.END)
        self.set_halign(Gtk.Align.START)
        self.set_hexpand(False)
        self.set_vexpand(False)

        self._event_bus = event_bus
        self._bar_host = bar_host
        self._base_style = str(shell_config.KEYBOARD_CAT_STYLE or "")
        self._assets = keyboard_cat_assets_dir(self._base_style)
        self._typing_floor = typing_floor(self._assets)
        # Pet with states (mascota.json); None for the classic three-SVG cats.
        self._mascota: Mascota | None = None
        self._animador: AnimadorMascota | None = None
        self._mascota_pixbufs: dict[str, GdkPixbuf.Pixbuf] = {}
        self._mascota_file: Path | None = None
        self._mascota_estado = ""
        self._mascota_id = 0
        self._musica = False
        self._ia_ocupada = False
        self._workspace_activo: int | None = None
        self._vigia = VigiaIA(self._on_ia)
        self._apagado = AvisoApagado(self._on_apagado, 2_000)
        self._rotation: tuple[str, int, int] = (ROTATION_OFF, 0, 0)
        self._rotation_source_id = 0
        self._presses_left = 0
        self._pressed_at = 0
        self._pixel_size = _PROVISIONAL_SIZE
        self._frame_index = 0
        self._next_frame = 0
        self._pressed_codes: set[int] = set()
        self._idle_source_id = 0
        self._typing = False
        self._shown_pixbuf: GdkPixbuf.Pixbuf | None = None
        self._bar_allocate_id = 0
        self._standy: GdkPixbuf.Pixbuf | None = None
        self._frames: tuple[GdkPixbuf.Pixbuf, ...] = ()
        self._dance_id = 0
        self._dance_resume_id = 0
        self._dance_step = 0
        self._burst_left = 0

        self._image = Gtk.DrawingArea()
        self._image.get_style_context().add_class("keyboard-cat-image")
        self._image.set_valign(Gtk.Align.END)
        self._image.set_halign(Gtk.Align.CENTER)
        self._image.set_size_request(_PROVISIONAL_SIZE, _PROVISIONAL_SIZE)
        self._image.connect("draw", self._draw_cat)
        self.pack_start(self._image, False, False, 0)

        self.set_tooltip_text("Gato teclado")
        self._cargar_mascota(self._assets)
        self._reload_pixbufs(self._pixel_size)
        self._show_standy()

        self._bar_allocate_id = bar_host.connect(
            "size-allocate",
            self._on_bar_size_allocate,
        )
        self._event_bus.subscribe(KEYBOARD_ACTIVITY, self._on_keyboard_activity)
        self._event_bus.subscribe(KEYBOARD_LISTENER_STATUS, self._on_listener_status)
        self._event_bus.subscribe(VOICE_LISTEN_STATUS, self._on_voice_status)
        self._event_bus.subscribe(MEDIA_CHANGED, self._on_media)
        self._event_bus.subscribe(WORKSPACE_CHANGED, self._on_workspace)
        self.connect("destroy", self._on_destroy)
        self._fit_source_id = GLib.idle_add(self._fit_to_bar)
        self._saludo_id = GLib.timeout_add(_SALUDO_TRAS_MS, self._saludo_inicial)
        # AidyCOS: first calm burst after a rest, not immediately on startup.
        self._schedule_rest(_DANCE_REST_MS)

    def _on_destroy(self, *_args) -> None:
        self._cancel_idle()
        self._stop_rotation_timer()
        if self._fit_source_id:
            GLib.source_remove(self._fit_source_id)
            self._fit_source_id = 0
        self._event_bus.unsubscribe(KEYBOARD_ACTIVITY, self._on_keyboard_activity)
        self._event_bus.unsubscribe(KEYBOARD_LISTENER_STATUS, self._on_listener_status)
        self._event_bus.unsubscribe(VOICE_LISTEN_STATUS, self._on_voice_status)
        self._event_bus.unsubscribe(MEDIA_CHANGED, self._on_media)
        self._event_bus.unsubscribe(WORKSPACE_CHANGED, self._on_workspace)
        if self._saludo_id:
            GLib.source_remove(self._saludo_id)
            self._saludo_id = 0
        self._cancel_mascota_timer()
        self._vigia.detener()
        self._apagado.detener()
        self._stop_burst()
        self._cancel_idle_timer()
        if self._bar_allocate_id:
            self._bar_host.disconnect(self._bar_allocate_id)
            self._bar_allocate_id = 0

    def _on_voice_status(self, status: object) -> None:
        if status == "listening":
            self.set_tooltip_text("Gato teclado — escuchando comando de voz")
        elif status == "processing":
            self.set_tooltip_text("Gato teclado — procesando voz")
        elif status == "idle":
            self.set_tooltip_text("Gato teclado")

    def set_style(self, name: object) -> None:
        """New base cat from Settings: shown at once. The same base again
        (another setting changed) keeps whichever cat is showing now."""
        name = str(name or "")
        if name == self._base_style:
            return
        self._base_style = name
        self._presses_left = self._rotation[2]
        self._show_cat(keyboard_cat_assets_dir(name))

    def configure_rotation(self, mode: object, minutes: object, presses: object) -> None:
        """Swap cats at random every ``minutes`` or every ``presses`` key
        presses/clicks; ``off`` goes back to the base cat."""
        mode = str(mode or ROTATION_OFF)
        if mode not in (ROTATION_TIME, ROTATION_PRESSES):
            mode = ROTATION_OFF
        rotation = (mode, max(1, int(minutes or 1)), max(1, int(presses or 1)))
        if rotation == self._rotation:
            return
        self._rotation = rotation
        self._stop_rotation_timer()
        self._presses_left = rotation[2]
        if mode == ROTATION_TIME:
            self._rotation_source_id = GLib.timeout_add_seconds(rotation[1] * 60, self._rotate_on_timer)
        elif mode == ROTATION_OFF:
            self._show_cat(keyboard_cat_assets_dir(self._base_style))

    def _stop_rotation_timer(self) -> None:
        if self._rotation_source_id:
            GLib.source_remove(self._rotation_source_id)
            self._rotation_source_id = 0

    def _rotate_on_timer(self) -> bool:
        self.rotate()
        return True

    def rotate(self) -> None:
        """Show another cat, chosen at random (never the one on screen)."""
        others = [name for name in available_cats() if name != self._assets.name]
        if others:
            self._show_cat(keyboard_cat_assets_dir(random.choice(others)))

    def _count_press(self) -> None:
        if self._rotation[0] != ROTATION_PRESSES:
            return
        self._presses_left -= 1
        if self._presses_left <= 0:
            self._presses_left = self._rotation[2]
            self.rotate()

    def _show_cat(self, folder: Path) -> None:
        """Switch to another cat folder; keeps the current pose."""
        if folder == self._assets:
            return
        self._assets = folder
        self._typing_floor = typing_floor(folder)
        self._cargar_mascota(folder)
        self._reload_pixbufs(self._pixel_size)
        if self._typing:
            self._show_frame(self._frame_index)
        else:
            self._show_standy()

    def _on_listener_status(self, status: object) -> None:
        if status != "listening":
            self._return_to_standy()
        if status == "listening":
            self.set_tooltip_text("Gato teclado")
        elif status == "no_permission":
            self.set_tooltip_text(
                "Gato teclado — sin acceso a /dev/input\n"
                "sudo usermod -aG input $USER  (luego re-login)"
            )
        elif status == "no_device":
            self.set_tooltip_text("Gato teclado — no se encontró teclado")

    def _on_bar_size_allocate(self, _widget: Gtk.Widget, allocation) -> None:
        self._apply_bar_height(int(allocation.height))

    def _fit_to_bar(self) -> bool:
        self._fit_source_id = 0
        height = int(self._bar_host.get_allocated_height())
        if height > 1:
            self._apply_bar_height(height)
        return False

    def _apply_bar_height(self, bar_height: int) -> None:
        if bar_height <= 1:
            return
        # Prefer sibling natural height so we track the bar without chasing our
        # own allocation (allocated peer heights inflate with us).
        peer_natural = self._sibling_natural_height()
        target = bar_height if peer_natural <= 0 else min(bar_height, peer_natural)
        size = pixel_size_for_bar_height(target)
        size = min(size, bar_height)
        if size == self._pixel_size and self._standy is not None:
            return
        self._pixel_size = size
        self._reload_pixbufs(size)
        if self._typing or self._burst_left > 0:
            self._show_frame(self._frame_index)
        else:
            self._show_standy()

    def _sibling_natural_height(self) -> int:
        parent = self.get_parent()
        if parent is None:
            return 0
        tallest = 0
        for child in parent.get_children():
            if child is self:
                continue
            _minimum, natural = child.get_preferred_height()
            tallest = max(tallest, int(natural))
        return tallest

    def _reload_pixbufs(self, pixel_size: int) -> None:
        size = max(1, min(int(pixel_size), _MAX_PIXEL_SIZE))
        if self._mascota is not None:
            # Every frame of the pet at bar size: a few dozen tiny pixbufs.
            self._mascota_pixbufs = {
                name: pixbuf
                for name in self._mascota.archivos()
                if (pixbuf := self._load_pixbuf(name, size)) is not None
            }
            self._standy = self._mascota_pixbufs.get(self._mascota.reposo)
            self._frames = (self._standy,) if self._standy is not None else ()
            self._image.set_size_request(size, size)
            return
        self._mascota_pixbufs = {}
        standy = self._load_pixbuf(STANDY, size)
        self._standy = standy
        frames = tuple(p for p in (self._load_pixbuf(name, size) for name in FRAMES) if p is not None)
        self._frames = frames if frames else ((standy,) if standy is not None else ())
        # Square requisition keeps SVG aspect ratio (width follows height).
        self._image.set_size_request(size, size)

    def _load_pixbuf(self, name: str, pixel_size: int) -> GdkPixbuf.Pixbuf | None:
        path = self._assets / name
        if not path.is_file():
            return None
        try:
            return GdkPixbuf.Pixbuf.new_from_file_at_size(
                str(path),
                pixel_size,
                pixel_size,
            )
        except GLib.Error:
            return None

    def _on_keyboard_activity(self, payload: object) -> None:
        kind = ""
        code = -1
        if isinstance(payload, dict):
            kind = str(payload.get("kind", ""))
            try:
                code = int(payload.get("code", -1))
            except (TypeError, ValueError):
                code = -1
        if self._animador is not None:
            if kind == KEY_PRESS and code >= 0:
                self._count_press()  # may rotate to a classic cat
                # Clicks count for rotation but are not typing.
                if self._animador is not None and not is_pointer_button(code):
                    self._animador.tecla(self._ahora_ms())
                    self._mascota_refrescar()
            return
        if kind == KEY_PRESS:
            self._on_key_press(code)
        elif kind == KEY_RELEASE:
            self._on_key_release(code)
        elif kind == KEY_RESET:
            # Devices were (re)opened: releases from before may be lost.
            self._return_to_standy()

    def _on_key_press(self, code: int) -> None:
        if code < 0 or code in self._pressed_codes:
            return
        self._pressed_codes.add(code)
        self._cancel_idle()
        self._cancel_idle_timer()
        self._stop_burst()
        self._pressed_at = GLib.get_monotonic_time()
        self._count_press()
        if not self._frames:
            return
        # Every new physical press (key or click) alternates paws.
        self._frame_index = self._next_frame % len(self._frames)
        self._next_frame = (self._next_frame + 1) % len(self._frames)
        self._show_frame(self._frame_index)

    def _on_key_release(self, code: int) -> None:
        if code < 0:
            return
        self._pressed_codes.discard(code)
        if self._pressed_codes or not self._typing:
            return  # Something is still held: the paw stays down.
        shown_ms = (GLib.get_monotonic_time() - self._pressed_at) // 1000
        if shown_ms >= _MIN_FRAME_MS:
            self._return_to_standy()
        else:
            self._schedule_idle(_MIN_FRAME_MS - shown_ms)

    def _cancel_idle(self) -> None:
        if self._idle_source_id:
            GLib.source_remove(self._idle_source_id)
            self._idle_source_id = 0

    def _schedule_idle(self, delay_ms: int) -> None:
        self._cancel_idle()
        self._idle_source_id = GLib.timeout_add(max(1, int(delay_ms)), self._return_to_standy)

    def _return_to_standy(self) -> bool:
        self._cancel_idle()
        self._pressed_codes.clear()
        if self._typing or self._shown_pixbuf is not self._standy:
            self._show_standy()
        self._schedule_rest(_DANCE_RESUME_MS)
        return False

    def _schedule_rest(self, delay_ms: int) -> None:
        self._cancel_idle_timer()
        if self._animador is not None:
            return  # The pet's own rest state does the idle motion.
        self._dance_resume_id = GLib.timeout_add(max(1, int(delay_ms)), self._begin_burst)

    def _cancel_idle_timer(self) -> None:
        if self._dance_resume_id:
            GLib.source_remove(self._dance_resume_id)
            self._dance_resume_id = 0

    def _begin_burst(self) -> bool:
        self._dance_resume_id = 0
        if self._pressed_codes or not self._frames:
            return False
        self._stop_burst()
        self._burst_left = _DANCE_BURST_FRAMES
        self._dance_step = 0
        self._dance_id = GLib.timeout_add(_DANCE_FRAME_MS, self._on_burst_tick)
        return False

    def _stop_burst(self) -> None:
        self._burst_left = 0
        if self._dance_id:
            GLib.source_remove(self._dance_id)
            self._dance_id = 0

    def _on_burst_tick(self) -> bool:
        if self._pressed_codes or not self._frames:
            self._dance_id = 0
            return False
        if self._burst_left <= 0:
            self._dance_id = 0
            self._show_standy()
            self._schedule_rest(_DANCE_REST_MS)
            return False
        self._burst_left -= 1
        self._dance_step, self._frame_index = next_burst_frame(
            self._dance_step,
            len(self._frames),
        )
        self._show_frame(self._frame_index)
        return True

    def _show_standy(self) -> None:
        if self._animador is not None:
            self._mascota_refrescar()
            return
        self._typing = False
        self._event_bus.emit("keyboard_cat_frame")
        if self._standy is not None:
            self._shown_pixbuf = self._standy
            self._image.queue_draw()

    def _show_frame(self, index: int) -> None:
        if self._animador is not None:
            self._mascota_refrescar()
            return
        if not self._frames:
            self._show_standy()
            return
        self._typing = True
        self._event_bus.emit("keyboard_cat_frame")
        self._shown_pixbuf = self._frames[index % len(self._frames)]
        self._image.queue_draw()

    def _draw_cat(self, area: Gtk.DrawingArea, cr) -> bool:
        pixbuf = self._shown_pixbuf
        if pixbuf is None:
            return False
        width, height = area.get_allocated_width(), area.get_allocated_height()
        floor = self._typing_floor if self._typing else 1.0
        x = (width - pixbuf.get_width()) / 2
        y = height - pixbuf.get_height() * floor
        cr.save()
        cr.rectangle(0, 0, width, height)
        cr.clip()
        Gdk.cairo_set_source_pixbuf(cr, pixbuf, x, y)
        cr.paint()
        cr.restore()
        return False

    # -- pet with states ------------------------------------------------------

    @staticmethod
    def _ahora_ms() -> int:
        return GLib.get_monotonic_time() // 1000

    def _cargar_mascota(self, folder: Path) -> None:
        mascota = cargar_mascota(folder) if es_mascota(folder) else None
        self._mascota = mascota
        self._cancel_mascota_timer()
        self._mascota_file = None
        self._mascota_estado = ""
        if mascota is None:
            self._animador = None
            self._vigia.detener()
            self._apagado.detener()
            self.set_tooltip_text("Gato teclado")
            return
        self._stop_burst()
        self._cancel_idle()
        self._pressed_codes.clear()
        self._animador = AnimadorMascota(mascota)
        self._animador.pensando = self._ia_ocupada
        if mascota.tiene(PENSAR):
            self._vigia.iniciar()
        else:
            self._vigia.detener()
        if mascota.tiene(DESPEDIR):
            self._apagado.espera_ms = min(
                _DESPEDIDA_MAX_MS,
                mascota.estados[DESPEDIR].duracion_ms + _DESPEDIDA_MARGEN_MS,
            )
            self._apagado.iniciar()
        else:
            self._apagado.detener()
        self.set_tooltip_text(mascota.nombre)

    def _cancel_mascota_timer(self) -> None:
        if self._mascota_id:
            GLib.source_remove(self._mascota_id)
            self._mascota_id = 0

    def _on_mascota_tick(self) -> bool:
        self._mascota_id = 0
        self._mascota_refrescar()
        return False

    def _mascota_refrescar(self) -> None:
        """Show the frame the pet's state asks for; one timer, only if moving."""
        animador, mascota = self._animador, self._mascota
        if animador is None or mascota is None:
            return
        animador.musica = self._musica and bool(getattr(shell_config, "KEYBOARD_CAT_DANCE_ENABLED", True))
        archivo, espera = animador.actualizar(self._ahora_ms())
        self._cancel_mascota_timer()
        if espera is not None:
            self._mascota_id = GLib.timeout_add(max(15, int(espera)), self._on_mascota_tick)
        if animador.estado != self._mascota_estado:
            self._mascota_estado = animador.estado
            etiqueta = ETIQUETAS.get(animador.estado, "")
            self.set_tooltip_text(f"{mascota.nombre} — {etiqueta}" if etiqueta else mascota.nombre)
        path = mascota.carpeta / archivo
        pixbuf = self._mascota_pixbufs.get(archivo)
        self._typing = False
        if path == self._mascota_file and pixbuf is self._shown_pixbuf:
            return
        # Same frame at a new bar size only needs a repaint here, not on Qt.
        if path != self._mascota_file:
            self._mascota_file = path
            self._event_bus.emit("keyboard_cat_frame")
        self._shown_pixbuf = pixbuf
        self._image.queue_draw()

    def _disparar(self, estado: str) -> bool:
        if self._animador is None or not self._animador.disparar(estado, self._ahora_ms()):
            return False
        self._mascota_refrescar()
        return True

    def pet(self) -> None:
        """Clicked on the bar: the pet is happy; a classic cat wags once."""
        if self._animador is not None:
            self._disparar(CARICIA)
        elif not self._pressed_codes:
            self._cancel_idle_timer()
            self._begin_burst()

    def _saludo_inicial(self) -> bool:
        self._saludo_id = 0
        # Only the first bar start of the session greets (not a relaunch), and
        # only if a pet with a greeting is showing by then.
        if self._mascota is not None and self._mascota.tiene(SALUDAR) and primer_inicio_de_sesion():
            self._disparar(SALUDAR)
        return False

    def _on_apagado(self) -> None:
        self._disparar(DESPEDIR)

    def _on_ia(self, ocupada: bool) -> None:
        self._ia_ocupada = bool(ocupada)
        if self._animador is not None:
            self._animador.pensando = self._ia_ocupada
            self._mascota_refrescar()

    def _on_media(self, snapshot: object) -> None:
        players = getattr(snapshot, "players", ()) or ()
        musica = any(getattr(player, "status", "") == "playing" for player in players)
        if musica == self._musica:
            return
        self._musica = musica
        self._mascota_refrescar()

    def _on_workspace(self, snapshot: object) -> None:
        activo = next(
            (
                getattr(ws, "id", None)
                for ws in getattr(snapshot, "workspaces", ()) or ()
                if getattr(ws, "active", False) and not getattr(ws, "is_special", False)
            ),
            None,
        )
        if activo is None or activo == self._workspace_activo:
            return
        anterior, self._workspace_activo = self._workspace_activo, activo
        if anterior is not None:
            self._disparar(CAMINAR)
