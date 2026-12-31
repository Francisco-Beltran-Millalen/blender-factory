"""El dibujo del cuerpo: una figura vista de espaldas, como en el juego, así su derecha es la derecha de la pantalla.

Aquí sólo hay medidas y geometría, sin Blender: el alto es 1 y el suelo está en 0. Para cambiar la figura basta con tocar `PARTES`.
"""
import math

PASOS = 7          # puntos de cada media vuelta


def capsula(a, b, ancho_a, ancho_b):
    """Un miembro: dos puntas redondas de distinto ancho, unidas."""
    angulo = math.atan2(b[1] - a[1], b[0] - a[0])
    punta = lambda c, r, desde: [(c[0] + r * math.cos(desde + math.pi * k / PASOS), c[1] + r * math.sin(desde + math.pi * k / PASOS)) for k in range(PASOS + 1)]
    return punta(b, ancho_b, angulo - math.pi / 2) + punta(a, ancho_a, angulo + math.pi / 2)


def ovalo(centro, ancho, alto):
    return [(centro[0] + ancho * math.cos(math.pi * k / PASOS), centro[1] + alto * math.sin(math.pi * k / PASOS)) for k in range(2 * PASOS)]


def blando(puntos, veces=3):
    """Le redondea las esquinas a un polígono."""
    for _ in range(veces):
        puntos = [(p[0] * a + q[0] * b, p[1] * a + q[1] * b) for p, q in zip(puntos, puntos[1:] + puntos[:1]) for a, b in ((.8, .2), (.2, .8))]
    return puntos


def simetrico(mitad):
    """`mitad`: el lado derecho, de arriba a abajo."""
    return mitad + [(-x, y) for x, y in reversed(mitad)]


def al_otro_lado(formas):
    return [[(-x, y) for x, y in reversed(f)] for f in formas]


RODILLA = [ovalo((.089, .233), .037, .021)]
PIERNA = [capsula((.068, .425), (.085, .302), .050, .038), capsula((.090, .172), (.092, .088), .035, .021), blando([(.066, .058), (.116, .058), (.150, .002), (.060, .002)])]
HOMBRO = [ovalo((.174, .755), .032, .023)]
BRAZO = [capsula((.178, .690), (.212, .610), .034, .029), capsula((.224, .555), (.262, .478), .027, .020)]
MANO = [ovalo((.318, .420), .034, .030)]
X = .318           # por dónde pasa la espada, derecha hacia arriba en la mano derecha

# manija: sus formas. Ninguna se monta sobre otra
PARTES = {
    "cabeza": [ovalo((0, .920), .058, .076)],
    "cuello": [blando([(-.034, .834), (.034, .834), (.056, .794), (-.056, .794)], 2)],
    "pecho": [blando(simetrico([(.066, .784), (.136, .764), (.124, .650), (.088, .566)]))],
    "cadera": [blando(simetrico([(.090, .554), (.120, .486), (.066, .474), (.014, .424)]))],
    "hombro-der": HOMBRO, "hombro-izq": al_otro_lado(HOMBRO),
    "codo-der": BRAZO, "codo-izq": al_otro_lado(BRAZO),
    "palma-der": MANO, "muneca-izq": al_otro_lado([ovalo((.292, .425), .030, .034)]),
    "mano-der": [capsula((.272, .452), (.284, .436), .021, .021)],
    "rodilla-der": RODILLA, "rodilla-izq": al_otro_lado(RODILLA),
    "pie-der": PIERNA, "pie-izq": al_otro_lado(PIERNA),
    "espada-puno": [capsula((X, .372), (X, .342), .012, .017)],
    "espada": [blando([(X - .058, .478), (X + .058, .478), (X + .058, .460), (X - .058, .460)], 1),
               [(X - .015, .488), (X + .015, .488), (X + .014, .640), (X - .014, .640)], [(X - .013, .716), (X + .013, .716), (X + .011, .868), (X - .011, .868)]],
    "espada-filo": [blando([(X - .026, .708), (X + .026, .708), (X + .026, .648), (X - .026, .648)], 2)],
    "espada-punta": [[(X - .016, .880), (X + .016, .880), (X, .960)]],
}
IZQUIERDA, DERECHA = -.345, .385


def distancia(p, forma):
    """De un punto al borde de una forma; 0 si está adentro."""
    adentro, cerca = False, math.inf
    for (ax, ay), (bx, by) in zip(forma, forma[1:] + forma[:1]):
        if (ay > p[1]) != (by > p[1]) and p[0] < (bx - ax) * (p[1] - ay) / (by - ay) + ax:
            adentro = not adentro
        dx, dy = bx - ax, by - ay
        t = min(1, max(0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy or 1)))
        cerca = min(cerca, math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy))
    return 0.0 if adentro else cerca


def parte_en(p, alcance):
    """La parte más cercana al punto, si está a menos de `alcance`: no hace falta apuntar justo."""
    d, manija = min((distancia(p, f), m) for m, formas in PARTES.items() for f in formas)
    return manija if d <= alcance else None
