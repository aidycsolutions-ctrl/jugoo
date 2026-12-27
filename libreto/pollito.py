"""El pollito: sale de tres vídeos con fondo blanco, no de piezas de ``gatolib``.

    python3 libreto/pollito.py <carpeta con los vídeos> shell/assets/cat/keyboard/pollito

``polloyurle1.mp4`` (H) es el huevo que se abre, ``pollo3.mp4`` (N) el pollito aleteando
en el cascarón y ``pollo2.mp4`` (F) el pollito que sale del nido, corre y salta; nueve cuadros cada
uno. Se quita el fondo, se alinean por el nido y se guardan como PNG de 128 px.
Necesita ffmpeg, Pillow y numpy.
"""
import math, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

VIDEOS = {'H': 'polloyurle1.mp4', 'N': 'pollo3.mp4', 'F': 'pollo2.mp4'}
LADO, SALIDA = 400, 128
# vídeo -> escala, x del centro y altura del suelo en el original: el nido queda siempre en el mismo sitio
SITIO = {'H': (1, 211, 377), 'N': (.97, 208, 398), 'F': (.92, 212, 379)}
# Cada cuadro: vídeo, número y, si hace falta, «s» suelto (sin nido, césped ni marcas) y «e» en espejo.
# «P» es un paso pintado: el cuerpo de F4 con patas nuevas.
ESTADOS = {
    'idle': 'N1 N2 N5 N2',
    'teclear': 'N6 N1 N3 N9',
    'saludar': 'H1 H2 H3 H4 H5 H6 H7 H8 H9',          # nace
    'despedir': 'H8 H9 H7 H6 H5 H4 H1',               # se encierra otra vez en el huevo, y ahí se queda
    'pensar': 'H4 H5 H6 H7 H6 H5',                    # se asoma y se esconde, sin final
    'caricia': 'N3 N4 N5 N4',
    # los 3 primeros salen del nido (al parar se ven al revés); el resto es el bucle, ver PASO
    'caminar': 'F1 F2 F3 P0 P1 P2 P3 P4 P5',
    'bailar': 'F3s F2s F3se F2se',                    # par = golpe, arriba
}

# En los cuadros de correr del vídeo va siempre la misma pata delante. Aquí cada una recorre estas seis
# posturas y la otra va tres por detrás: (avance, altura, giro del pie). 0-2 apoyada, hacia atrás; 3-5 en el aire.
PASO = ((56, 0, 24), (4, 0, 0), (-50, 17, -34), (-62, 40, -62), (-4, 38, -22), (50, 20, 16))
SUBE = (0, 9, 4)                         # el cuerpo: más alto al pasar una pata junto a la otra
CADERAS = ((204, 270), (226, 270))       # la de cerca y la de lejos, en F4
PISA = 365                               # suelo del paso: patas algo más largas que en el vídeo, para que se vean


def zonas(m):
    """Etiqueta las zonas conectadas de ``m``: propaga el máximo por filas y columnas hasta que no cambia."""
    e = np.where(m, np.arange(1, m.size+1).reshape(m.shape), 0)
    while True:
        antes = e.copy()
        for t in (e, e.T):
            for s in (t, t[:, ::-1]):
                for i in range(1, s.shape[1]):
                    s[:, i] = np.where((s[:, i] > 0) & (s[:, i-1] > 0), np.maximum(s[:, i], s[:, i-1]), s[:, i])
        if (antes == e).all(): return e


def grandes(m, minimo):
    e = zonas(m); n = np.bincount(e.ravel()); n[0] = 0
    return (n >= minimo)[e]


def recorta(im):
    """Fondo blanco fuera. Los brillos de los ojos son blancos también: solo se quitan las zonas grandes."""
    a = np.asarray(im.convert('RGB')).astype(float)
    fondo = np.median(np.concatenate([a[:6].reshape(-1, 3), a[:, :6].reshape(-1, 3)]), 0)
    falta = np.clip((fondo-a)/fondo, 0, 1).max(2)          # cuánto le falta para ser fondo
    blanco = grandes(falta < .07, 60)
    # solo el borde es translúcido: por dentro la acuarela clara sigue opaca
    borde = np.asarray(Image.fromarray(blanco).convert('L').filter(ImageFilter.MaxFilter(7))) > 0
    alfa = np.where(borde, np.clip((falta-.05)/.45, 0, 1), 1.0); alfa[blanco] = 0
    color = np.clip((a-fondo*(1-alfa[..., None]))/np.maximum(alfa[..., None], .05), 0, 255)
    return np.dstack([color, alfa*255])


def suelta(a):
    """Solo el pollito: fuera lo verde, lo azul y, junto al suelo, lo que no sea naranja como las patas."""
    r, g, b, alfa = np.moveaxis(a, 2, 0)
    alto = np.arange(a.shape[0])[:, None]
    verde = (g >= r*.98) & (g > b+12) & (r < 225)
    fuera = (verde | (b > r+8)) & (alto > 200) | (alto > 372)      # 372: raya de recorte del vídeo
    fuera |= (alto > 300) & (r-g < 45) | (alto > 240) & (a[..., :3].max(2)-a[..., :3].min(2) < 90)
    a = a.copy(); a[fuera, 3] = 0
    a[..., 3] *= grandes(a[..., 3] > 25, 3000)
    return a


def pata(lienzo, cadera, postura, lejos):
    """Una pata con tres dedos: cada trazo, primero más ancho en oscuro y encima el naranja."""
    k = 4; avance, altura, giro = postura; x, y = cadera
    tx, ty = x+avance, PISA-15-altura                                       # talón
    rx, ry = (x+tx)/2-9-altura*.25, (y+ty)/2+2                              # la rodilla de un pájaro dobla hacia atrás
    pie = [(tx+l*math.cos(math.radians(giro+d)), ty-l*math.sin(math.radians(giro+d))) for d, l in ((30, 33), (-9, 31), (10, 39))]
    trazos = [([(x, y), (rx, ry), (tx, ty)], 13)]+[([(tx, ty), p], 11) for p in pie]
    borde, color, luz = (('#8F2F05', '#C4480A', '#CF5A16') if lejos else ('#C2470A', '#F2660F', '#FF8B33'))
    d = ImageDraw.Draw(lienzo)
    for tinta, mas in ((borde, 5), (color, 0), (luz, -8)):
        for puntos, ancho in trazos:
            w = (ancho+mas)*k; q = [(a*k, b*k) for a, b in puntos]
            d.line(q, tinta, round(w), joint='curve')
            for a, b in q: d.ellipse((a-w/2, b-w/2, a+w/2, b+w/2), tinta)


def paso(video, n):
    a = suelta(recorta(video[3])); alto, ancho = a.shape[:2]
    y = np.arange(alto)[:, None]
    a[(y > 272) & (a[..., 0]-a[..., 1] > 105) | (y > 287), 3] = 0          # sin sus patas
    a[(y > 225) & (np.arange(ancho) < 150) & ((a[..., 3] < 200) | (a[..., 0] < 190)), 3] = 0     # resto de las rayas azules
    a[..., 3] *= grandes(a[..., 3] > 25, 3000)
    sube, ladeo = SUBE[n % 3], (2.5, 0, -1.5)[n % 3]*(1 if n < 3 else -1)
    cuerpo = Image.fromarray(a.round().astype('uint8'), 'RGBA').convert('RGBa').rotate(
        ladeo, Image.Resampling.BICUBIC, center=(215, 270), translate=(0, -sube)).convert('RGBA')
    patas = Image.new('RGBA', (ancho*4, alto*4), (242, 102, 15, 0))
    for lado in (1, 0):
        x, cy = CADERAS[lado]
        pata(patas, (x, cy-sube), PASO[(n+3*lado) % 6], lado)
    im = patas.convert('RGBa').resize((ancho, alto), Image.Resampling.LANCZOS).convert('RGBA')
    im.alpha_composite(cuerpo)
    return np.asarray(im).astype(float)


def cuadro(videos, clave):
    v, n, como = clave[0], int(clave[1]), clave[2:]
    escala, cx, suelo = SITIO['F' if v == 'P' else v]
    a = paso(videos['F'], n) if v == 'P' else recorta(videos[v][n-1])
    if v == 'P': suelo = PISA
    if 's' in como:                       # al bailar, de cada cuadro interesa el pollito: centrado y con su salto
        a = suelta(a); escala = 1.1
        xs = np.where(a[..., 3].max(0) > 60)[0]; cx = (xs[0]+xs[-1])/2; suelo = {2: 353, 3: 348}[n]
    im = Image.fromarray(a.round().astype('uint8'), 'RGBA')
    # premultiplicado al reducir: sin halo del color de fondo
    im = im.convert('RGBa').transform((LADO, LADO), Image.Transform.AFFINE,
        (1/escala, 0, cx-LADO/2/escala, 0, 1/escala, suelo-LADO/escala), Image.Resampling.BICUBIC)
    im = im.resize((SALIDA, SALIDA), Image.Resampling.LANCZOS).convert('RGBA')
    return im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if 'e' in como else im


def zarpa(carpeta):
    """Su pata, para ``qml/stage/Claw.qml``: tres dedos con uña y la caña muy larga."""
    naranja, borde = '#F47A1C', '#B8440C'
    dedos = ''.join(f'<g transform="rotate({g} 66 150)"><path d="M58 40 Q64 20 66 4 Q70 20 74 40 Z" fill="#FFF6E4"/>'
                    f'<rect x="52" y="34" width="28" height="126" rx="14" fill="{naranja}"/>'
                    '<path d="M57 78 H75 M57 104 H75"/></g>' for g in (-24, 24, 0))
    anillos = ' '.join(f'M50 {y} H82' for y in range(210, 760, 44))
    (carpeta/'zarpazo').mkdir(parents=True, exist_ok=True)
    (carpeta/'zarpazo/1.svg').write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="132" height="760" viewBox="0 0 132 760">'
        f'<g stroke="{borde}" stroke-width="5" stroke-linejoin="round" stroke-linecap="round">'
        f'<rect x="48" y="140" width="36" height="640" rx="12" fill="{naranja}"/><path d="{anillos}" fill="none"/>{dedos}</g></svg>\n')


def principal(origen, carpeta):
    videos = {}
    with tempfile.TemporaryDirectory() as tmp:
        for v, nombre in VIDEOS.items():
            subprocess.run(['ffmpeg', '-v', 'error', '-i', str(origen/nombre), '-fps_mode', 'passthrough', f'{tmp}/{v}%d.png'], check=True)
            videos[v] = [Image.open(f'{tmp}/{v}{i}.png').copy() for i in range(1, 10)]
    hechos = {}
    for estado, claves in ESTADOS.items():
        (carpeta/estado).mkdir(parents=True, exist_ok=True)
        for viejo in (carpeta/estado).glob('*.png'): viejo.unlink()
        for i, clave in enumerate(claves.split(), 1):
            if clave not in hechos: hechos[clave] = cuadro(videos, clave)
            hechos[clave].save(carpeta/estado/f'{i}.png', optimize=True)
    zarpa(carpeta)


if __name__ == '__main__': principal(Path(sys.argv[1]), Path(sys.argv[2]))
