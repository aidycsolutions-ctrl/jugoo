"""Mascotas con estados: una carpeta con ``mascota.json`` y sus cuadros.

Los gatos de siempre son tres SVG (reposo y dos patas). Una mascota trae un
``mascota.json`` que dice qué cuadros usa cada estado::

    {
      "nombre": "Robot AidyC",
      "estados": {
        "reposo":  {"cuadros": ["reposo_1.png", "reposo_2.png"], "ms": 700, "pausa_ms": 9000},
        "teclear": {"cuadros": ["teclear_1.png", "teclear_2.png"]},
        "bailar":  {"cuadros": ["bailar_1.png", "bailar_2.png"], "ms": 320},
        ...
      }
    }

``cuadros`` va en el orden en que se ven (se puede repetir un archivo). Cada
estado es opcional salvo ``reposo``; si falta uno, la mascota sigue con el
siguiente en prioridad. Para añadir una mascota basta su carpeta en
``assets/cat/keyboard/``: aparece sola en el selector de Configuración.

``AnimadorMascota`` decide qué cuadro toca a partir de marcas de tiempo, sin
temporizadores propios: quien lo usa pregunta ``actualizar(ahora)`` y recibe
el cuadro y cuánto falta para el siguiente cambio (``None`` = quieto). Así
solo hay un temporizador, y solo mientras algo se mueve.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path

MANIFIESTO = "mascota.json"

REPOSO = "reposo"
TECLEAR = "teclear"
BAILAR = "bailar"
PENSAR = "pensar"
CAMINAR = "caminar"
SALUDAR = "saludar"
DESPEDIR = "despedir"
CARICIA = "caricia"

# Estados que se reproducen una vez al dispararse; los demás duran mientras su
# condición se cumpla (música, IA trabajando, tecleo).
UNA_VEZ = (SALUDAR, DESPEDIR, CARICIA, CAMINAR)
# De mayor a menor: la despedida no la interrumpe nada; el reposo es el fondo.
PRIORIDAD = (DESPEDIR, SALUDAR, CARICIA, TECLEAR, PENSAR, BAILAR, CAMINAR, REPOSO)

ETIQUETAS = {
    REPOSO: "",
    TECLEAR: "tecleando",
    BAILAR: "bailando",
    PENSAR: "pensando",
    CAMINAR: "caminando",
    SALUDAR: "saludando",
    DESPEDIR: "despidiéndose",
    CARICIA: "feliz",
}

# El tecleo dura esto tras la última tecla: entre tecla y tecla la mascota
# sigue frente al teclado en vez de parpadear al reposo.
TECLEO_MS = 1_200
_MS_POR_DEFECTO = 300
_MS_MINIMO = 40


@dataclass(frozen=True)
class Estado:
    cuadros: tuple[str, ...]
    ms: int = _MS_POR_DEFECTO
    # Tras recorrer los cuadros, quieto en el primero este tiempo (0 = seguido).
    pausa_ms: int = 0
    # Solo despedida: se queda en el último cuadro en vez de terminar.
    mantener: bool = False

    @property
    def duracion_ms(self) -> int:
        return len(self.cuadros) * self.ms


@dataclass(frozen=True)
class Mascota:
    carpeta: Path
    nombre: str
    estados: dict[str, Estado] = field(default_factory=dict)

    def archivos(self) -> tuple[str, ...]:
        vistos: dict[str, None] = {}
        for estado in self.estados.values():
            for nombre in estado.cuadros:
                vistos.setdefault(nombre, None)
        return tuple(vistos)

    @property
    def reposo(self) -> str:
        return self.estados[REPOSO].cuadros[0]

    def tiene(self, estado: str) -> bool:
        return estado in self.estados


def es_mascota(carpeta: Path) -> bool:
    return (carpeta / MANIFIESTO).is_file()


def cargar_mascota(carpeta: Path) -> Mascota | None:
    """La mascota de esa carpeta, o ``None`` si no hay manifiesto válido.

    Un cuadro que no existe se descarta; un estado sin cuadros, también. Sin
    reposo no hay mascota (la carpeta se trata como un gato normal).
    """
    try:
        datos = json.loads((carpeta / MANIFIESTO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(datos, dict) or not isinstance(datos.get("estados"), dict):
        return None
    estados: dict[str, Estado] = {}
    for nombre, valor in datos["estados"].items():
        if nombre not in PRIORIDAD or not isinstance(valor, dict):
            continue
        cuadros = tuple(
            str(c) for c in valor.get("cuadros") or ()
            if isinstance(c, str) and "/" not in c and (carpeta / c).is_file()
        )
        if not cuadros:
            continue
        estados[nombre] = Estado(
            cuadros=cuadros,
            ms=max(_MS_MINIMO, _entero(valor.get("ms"), _MS_POR_DEFECTO)),
            pausa_ms=max(0, _entero(valor.get("pausa_ms"), 0)),
            mantener=nombre == DESPEDIR,
        )
    if REPOSO not in estados:
        return None
    nombre = str(datos.get("nombre") or "").strip() or carpeta.name.replace("_", " ").capitalize()
    return Mascota(carpeta=carpeta, nombre=nombre, estados=estados)


def _entero(valor: object, defecto: int) -> int:
    try:
        return int(valor)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return defecto


class AnimadorMascota:
    """Elige estado y cuadro según lo que pasa; el tiempo lo da quien llama."""

    def __init__(self, mascota: Mascota) -> None:
        self.mascota = mascota
        self.musica = False
        self.pensando = False
        self._teclas = 0
        self._tecleo_hasta = -1
        self._puntual: str | None = None
        self._puntual_desde = 0
        self._estado = ""
        self._desde = 0

    @property
    def estado(self) -> str:
        return self._estado

    def tecla(self, ahora: int) -> None:
        """Una tecla (no clic): siguiente cuadro de tecleo."""
        if not self.mascota.tiene(TECLEAR):
            return
        self._teclas += 1
        self._tecleo_hasta = ahora + TECLEO_MS

    def disparar(self, estado: str, ahora: int) -> bool:
        """Saludo, despedida, caricia o paseo: se ve una vez y vuelve.

        Nada interrumpe la despedida; uno de menor prioridad no corta a otro
        que se está viendo (una caricia no tapa el saludo).
        """
        if estado not in UNA_VEZ or not self.mascota.tiene(estado):
            return False
        actual = self._puntual_vigente(ahora)
        if actual is not None and actual != estado and PRIORIDAD.index(actual) < PRIORIDAD.index(estado):
            return False
        if actual == DESPEDIR:
            return False
        self._puntual = estado
        self._puntual_desde = ahora
        return True

    def _puntual_vigente(self, ahora: int) -> str | None:
        nombre = self._puntual
        if nombre is None:
            return None
        estado = self.mascota.estados[nombre]
        if not estado.mantener and ahora - self._puntual_desde >= estado.duracion_ms:
            self._puntual = None
            return None
        return nombre

    def _elegir(self, ahora: int) -> str:
        puntual = self._puntual_vigente(ahora)
        activos = {
            TECLEAR: ahora < self._tecleo_hasta,
            PENSAR: self.pensando,
            BAILAR: self.musica,
        }
        for nombre in PRIORIDAD:
            if not self.mascota.tiene(nombre):
                continue
            if nombre == puntual or activos.get(nombre) or nombre == REPOSO:
                return nombre
        return REPOSO

    def actualizar(self, ahora: int) -> tuple[str, int | None]:
        """(archivo del cuadro, ms hasta el próximo cambio o ``None``)."""
        nombre = self._elegir(ahora)
        if nombre != self._estado:
            self._estado = nombre
            self._desde = ahora
        estado = self.mascota.estados[nombre]
        cuadros = estado.cuadros
        if nombre == TECLEAR:
            return cuadros[(self._teclas - 1) % len(cuadros)], max(1, self._tecleo_hasta - ahora)
        if nombre in UNA_VEZ:
            # Vigente (si no, _elegir no lo habría escogido): por su propio reloj,
            # que vuelve a empezar si se dispara otra vez.
            indice = max(0, ahora - self._puntual_desde) // estado.ms
            if indice >= len(cuadros):
                return cuadros[-1], None  # despedida: se queda de espaldas
            return cuadros[indice], estado.ms - (ahora - self._puntual_desde) % estado.ms
        if len(cuadros) == 1:
            return cuadros[0], None
        # Primero la pausa quieta en el primer cuadro, luego el recorrido.
        ciclo = estado.pausa_ms + estado.duracion_ms
        t = max(0, ahora - self._desde) % ciclo
        if t < estado.pausa_ms:
            return cuadros[0], estado.pausa_ms - t
        t -= estado.pausa_ms
        return cuadros[t // estado.ms], estado.ms - t % estado.ms
