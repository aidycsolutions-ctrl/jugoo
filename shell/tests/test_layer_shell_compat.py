"""Debian 13 (LayerShellQt 6.3): QML loads without the newer Window properties."""

from __future__ import annotations

from pathlib import Path

from shell.qt import qml_dir
from shell.qt.runtime import layer_shell


def _module(tmp_path: Path, qmltypes: str | None) -> Path:
    module = tmp_path / "qml/org/kde/layershell"
    module.mkdir(parents=True)
    (module / "qmldir").write_text("module org.kde.layershell\n", encoding="utf-8")
    if qmltypes is not None:
        (module / "LayerShellQtQml.qmltypes").write_text(qmltypes, encoding="utf-8")
    return tmp_path / "qml"


def test_missing_properties_come_from_qmltypes(tmp_path):
    new = 'Property { name: "screen" } Property { name: "activateOnShow" } Property { name: "wantsToBeOnActiveScreen" }'
    assert layer_shell.missing_layer_shell_properties(_module(tmp_path / "a", new)) == set()
    old = 'Property { name: "layer" } Property { name: "scope" }'
    assert layer_shell.missing_layer_shell_properties(_module(tmp_path / "b", old)) == set(layer_shell.COMPAT_PROPERTIES)


def test_strip_removes_only_unsupported_lines():
    text = (
        "Window {\n"
        "    LayerShell.Window.scope: \"shell\"\n"
        "    LayerShell.Window.screen: CenterApi.barScreen\n"
        "    LayerShell.Window.activateOnShow: false\n"
        "}\n"
    )
    out = layer_shell.strip_layer_shell_properties(text, {"screen", "activateOnShow"})
    assert out == "Window {\n    LayerShell.Window.scope: \"shell\"\n}\n"


def test_compat_root_is_the_original_when_nothing_is_missing():
    assert layer_shell.compat_qml_root(qml_dir(), set()) == qml_dir()


def test_compat_copy_keeps_every_file_and_drops_the_properties(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    root = layer_shell.compat_qml_root(qml_dir(), set(layer_shell.COMPAT_PROPERTIES))
    assert root != qml_dir()
    originals = {p.relative_to(qml_dir()) for p in qml_dir().rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    copies = {p.relative_to(root) for p in root.rglob("*") if p.is_file()}
    assert originals <= copies
    text = "".join(p.read_text(encoding="utf-8") for p in root.rglob("*.qml"))
    for name in layer_shell.COMPAT_PROPERTIES:
        assert f"LayerShell.Window.{name}:" not in text
    assert "LayerShell.Window.scope" in text
