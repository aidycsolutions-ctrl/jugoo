-- Managed by Jugoo acomodador.py. Prefer editing the copy under packaging/hyprland/.
-- Only keep non-conflicting custom binds here.

local mainMod = "SUPER"
-- Replace the former editor binding with immediate note capture.
hl.unbind(mainMod .. " + T")
hl.bind(mainMod .. " + T", hl.dsp.exec_cmd("gapplication action com.jugoo.Shell quick-note"))
hl.bind(mainMod .. " + ALT + A", hl.dsp.exec_cmd("gapplication action com.jugoo.Shell notes"))
local youtubeMusic = "BROWSER='" .. BROWSER .. "' jugoo-youtube-music"

-- The launcher / tray / radial bindings live in config/binds/launcher.lua.
-- Quick notes, music and the manual game override are managed here.
hl.bind(mainMod .. " + SHIFT + A", hl.dsp.exec_cmd(youtubeMusic), { locked = true })

-- Repair the focused game window without relying on its WM_CLASS.
hl.bind(mainMod .. " + SHIFT + G", require("config.jugoo_gaming").mark_active)

-- Suspend the computer using the system sleep configuration.
hl.unbind(mainMod .. " + SHIFT + Q")
hl.bind(mainMod .. " + SHIFT + Q", hl.dsp.exec_cmd("systemctl suspend"))

-- AidyCOS: shell binds for Lua sessions without Carlos' config/binds/launcher.lua.
-- (AidyCOS itself runs hyprland.conf; acomodador syncs the classic copy.)
local jugoo = "${XDG_BIN_HOME:-$HOME/.local/bin}/jugoo"

local function jugoo_cmd(args)
    return hl.dsp.exec_cmd("/bin/sh -c '\"" .. jugoo .. "\" " .. args .. "'")
end

hl.bind(mainMod .. " + Return", jugoo_cmd("action ask"))
hl.bind(mainMod .. " + I", jugoo_cmd("action listen"))
hl.bind(mainMod .. " + Space", jugoo_cmd("action launcher"))
hl.bind(mainMod .. " + R", jugoo_cmd("action app-wheel"))
hl.bind(mainMod .. " + period", jugoo_cmd("action emoji"))
hl.bind(mainMod .. " + V", jugoo_cmd("action clipboard"))
hl.bind(mainMod .. " + Z", jugoo_cmd("action settings"))
hl.bind(mainMod .. " + X", jugoo_cmd("action control-center"))
hl.bind(mainMod .. " + A", jugoo_cmd("action notifications"))
hl.bind(mainMod .. " + ALT + C", jugoo_cmd("action session"))

hl.bind(mainMod .. " + F10", jugoo_cmd("action playStopMusic"), { locked = true })
hl.bind(mainMod .. " + SHIFT + F10", jugoo_cmd("action media"), { locked = true })
-- Music volume (bare F-keys; no Fn modifier — firmware may remap Fn+F* to XF86*).
hl.bind("F1", jugoo_cmd("action musicVolumeDown"), { locked = true, repeating = true })
hl.bind("F2", jugoo_cmd("action musicVolumeUp"), { locked = true, repeating = true })
hl.bind("F3", jugoo_cmd("action musicMuteToggle"), { locked = true })
