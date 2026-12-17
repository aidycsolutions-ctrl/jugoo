"""Run upstream's Lua Hyprland dispatches on a classic ``hyprland.conf`` session.

Upstream Jugoo talks to Hyprland with Lua expressions (``hl.dsp.window.move{...}``
through ``hyprctl dispatch`` / ``hyprctl eval``). Those only work when Hyprland
runs the Lua config manager. AidyCOS sessions use ``hyprland.conf`` (hyprlang),
where Hyprland answers ``Invalid dispatcher`` / ``eval is only supported with the
lua config manager``.

This module keeps upstream's call sites untouched: they still build Lua, and
``classic_commands`` translates the small set of window/focus dispatches they use
into classic dispatcher commands when the session is not Lua.

Override detection with ``JUGOO_HYPR_CONFIG=lua`` or ``JUGOO_HYPR_CONFIG=conf``.
"""

from __future__ import annotations

import os
import re
from typing import Callable

_LUA_ONLY_MARKER = "only supported with the lua config manager"

_CALL_RE = re.compile(
    r"hl\.dsp\.(?P<name>window\.set_prop|window\.resize|window\.move|"
    r"window\.alter_zorder|window\.bring_to_top|workspace\.toggle_special|focus)"
    r"\((?:\{(?P<args>.*?)\}|(?P<string>\"(?:[^\"\\\\]|\\\\.)*\")|)\)",
    re.DOTALL,
)
_ARG_RE = re.compile(r'(\w+)\s*=\s*("(?:[^"\\]|\\.)*"|[^,}\s]+)')

_config_is_lua: bool | None = None


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return value[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return value


def _parse_args(text: str) -> dict[str, str]:
    return {key: _unquote(value) for key, value in _ARG_RE.findall(text)}


def _classic_command(name: str, args: dict[str, str]) -> str | None:
    window = args.get("window", "")
    if name == "window.set_prop" and window:
        return f"setprop {window} {args.get('prop', '')} {args.get('value', '')}".strip()
    if name == "window.move" and window and "workspace" in args:
        silent = args.get("follow", "true") == "false"
        dispatcher = "movetoworkspacesilent" if silent else "movetoworkspace"
        return f"{dispatcher} {args['workspace']},{window}"
    if name == "window.bring_to_top":
        return "bringactivetotop"
    if name == "workspace.toggle_special":
        return f"togglespecialworkspace {args.get('', '')}".strip()
    if name in ("window.resize", "window.move") and window:
        if args.get("relative", "false") == "true":
            return None
        dispatcher = "resizewindowpixel" if name == "window.resize" else "movewindowpixel"
        return f"{dispatcher} exact {args.get('x', '0')} {args.get('y', '0')},{window}"
    if name == "window.alter_zorder" and window:
        return f"alterzorder {args.get('mode', 'top')},{window}"
    if name == "focus":
        if window:
            return f"focuswindow {window}"
        workspace = args.get("workspace")
        if workspace:
            return f"workspace {workspace}"
    return None


def classic_commands(lua: str) -> tuple[str, ...]:
    """Classic dispatcher commands (without the ``dispatch`` word) for ``lua``."""
    commands = []
    for match in _CALL_RE.finditer(lua):
        if match.group("string") is not None:
            args = {"": _unquote(match.group("string"))}
        else:
            args = _parse_args(match.group("args") or "")
        command = _classic_command(match.group("name"), args)
        if command:
            commands.append(command)
    return tuple(commands)


def hyprland_config_is_lua(query: Callable[[str], str | None]) -> bool:
    """True when Hyprland runs the Lua config manager (cached per process).

    ``query`` sends one request on Hyprland's socket and returns the reply.
    """
    global _config_is_lua
    forced = os.environ.get("JUGOO_HYPR_CONFIG", "").strip().lower()
    if forced in {"lua", "conf"}:
        return forced == "lua"
    if _config_is_lua is None:
        reply = query("eval return")
        if reply is None:
            # No socket yet: assume Lua (upstream default) without caching.
            return True
        _config_is_lua = _LUA_ONLY_MARKER not in reply.lower()
    return _config_is_lua


def classic_batch(lua: str) -> str | None:
    """One ``[[BATCH]]`` socket request for ``lua``, or ``None`` if nothing maps."""
    commands = classic_commands(lua)
    if not commands:
        return None
    return "[[BATCH]]" + ";".join(f"dispatch {command}" for command in commands)


def classic_argv(lua: str) -> list[str] | None:
    """``hyprctl --batch`` argv for ``lua``, or ``None`` if nothing maps."""
    commands = classic_commands(lua)
    if not commands:
        return None
    return ["hyprctl", "--batch", " ; ".join(f"dispatch {command}" for command in commands)]


def _reset_cache_for_tests() -> None:
    global _config_is_lua
    _config_is_lua = None
