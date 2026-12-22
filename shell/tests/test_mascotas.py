"""Mascotas con estados (robot): manifiesto, animador, señales y widget."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import gi
import pytest

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from shell.eventbus import EventBus
from shell.servicios.teclado.actividad import BTN_LEFT, KEY_PRESS, KEY_RELEASE, KEYBOARD_ACTIVITY
from shell.servicios.teclado.gatos import available_cats, cat_choices, cats_root, standy_uri
from shell.servicios.teclado.mascota import (
    BAILAR,
    CAMINAR,
    CARICIA,
    DESPEDIR,
    PENSAR,
    REPOSO,
    SALUDAR,
    TECLEAR,
    TECLEO_MS,
    AnimadorMascota,
    cargar_mascota,
)
from shell.servicios.teclado.mascota_senales import (
    VigiaIA,
    carpetas_de_conversaciones,
    es_motor_local,
    primer_inicio_de_sesion,
)
from shell.widgets.barra.keyboard_cat import KeyboardCatWidget

ROBOT = cats_root() / "robot"
TODOS = (REPOSO, TECLEAR, BAILAR, PENSAR, CAMINAR, SALUDAR, DESPEDIR, CARICIA)


def _manifiesto(carpeta: Path, estados: dict) -> Path:
    for estado in estados.values():
        for nombre in estado.get("cuadros", ()):
            (carpeta / nombre).write_bytes(b"png")
    (carpeta / "mascota.json").write_text(json.dumps({"nombre": "Prueba", "estados": estados}), encoding="utf-8")
    return carpeta


@pytest.fixture
def simple(tmp_path: Path):
    _manifiesto(tmp_path, {
        "reposo": {"cuadros": ["r1", "r2"], "ms": 100, "pausa_ms": 1000},
        "teclear": {"cuadros": ["t1", "t2"]},
        "bailar": {"cuadros": ["b1", "b2"], "ms": 100},
        "pensar": {"cuadros": ["p1", "p2"], "ms": 200},
        "caricia": {"cuadros": ["c1", "c2"], "ms": 100},
        "saludar": {"cuadros": ["s1", "s2"], "ms": 100},
        "despedir": {"cuadros": ["d1", "d2"], "ms": 100},
        "caminar": {"cuadros": ["w1"], "ms": 100},
    })
    return cargar_mascota(tmp_path)


# -- manifiesto ---------------------------------------------------------------

def test_el_robot_trae_todos_sus_estados_y_cuadros() -> None:
    robot = cargar_mascota(ROBOT)
    assert robot is not None and robot.nombre == "Robot AidyC"
    assert set(robot.estados) == set(TODOS)
    for nombre in robot.archivos():
        assert (ROBOT / nombre).is_file()
    assert robot.estados[DESPEDIR].mantener
    # Logind espera la despedida como mucho 5 s por defecto.
    assert robot.estados[DESPEDIR].duracion_ms < 4_000


def test_el_robot_sale_en_el_selector_con_su_nombre() -> None:
    assert "robot" in available_cats()
    assert ("robot", "Robot AidyC") in cat_choices()
    assert standy_uri("robot").endswith("/robot/bailar_1.png")
    assert ("morado", "Morado") in cat_choices()  # los gatos siguen igual


def test_manifiesto_sin_reposo_o_roto_no_es_mascota(tmp_path: Path) -> None:
    _manifiesto(tmp_path, {"bailar": {"cuadros": ["b1"]}})
    assert cargar_mascota(tmp_path) is None
    (tmp_path / "mascota.json").write_text("{no json", encoding="utf-8")
    assert cargar_mascota(tmp_path) is None


def test_cuadros_que_faltan_o_escapan_se_descartan(tmp_path: Path) -> None:
    _manifiesto(tmp_path, {"reposo": {"cuadros": ["r1"]}, "pensar": {"cuadros": []}})
    datos = json.loads((tmp_path / "mascota.json").read_text())
    datos["estados"]["bailar"] = {"cuadros": ["no-existe.png", "../r1"]}
    datos["estados"]["volar"] = {"cuadros": ["r1"]}
    (tmp_path / "mascota.json").write_text(json.dumps(datos))
    mascota = cargar_mascota(tmp_path)
    assert mascota is not None and set(mascota.estados) == {REPOSO}


# -- animador -----------------------------------------------------------------

def test_reposo_espera_quieto_y_luego_se_mueve(simple) -> None:
    a = AnimadorMascota(simple)
    assert a.actualizar(0) == ("r1", 1000)
    assert a.actualizar(1000) == ("r1", 100)
    assert a.actualizar(1150) == ("r2", 50)
    assert a.actualizar(1200)[0] == "r1"  # vuelve a la pausa


def test_teclear_avanza_por_tecla_y_se_queda_un_rato(simple) -> None:
    a = AnimadorMascota(simple)
    a.tecla(0)
    assert a.actualizar(0) == ("t1", TECLEO_MS)
    a.tecla(100)
    assert a.actualizar(100)[0] == "t2"
    assert a.estado == TECLEAR
    assert a.actualizar(100 + TECLEO_MS)[0] == "r1" and a.estado == REPOSO


def test_prioridades_teclear_pensar_bailar(simple) -> None:
    a = AnimadorMascota(simple)
    a.musica = True
    a.actualizar(0)
    assert a.estado == BAILAR
    a.pensando = True
    a.actualizar(10)
    assert a.estado == PENSAR  # la IA trabajando gana a la música
    a.tecla(20)
    a.actualizar(20)
    assert a.estado == TECLEAR
    a.actualizar(20 + TECLEO_MS)
    assert a.estado == PENSAR


def test_caricia_se_ve_una_vez_y_vuelve(simple) -> None:
    a = AnimadorMascota(simple)
    a.musica = True
    assert a.disparar(CARICIA, 0)
    assert a.actualizar(0) == ("c1", 100)
    assert a.actualizar(150) == ("c2", 50)
    assert a.actualizar(200)[0] in ("b1", "b2") and a.estado == BAILAR


def test_otra_caricia_vuelve_a_empezar(simple) -> None:
    a = AnimadorMascota(simple)
    a.disparar(CARICIA, 0)
    a.actualizar(150)
    a.disparar(CARICIA, 150)
    assert a.actualizar(150)[0] == "c1"


def test_la_despedida_no_la_interrumpe_nada_y_se_queda(simple) -> None:
    a = AnimadorMascota(simple)
    assert a.disparar(DESPEDIR, 0)
    assert not a.disparar(CARICIA, 10)
    a.tecla(20)
    assert a.actualizar(20)[0] == "d1"
    assert a.actualizar(10_000) == ("d2", None)
    assert a.estado == DESPEDIR


def test_una_caricia_no_tapa_el_saludo(simple) -> None:
    a = AnimadorMascota(simple)
    a.disparar(SALUDAR, 0)
    assert not a.disparar(CARICIA, 50)
    assert a.actualizar(50)[0] == "s1"
    assert a.disparar(CARICIA, 250)  # el saludo ya terminó


def test_estado_que_la_mascota_no_tiene_se_salta(tmp_path: Path) -> None:
    _manifiesto(tmp_path, {"reposo": {"cuadros": ["r1"]}})
    a = AnimadorMascota(cargar_mascota(tmp_path))
    a.musica = a.pensando = True
    a.tecla(0)
    assert not a.disparar(SALUDAR, 0)
    assert a.actualizar(0) == ("r1", None)


# -- señales ------------------------------------------------------------------

def test_motores_locales_por_nombre_de_proceso() -> None:
    assert es_motor_local("ollama\n") and es_motor_local("ollama_llama_se")
    assert es_motor_local("llama-server") and es_motor_local("aidycai")
    assert not es_motor_local("claude") and not es_motor_local("firefox")


def test_carpetas_de_conversaciones(tmp_path: Path) -> None:
    import datetime

    (tmp_path / ".claude/projects/-home-x").mkdir(parents=True)
    (tmp_path / ".claude/projects/notas.txt").write_text("")
    hoy = datetime.date(2026, 12, 22)
    (tmp_path / ".codex/sessions/2026/12/22").mkdir(parents=True)
    assert carpetas_de_conversaciones(tmp_path, hoy) == (
        tmp_path / ".claude/projects/-home-x",
        tmp_path / ".codex/sessions/2026/12/22",
    )
    assert carpetas_de_conversaciones(tmp_path / "nadie", hoy) == ()


def _stat(pid: int, comm: str, utime: int, stime: int) -> str:
    resto = ["S", "1"] + ["0"] * 9 + [str(utime), str(stime)] + ["0"] * 10
    return f"{pid} ({comm}) " + " ".join(resto)


def test_cpu_de_un_modelo_local_cuenta_como_trabajo(tmp_path: Path) -> None:
    proc = tmp_path / "proc"
    (proc / "41").mkdir(parents=True)
    (proc / "41/comm").write_text("ollama_llama_se\n")
    (proc / "41/stat").write_text(_stat(41, "ollama_llama_se", 100, 0))
    (proc / "42").mkdir()
    (proc / "42/comm").write_text("firefox\n")
    vigia = VigiaIA(lambda _o: None, proc=proc, home=tmp_path)
    vigia._listar()
    assert vigia._pids == {41}
    assert not vigia.medir_cpu(0)  # primera medición: solo la base
    hz = vigia._hz
    (proc / "41/stat").write_text(_stat(41, "ollama_llama_se", 100 + hz * 3 // 10, 0))  # 10 %
    assert not vigia.medir_cpu(3)
    (proc / "41/stat").write_text(_stat(41, "ollama_llama_se", 100 + hz * 3 // 10 + hz * 3, 0))  # 100 %
    assert vigia.medir_cpu(6)


def test_pista_avisa_una_sola_vez(tmp_path: Path) -> None:
    cambios: list[bool] = []
    vigia = VigiaIA(cambios.append, proc=tmp_path, home=tmp_path)
    vigia.pista(1.0)
    vigia.pista(2.0)
    assert cambios == [True] and vigia.ocupada
    vigia.detener()
    assert cambios == [True, False]


def test_saludo_solo_la_primera_vez_de_la_sesion(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    assert primer_inicio_de_sesion("prueba-saludo")
    assert not primer_inicio_de_sesion("prueba-saludo")
    monkeypatch.delenv("XDG_RUNTIME_DIR")
    assert not primer_inicio_de_sesion("otra")


# -- widget -------------------------------------------------------------------

@pytest.fixture
def robot_widget(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    host = Gtk.Box()
    bus = EventBus()
    frames: list[int] = []
    bus.subscribe("keyboard_cat_frame", lambda *_a: frames.append(1))
    cat = KeyboardCatWidget(bus, host)
    cat.set_style("robot")
    yield cat, bus, frames
    cat.destroy()
    host.destroy()


def _estado(cat) -> str:
    return cat._animador.estado


def test_el_widget_muestra_el_robot_en_reposo(robot_widget) -> None:
    cat, _bus, frames = robot_widget
    assert cat._mascota is not None and frames
    assert cat._mascota_file == ROBOT / "bailar_1.png"
    assert cat._shown_pixbuf is cat._standy is not None
    assert not cat._typing


def test_teclas_teclean_y_clics_no(robot_widget) -> None:
    cat, bus, _frames = robot_widget
    bus.emit(KEYBOARD_ACTIVITY, {"kind": KEY_PRESS, "code": BTN_LEFT})
    assert _estado(cat) == REPOSO
    bus.emit(KEYBOARD_ACTIVITY, {"kind": KEY_PRESS, "code": 30})
    bus.emit(KEYBOARD_ACTIVITY, {"kind": KEY_RELEASE, "code": 30})
    assert _estado(cat) == TECLEAR
    assert cat._mascota_file.name.startswith("teclear_")


def test_musica_ia_caricia_paseo_y_despedida(robot_widget) -> None:
    cat, _bus, _frames = robot_widget
    cat._on_media(SimpleNamespace(players=(SimpleNamespace(status="playing"),)))
    assert _estado(cat) == BAILAR
    cat._on_ia(True)
    assert _estado(cat) == PENSAR
    cat._on_ia(False)
    cat.pet()
    assert _estado(cat) == CARICIA
    ws = lambda i: SimpleNamespace(workspaces=(SimpleNamespace(id=i, active=True, is_special=False),))
    cat._on_workspace(ws(1))
    assert _estado(cat) == CARICIA  # el primer escritorio no es un cambio
    cat._on_apagado()
    assert _estado(cat) == DESPEDIR
    cat._on_workspace(ws(2))
    assert _estado(cat) == DESPEDIR


def test_volver_a_un_gato_quita_la_mascota(robot_widget) -> None:
    cat, _bus, _frames = robot_widget
    cat.set_style("morado")
    assert cat._mascota is None and cat._animador is None and cat._mascota_file is None
    cat.pet()  # un gato normal solo mueve la cola
    assert cat._burst_left > 0


def test_la_barra_qt_recibe_el_cuadro_de_la_mascota(robot_widget) -> None:
    from shell.qt.host.bar import QtBarHost

    cat, _bus, _frames = robot_widget
    bar = QtBarHost.__new__(QtBarHost)
    bar.shell = SimpleNamespace(keyboard_cat_widget=cat)
    payload = bar._cat_payload()
    assert payload["source"] == (ROBOT / "bailar_1.png").as_uri()
    assert payload["floor"] == 1.0 and payload["typing"] is False


def test_cambiar_el_alto_de_la_barra_redibuja_el_mismo_cuadro(robot_widget) -> None:
    cat, _bus, frames = robot_widget
    antes = cat._shown_pixbuf
    frames.clear()
    cat._reload_pixbufs(30)
    cat._show_standy()
    assert cat._shown_pixbuf is not antes and cat._shown_pixbuf.get_height() <= 30
    assert not frames  # Qt recibe el mismo archivo: nada que enviar
