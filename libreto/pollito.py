"""El pollito: sale de tres vídeos con fondo blanco, no de piezas de ``gatolib``.

    python3 libreto/pollito.py <carpeta con los vídeos> shell/assets/cat/keyboard/pollito

``polloyurle1.mp4`` (H) es el huevo que se abre, ``pollo3.mp4`` (N) el pollito aleteando
en el cascarón y ``pollo2.mp4`` (F) el pollito que sale, corre y vuela; nueve cuadros cada
uno. Se quita el fondo, se alinean por el nido y se guardan como PNG de 128 px.
Necesita ffmpeg, Pillow y numpy.
"""
import subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

VIDEOS = {'H': 'polloyurle1.mp4', 'N': 'pollo3.mp4', 'F': 'pollo2.mp4'}
LADO, SALIDA = 400, 128
# vídeo -> escala, x del centro y altura del suelo en el original: el nido queda siempre en el mismo sitio
SITIO = {'H': (1, 211, 377), 'N': (.97, 208, 398), 'F': (.92, 212, 379)}
CORRE = 335                              # suelo de los cuadros sin nido de F: la planta de las patas
# Cada cuadro: vídeo, número y, si hace falta, «s» suelto (sin nido, césped ni marcas) y «e» en espejo.
ESTADOS = {
    'idle': 'N1 N2 N5 N2',
    'teclear': 'N6 N1 N3 N9',
    'saludar': 'H1 H2 H3 H4 H5 H6 H7 H8 H9',          # nace
    'despedir': 'H8 H9 H7 H6 H5 H4 H1',               # se encierra otra vez en el huevo, y ahí se queda
    'pensar': 'H4 H5 H6 H7 H6 H5',                    # se asoma y se esconde, sin final
    'caricia': 'N3 N4 N5 N4',
    # los 3 primeros salen del nido (al parar se ven al revés); el resto es el bucle: corre, despega y aterriza
    'caminar': 'F1 F2 F3 F4c F5c F6c F4c F5c F6c F7c F8c F9c F8c F7c',
    'bailar': 'F3s F2s F3se F2se',                    # par = golpe, arriba
}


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


def suelta(a, marcas):
    """Solo el pollito: fuera lo verde y lo azul. Con ``marcas`` quedan las rayas de velocidad."""
    r, g, b, alfa = np.moveaxis(a, 2, 0)
    verde = (g >= r*.98) & (g > b+12) & (r < 225)
    azul = b > r+8
    alto = np.arange(a.shape[0])[:, None]
    fuera = verde & (alto > 200) | (alto > 372)            # 372: raya de recorte del vídeo
    # junto al suelo solo quedan las patas, que son naranjas; de paso se va el polvo, que en oscuro ensucia
    fuera |= (alto > 300) & (r-g < 45) & ~azul | (alto > 240) & (a[..., :3].max(2)-a[..., :3].min(2) < 90) & ~azul
    if not marcas: fuera |= azul & (alto > 200)
    a = a.copy(); a[fuera, 3] = 0
    a[..., 3] *= grandes(a[..., 3] > 25, 60 if marcas else 3000)
    return a


def cuadro(videos, clave):
    v, n, como = clave[0], int(clave[1]), clave[2:]
    a = recorta(videos[v][n-1]); escala, cx, suelo = SITIO[v]
    if como: a = suelta(a, 'c' in como); suelo = CORRE
    if 's' in como:                       # al bailar, de cada cuadro interesa el pollito: centrado y con su salto
        escala = 1.1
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
