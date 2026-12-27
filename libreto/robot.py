"""Lo que el robot de AidyC (solo de este fork) necesita para pasear y para el scratch.

    python3 libreto/robot.py shell/assets/cat/keyboard/robot

Sus cuadros son imágenes, no dibujos de ``gatolib``. ``transformar`` recorta los que ya
hay: el cuerpo se pliega dentro del casco y sale estirado, andando. Se ejecuta una sola
vez: con 4 cuadros en ``caminar`` (el bucle), los corre al 4-7 y pone delante los 3.
``alternar`` va después, también una sola vez: en esos 4 adelanta siempre la misma pierna,
así que deja tres (la levanta, apoya el talón, planta el pie) y añade los tres reflejados.
``zarpa`` dibuja su brazo para ``qml/stage/Claw.qml``.
"""
import sys
from pathlib import Path
from PyQt6.QtCore import QRect, QRectF, Qt
from PyQt6.QtGui import QImage, QPainter, QPainterPath

CUELLO, TOBILLO, LADO = 65, 104, 128      # dónde acaba el casco y dónde empiezan las botas


def pieza(p, im, arriba, abajo, y, alto=None):
    p.drawImage(QRect(0, y, LADO, alto or abajo - arriba), im, QRect(0, arriba, LADO, abajo - arriba))


def cuadro(im, baja):
    """``im`` con el casco ``baja`` px más abajo (o más arriba) y el cuerpo encogido debajo."""
    out = QImage(LADO, LADO, QImage.Format.Format_ARGB32); out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out); p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    alto = TOBILLO - CUELLO - baja
    if alto > 9: pieza(p, im, CUELLO, TOBILLO, CUELLO + baja, alto)
    pieza(p, im, TOBILLO, LADO, TOBILLO)
    pieza(p, im, 0, CUELLO, baja); p.end()
    return out


def transformar(raiz):
    bucle = sorted((raiz / "caminar").glob("*.png"), key=lambda f: int(f.stem))
    if len(bucle) != 4: sys.exit(f"caminar tiene {len(bucle)} cuadros; se esperaban los 4 del bucle")
    quieto, anda = QImage(str(raiz / "idle/1.png")), QImage(str(bucle[0]))
    for f in reversed(bucle): f.rename(f.with_name(f"{int(f.stem) + 3}.png"))
    for n, im in enumerate((cuadro(quieto, 14), cuadro(quieto, 34), cuadro(anda, -7)), 1):
        im.save(str(raiz / f"caminar/{n}.png"))


# cuadro -> centro del cuerpo, y centro y radios del letrero del pecho
PASOS = {4: (64, 70, 78, 9, 7), 5: (64, 71, 78, 8, 7), 7: (65, 68, 78, 9, 7)}
BARBILLA = 67


def paso(im, eje, x, y, rx, ry, espejo, baja):
    """El cuadro centrado en su cuerpo; en ``espejo``, con la otra pierna. La cara y el letrero nunca se reflejan."""
    out = QImage(LADO, LADO, QImage.Format.Format_ARGB32); out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out); p.setRenderHint(QPainter.RenderHint.Antialiasing)
    abajo = QRect(0, BARBILLA, LADO, LADO - BARBILLA)
    if espejo:
        p.save(); p.translate(128, 0); p.scale(-1, 1); p.drawImage(QRect(eje - 64, BARBILLA, LADO, LADO - BARBILLA).translated(2 * (64 - eje), 0), im, abajo); p.restore()
        cx = 128 - (x + 64 - eje); ovalo = QPainterPath(); ovalo.addEllipse(QRectF(cx - rx, y - ry, 2 * rx, 2 * ry))
        p.save(); p.setClipPath(ovalo); p.drawImage(cx - x, 0, im); p.restore()
    else: p.drawImage(QRect(64 - eje, BARBILLA, LADO, LADO - BARBILLA), im, abajo)
    p.drawImage(QRect(64 - eje, baja, LADO, BARBILLA), im, QRect(0, 0, LADO, BARBILLA)); p.end()
    return out


def alternar(raiz):
    if len(list((raiz / "caminar").glob("*.png"))) != 7: sys.exit("caminar no tiene los 7 cuadros de transformar")
    ims = {n: QImage(str(raiz / f"caminar/{n}.png")) for n in PASOS}
    n = 4
    for espejo in (False, True):
        for (cual, medidas), baja in zip(PASOS.items(), (0, 1, 0)):
            paso(ims[cual], *medidas, espejo, baja).save(str(raiz / f"caminar/{n}.png")); n += 1


def zarpa(raiz):
    crema, menta, coral, linea = "#E9D9C3", "#8DBB9B", "#E8785A", "#3A4A44"
    dedos = "".join(
        f'<g transform="rotate({g} {x} 96)"><path d="M{x-7} 48 Q{x} 26 {x+2} 6 Q{x+9} 28 {x+7} 48 Z" fill="#FFF6E4"/>'
        f'<rect x="{x-12}" y="44" width="24" height="56" rx="11" fill="{crema}"/><path d="M{x-11} 72 H{x+11}"/></g>'
        for x, g in ((32, -10), (54, -3), (78, 3), (100, 10)))
    (raiz / "zarpazo").mkdir(exist_ok=True)
    (raiz / "zarpazo/1.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="132" height="760" viewBox="0 0 132 760">'
        f'<g stroke="{linea}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round">'
        f'<rect x="42" y="190" width="48" height="600" fill="{crema}"/><path d="M42 330 H90 M42 350 H90 M42 560 H90 M42 580 H90" fill="none"/>'
        f'{dedos}<rect x="20" y="84" width="92" height="82" rx="26" fill="{crema}"/>'
        f'<circle cx="66" cy="124" r="19" fill="#0B4A45"/><circle cx="66" cy="124" r="8" fill="#6FF0D0" stroke="none"/>'
        f'<rect x="30" y="160" width="72" height="44" rx="14" fill="{menta}"/><path d="M46 182 H86" stroke="{coral}" stroke-width="8"/></g></svg>\n')


if __name__ == "__main__":
    raiz = Path(sys.argv[1]); transformar(raiz); alternar(raiz); zarpa(raiz)
