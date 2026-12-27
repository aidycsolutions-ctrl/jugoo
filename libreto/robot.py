"""Lo que el robot de AidyC (solo de este fork) necesita para pasear y para el scratch.

    python3 libreto/robot.py shell/assets/cat/keyboard/robot

Sus cuadros son imágenes, no dibujos de ``gatolib``. ``transformar`` recorta los que ya
hay: el cuerpo se pliega dentro del casco y sale estirado, andando. Se ejecuta una sola
vez: con 4 cuadros en ``caminar`` (el bucle), los corre al 4-7 y pone delante los 3.
``caminar`` va después y se puede repetir: rehace del 3 en adelante con el robot de lado
(los originales pisan hacia el frente, siempre con la misma pierna). Necesita Pillow.
``zarpa`` dibuja su brazo para ``qml/stage/Claw.qml``.
"""
import math
import sys
from pathlib import Path
from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QImage, QPainter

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


# El paso se monta por piezas, de lado: el cuerpo de despedir/6, que ya mira a la derecha, y la bota derecha de idle/1.
CASCO = [(0, 0), (128, 0), (128, 66), (84, 70), (74, 71.5), (52, 71.5), (36, 67), (0, 60)]
TORSO = [(50, 72), (58, 70), (74, 70), (81, 73), (81, 80), (78.5, 84), (79, 91), (76, 97), (71, 100), (66, 100), (61, 97), (56, 93), (50, 91.5), (49, 86)]
BRAZO, HOMBRO = [(43, 72), (57, 72), (58, 80), (54, 87), (49, 88), (48.5, 101), (45.5, 104), (45, 109), (31, 109), (31, 84), (42, 80)], (50, 79)
BRAZO_LEJOS, HOMBRO_LEJOS = [(78, 79), (92, 82), (92, 107), (83, 107), (80, 103), (79, 90)], (80, 82)
BOTA, TOBILLO_X, SUELO = [(68, 103.5), (88, 103.5), (94, 116), (94, 128), (67, 128)], 79, 126.5
CADERA, CADERA_LEJOS = (61.5, 94), (66.5, 94)
# (avance, altura, giro de la bota): 0-4 en el suelo, del talón a la punta; 5-7 por el aire. La otra pierna, cuatro después.
PASO = ((17, 0, 18), (9, 0, 0), (0, 0, 0), (-9, 0, -4), (-17, 0, -24), (-14, 7, -32), (1, 9, -10), (14, 6, 14))
BAJA = (0, 1, -1, -1)                    # el cuerpo: se hunde al cargar el peso y sube al pasar
ALZA, K = 5, 4                           # piernas algo más largas que en reposo, para que haya zancada; y supermuestreo


def montar(raiz, n, salto=0):
    """El cuadro ``n`` del paso; ``salto``, el cuerpo más arriba con las botas aún en su sitio."""
    from PIL import Image, ImageDraw, ImageFilter
    grande = lambda ruta: Image.open(raiz / ruta).convert("RGBA").convert("RGBa").resize((LADO * K, LADO * K), Image.Resampling.BICUBIC)
    girado, quieto = grande("despedir/6.png"), grande("idle/1.png")

    def corta(im, puntos):
        m = Image.new("L", im.size); ImageDraw.Draw(m).polygon([(x * K, y * K) for x, y in puntos], 255)
        return Image.composite(im, Image.new("RGBa", im.size), m.filter(ImageFilter.GaussianBlur(K * .3)))

    def pon(im, giro=0, eje=(64, 64), dx=0, dy=0, luz=1.0):
        im = im.rotate(giro, Image.Resampling.BICUBIC, center=(eje[0] * K, eje[1] * K)).transform(
            im.size, Image.Transform.AFFINE, (1, 0, -dx * K, 0, 1, -dy * K), Image.Resampling.BICUBIC).convert("RGBA")
        if luz < 1:
            r, g, b, a = im.split(); im = Image.merge("RGBA", (*(c.point(lambda v: int(v * luz)) for c in (r, g, b)), a))
        out.alpha_composite(im)

    def pierna(cadera, fase, luz):
        avance, altura, giro = PASO[fase % 8]; x = cadera[0] + avance; mueve = x - TOBILLO_X
        eje = (70 if giro > 0 else 88, SUELO)                 # gira sobre el talón o sobre la punta
        rad = math.radians(giro); vx, vy = TOBILLO_X - eje[0], 105 - eje[1]
        tx, ty = eje[0] + vx * math.cos(rad) + vy * math.sin(rad) + mueve, eje[1] - vx * math.sin(rad) + vy * math.cos(rad) - altura
        d = ImageDraw.Draw(out); cx, cy = cadera[0], cadera[1] + arriba
        # el muslo: del borde en sombra al centro claro, como en los originales
        for ancho, color, corre in ((13, (128, 108, 92), 0), (11.6, (196, 174, 154), 0), (8.5, (222, 203, 184), .6), (4.5, (238, 222, 205), 1.4)):
            c = tuple(int(v * luz) for v in color) + (255,); w = ancho * K / 2
            d.line(((cx + corre) * K, cy * K, (tx + corre) * K, (ty - 1) * K), c, int(2 * w))
            d.ellipse(((cx + corre) * K - w, cy * K - w, (cx + corre) * K + w, cy * K + w), c)
        for radio, color, corre in ((6, (84, 76, 76), 0), (5, (132, 122, 122), -.3), (2.4, (182, 172, 170), -1.2)):      # la rodilla
            c = tuple(int(v * luz) for v in color) + (255,); d.ellipse(((tx - radio + corre) * K, (ty - radio + corre) * K, (tx + radio + corre) * K, (ty + radio + corre) * K), c)
        pon(bota, giro, eje, mueve, -altura, luz)

    out = Image.new("RGBA", (LADO * K, LADO * K)); bota = corta(quieto, BOTA)
    arriba = BAJA[n % 4] - ALZA - salto; vaiven = math.cos(2 * math.pi * n / 8)
    pon(corta(girado, BRAZO_LEJOS), 30 * vaiven, HOMBRO_LEJOS, 0, arriba, .86)
    pierna(CADERA_LEJOS, n + 4, .8)
    pierna(CADERA, n, 1)
    pon(corta(girado, TORSO), 0, dy=arriba)
    pon(corta(girado, BRAZO), -30 * vaiven, HOMBRO, 0, arriba)
    pon(corta(girado, CASCO), 1.5 * vaiven, (63, 71), .5, arriba + (1 if n % 4 == 1 else 0))
    return out.convert("RGBa").resize((LADO, LADO), Image.Resampling.LANCZOS).convert("RGBA")


def caminar(raiz):
    """Los 8 cuadros del paso (4-11) y el 3, que cae ya girado desde el salto."""
    cuadros = [montar(raiz, 2, salto=7)] + [montar(raiz, n) for n in range(8)]
    for n, im in enumerate(cuadros, 3): im.save(raiz / f"caminar/{n}.png", optimize=True)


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
    raiz = Path(sys.argv[1])
    if len(list((raiz / "caminar").glob("*.png"))) == 4: transformar(raiz)
    caminar(raiz); zarpa(raiz)
