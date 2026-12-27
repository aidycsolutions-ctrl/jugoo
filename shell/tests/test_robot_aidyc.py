"""El robot de AidyC (solo de este fork) usa las carpetas de estados de prime."""
from shell.servicios.teclado.gatos import ESTADOS, available_cats, cargar_gato, cat_dir
from shell.servicios.teclado.vigia_ia import es_motor_local


def test_the_robot_has_every_state_with_numbered_frames() -> None:
    assert "robot" in available_cats()
    robot = cargar_gato(cat_dir("robot"))
    for estado in ESTADOS:
        cuadros = robot.estados[estado]
        assert [c.name for c in cuadros] == [f"{i}.png" for i in range(1, len(cuadros) + 1)], estado
    assert len(robot.estados["teclear"]) > 2  # una animación, no dos patas


def test_aidycai_counts_as_a_local_model() -> None:
    assert es_motor_local("aidycai")


def test_the_robot_walks_with_both_legs() -> None:
    """The second half of the loop is the other stride, not the same leg again."""
    paso = cargar_gato(cat_dir("robot")).estados["caminar"][3:]
    assert len(paso) == 8 and len({c.read_bytes() for c in paso}) == 8
