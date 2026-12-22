"""El gato de la barra se balancea con la música y vuelve a su sitio al parar."""
import os
import shutil
from pathlib import Path

import pytest

QML = Path(__file__).parents[1] / "qt/qml"


def _gato(**props):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QUrl
    from PyQt6.QtQml import QQmlComponent, QQmlEngine

    from shell.tests.qt_support import gui_application

    gui_application()
    engine = QQmlEngine()
    engine.addImportPath(str(QML))  # KeyboardCat uses the theme module
    component = QQmlComponent(engine, QUrl.fromLocalFile(str(QML / "bar/KeyboardCat.qml")))
    gato = component.createWithInitialProperties(props)
    assert gato is not None, component.errorString()
    gato._engine = engine  # keep the engine alive with the item
    return gato


def _feed(gato, bars, now):
    from PyQt6.QtCore import QMetaObject, Q_RETURN_ARG, Q_ARG, Qt

    return QMetaObject.invokeMethod(gato, "feed", Qt.ConnectionType.DirectConnection,
                                    Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", bars),
                                    Q_ARG("QVariant", now))


def _ritmo(gato, frames=40, fuerte=0.8, suave=0.2):
    """Bombo cada 4 cuadros (~290 ms): fuerte, y suave entre golpes."""
    angulos = []
    for i in range(frames):
        nivel = fuerte if i % 4 == 0 else suave
        angulos.append(_feed(gato, [nivel] * 24, 1000 + i * 72))
    return angulos


def test_quieto_sin_baile_aunque_suene_musica():
    gato = _gato(dance=False)
    assert all(angulo == 0 for angulo in _ritmo(gato))
    assert gato.property("danceAngle") == 0


def test_quieto_en_silencio():
    gato = _gato(dance=True)
    for i in range(20):
        assert _feed(gato, [0.0] * 24, i * 72) == 0
        assert _feed(gato, [], i * 72 + 36) == 0


def test_se_balancea_con_el_ritmo_sin_pasarse():
    gato = _gato(dance=True)
    angulos = _ritmo(gato)
    assert max(abs(a) for a in angulos) <= gato.property("maxAngle")
    # Cambia de lado con los golpes, no se queda inclinado a un solo lado.
    assert any(a > 0.5 for a in angulos) and any(a < -0.5 for a in angulos)
    cambios = sum(1 for a, b in zip(angulos, angulos[1:]) if a * b < 0)
    assert 5 <= cambios <= 20


def test_mas_volumen_mas_balanceo():
    fuerte = max(abs(a) for a in _ritmo(_gato(dance=True), fuerte=0.9, suave=0.3))
    bajo = max(abs(a) for a in _ritmo(_gato(dance=True), fuerte=0.15, suave=0.05))
    assert 0 < bajo < fuerte


def test_vuelve_a_su_sitio_al_parar_la_musica():
    gato = _gato(dance=True)
    assert any(_ritmo(gato))
    # La música se apaga: vuelve suave, en pocos cuadros, y se queda en 0.
    angulos = [_feed(gato, [0.0] * 24, 99999 + i * 72) for i in range(6)]
    assert angulos[3:] == [0, 0, 0]
    assert all(abs(b) <= abs(a) for a, b in zip(angulos, angulos[1:]))
    # Sin barras (el espectro se oculta): derecho al instante.
    _ritmo(gato)
    assert _feed(gato, [], 200000) == 0


def test_vuelve_a_su_sitio_si_dejan_de_llegar_cuadros():
    from PyQt6.QtTest import QTest

    gato = _gato(dance=True)
    _ritmo(gato, frames=9)
    assert gato.property("danceAngle") != 0
    QTest.qWait(600)
    assert gato.property("danceAngle") == 0


def test_apagar_el_baile_lo_endereza():
    gato = _gato(dance=True)
    _ritmo(gato)
    gato.setProperty("dance", False)
    assert gato.property("danceAngle") == 0


# ------------------------------------------------------------ barra (QML)

def test_barra_gato_baila_con_el_espectro(tmp_path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QObject, QUrl
    from PyQt6.QtQml import QQmlApplicationEngine, qmlRegisterSingletonInstance
    from PyQt6.QtTest import QTest

    from shell.qt.bridge.protocol import Message
    from shell.qt.runtime.api import CenterApi
    from shell.qt.runtime.icons_provider import ThemeIconProvider
    from shell.qt.runtime.layer_shell import (configure_layer_shell, missing_layer_shell_properties,
                                              strip_layer_shell_properties)
    from shell.tests.qt_support import gui_application

    gui_application()
    api = CenterApi()
    api._connected = True
    api._safe_request = lambda *args: {}
    qmlRegisterSingletonInstance("Jugoo.Center", 1, 0, "CenterApi", api)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("themeIcon", ThemeIconProvider())
    configure_layer_shell(engine)
    # LayerShellQt 6.3 (Debian 13) rejects newer Window properties: load a
    # stripped copy, like the runtime does, but never in its live cache.
    qml = QML
    missing = missing_layer_shell_properties()
    if missing:
        qml = tmp_path / "qml"
        shutil.copytree(QML, qml, ignore=shutil.ignore_patterns("__pycache__"))
        for path in qml.rglob("*.qml"):
            path.write_text(strip_layer_shell_properties(path.read_text(encoding="utf-8"), missing),
                            encoding="utf-8")
    engine.addImportPath(str(qml))
    engine.load(QUrl.fromLocalFile(str(qml / "BarWindow.qml")))
    window = engine.rootObjects()[0]

    def estado(dance=True, animaciones=True, descargando=False):
        return {"enabled": True, "media": {}, "clock": {}, "tasks": {}, "stats": {}, "tray": [],
                "workspaces": [], "sound": {"icon": "audio-speakers-symbolic"}, "network": {},
                "bluetooth": {}, "theme": {"animation": {"enabled": animaciones}},
                "cat": {"enabled": True, "typing": False, "source": "", "dance": dance},
                "downloads": {"active": descargando, "progress": 0, "cuts": []}}

    def sonar(frames=12, visible=True):
        for i in range(frames):
            nivel = 0.85 if i % 4 == 0 else 0.25
            api._handle_push(Message(op="bar.spectrum", payload={
                "visible": visible, "bars": [nivel] * 24, "peaks": [], "colors": []}))
            QTest.qWait(75)

    def silencio():
        api._handle_push(Message(op="bar.spectrum", payload={"visible": False, "bars": [0.0] * 24}))
        QTest.qWait(400)

    try:
        api._handle_push(Message(op="bar.state", payload=estado()))
        window.setWidth(400)
        QTest.qWait(300)
        cat = window.findChild(QObject, "bar-keyboard-cat")
        sway = window.findChild(QObject, "keyboard-cat-sway")
        assert cat.property("dance") and sway.property("angle") == 0

        sonar()
        assert cat.property("danceAngle") != 0
        assert sway.property("angle") != 0
        silencio()
        assert cat.property("danceAngle") == 0
        assert sway.property("angle") == pytest.approx(0, abs=0.01)

        # Con las animaciones de Jugoo apagadas sigue bailando: tiene su ajuste.
        api._handle_push(Message(op="bar.state", payload=estado(animaciones=False)))
        QTest.qWait(50)
        assert cat.property("dance")
        sonar()
        assert cat.property("danceAngle") != 0 and sway.property("angle") != 0
        silencio()
        assert sway.property("angle") == 0

        # El ajuste propio apagado, o el círculo de descargas: quieto.
        for apagado in (estado(dance=False), estado(descargando=True)):
            api._handle_push(Message(op="bar.state", payload=apagado))
            QTest.qWait(50)
            assert not cat.property("dance")
            sonar(frames=6)
            assert cat.property("danceAngle") == 0 and sway.property("angle") == 0
            silencio()
    finally:
        for root in engine.rootObjects():
            root.setProperty("visible", False)
        engine.deleteLater()
