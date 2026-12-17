"""AidyCOS: upstream Lua dispatches translate to classic hyprland.conf commands."""

from __future__ import annotations

from shell import hypr_compat
from shell.window_identity import popup_box_lua


def test_popup_box_translates_to_classic_batch() -> None:
    lua = popup_box_lua("Jugoo Notifications", 10, 20, 360, 480)
    assert hypr_compat.classic_commands(lua) == (
        "setprop title:^Jugoo Notifications$ no_anim 1",
        "resizewindowpixel exact 360 480,title:^Jugoo Notifications$",
        "movewindowpixel exact 10 20,title:^Jugoo Notifications$",
    )
    assert hypr_compat.classic_batch(lua) == (
        "[[BATCH]]dispatch setprop title:^Jugoo Notifications$ no_anim 1;"
        "dispatch resizewindowpixel exact 360 480,title:^Jugoo Notifications$;"
        "dispatch movewindowpixel exact 10 20,title:^Jugoo Notifications$"
    )


def test_focus_and_zorder_translate() -> None:
    lua = (
        'hl.dispatch(hl.dsp.window.alter_zorder({ window = "title:^A \\"q\\"$", mode = "top" })) '
        'hl.dsp.focus({ window = "address:0xabc" }) hl.dsp.focus({ workspace = 3 })'
    )
    assert hypr_compat.classic_commands(lua) == (
        'alterzorder top,title:^A "q"$',
        "focuswindow address:0xabc",
        "workspace 3",
    )


def test_relative_moves_are_not_guessed() -> None:
    lua = 'hl.dsp.window.move({ window = "title:^A$", x = 5, y = 5, relative = true })'
    assert hypr_compat.classic_commands(lua) == ()
    assert hypr_compat.classic_batch(lua) is None


def test_detection_uses_eval_reply_and_env_override(monkeypatch) -> None:
    hypr_compat._reset_cache_for_tests()
    monkeypatch.delenv("JUGOO_HYPR_CONFIG", raising=False)
    assert hypr_compat.hyprland_config_is_lua(
        lambda _cmd: "eval is only supported with the lua config manager"
    ) is False
    hypr_compat._reset_cache_for_tests()
    assert hypr_compat.hyprland_config_is_lua(lambda _cmd: "ok") is True
    hypr_compat._reset_cache_for_tests()
    assert hypr_compat.hyprland_config_is_lua(lambda _cmd: None) is True  # no socket
    monkeypatch.setenv("JUGOO_HYPR_CONFIG", "conf")
    assert hypr_compat.hyprland_config_is_lua(lambda _cmd: "ok") is False
    hypr_compat._reset_cache_for_tests()


def test_workspace_dispatches_translate() -> None:
    lua = (
        'hl.dsp.workspace.toggle_special() hl.dsp.workspace.toggle_special("minimizados") '
        'hl.dsp.focus({ workspace = "name:gaming" }) '
        'hl.dsp.window.move({window="address:0xab", workspace="4", follow=false}) '
        'hl.dsp.window.bring_to_top()'
    )
    assert hypr_compat.classic_commands(lua) == (
        "togglespecialworkspace",
        "togglespecialworkspace minimizados",
        "workspace name:gaming",
        "movetoworkspacesilent 4,address:0xab",
        "bringactivetotop",
    )


def test_workspace_click_uses_lua_on_lua_session(monkeypatch) -> None:
    """AidyCOS loads hyprland.lua: an empty workspace click must dispatch Lua,
    because classic ``workspace N`` fails there (``')' expected``)."""
    import subprocess

    from shell.servicios.escritorio.hyprland import HyprlandService

    calls: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **_kw: calls.append(argv))
    monkeypatch.setattr(HyprlandService, "get_visible_special_workspace_names", lambda _self: ())
    service = HyprlandService.__new__(HyprlandService)

    monkeypatch.setenv("JUGOO_HYPR_CONFIG", "lua")
    service._dispatch_workspace(3, "3", False)
    assert calls == [["hyprctl", "dispatch", "hl.dsp.focus({ workspace = 3 })"]]

    calls.clear()
    monkeypatch.setenv("JUGOO_HYPR_CONFIG", "conf")
    service._dispatch_workspace(3, "3", False)
    assert calls == [["hyprctl", "dispatch", "workspace", "3"]]
