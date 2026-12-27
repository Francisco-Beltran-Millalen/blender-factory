"""Soft IK: la pierna no se estira de golpe.

Con dos huesos, cerca de la pierna estirada la rodilla cambia muchísimo por muy poca distancia: en `walk`, que la
cadera se aleje del tobillo un 2 % de la pierna doblaba la rodilla 15° en un cuadro. El soft IK (Andy Nicholas,
2009) cambia la distancia que se le pide a la pierna: hasta `largo − SOFTNESS_M` es la misma; de ahí en adelante se
acerca al largo total por una curva exponencial, sin llegar nunca. La rodilla queda siempre un poco doblada y la
velocidad del cambio no tiene quiebres. A cambio, el tobillo queda unos milímetros corto de donde se le pidió; por eso
`a_mano.py` baja el cuerpo en vez de acortar la pierna.

La cadera puede además amortiguar (`ABSORB_M` > 0): `a_mano.py` busca la altura del cuerpo, cuadro a cuadro y hasta
`ABSORB_M` arriba o abajo, que haga más pareja la velocidad de las rodillas casi estiradas (menos de `BENT_DEG`) y la
de la cadera, pesada por `HIPS_WEIGHT` (1 = un mm/cuadro² de cadera pesa como un grado/cuadro² de rodilla). En doble
apoyo la pierna de atrás no deja subir la cadera, así que alcanza sólo hasta cierto punto. Sola, esa búsqueda deja al
goblin agachado al pisar; `RAISE_M` y `RAISE_WEIGHT` tiran del cuerpo hacia arriba (hasta donde dejan las piernas sin
entrar en la zona suave), y en `walk` lo suben 8 mm al pisar.

Lo carga `a_mano.py` al hornear los clips hechos a mano. Todavía no lo usan `locomotion.py` (clips generados) ni la
inversa de piernas del juego.
"""
import math

SOFTNESS_M = 0.02
ABSORB_M = 0.02
BENT_DEG = 45.0
HIPS_WEIGHT = 1.0
RAISE_M = 0.01
RAISE_WEIGHT = 0.05


def soft_reach(dist, total, softness=None):
    s = SOFTNESS_M if softness is None else softness
    if s <= 0.0:
        return min(dist, total)
    start = total - s
    if dist <= start:
        return dist
    return start + s * (1.0 - math.exp(-(dist - start) / s))


def knee_deg(dist, upper, lower):
    """Cuánto se dobla la rodilla (0 = recta) con la cadera a `dist` del tobillo."""
    c = (upper * upper + lower * lower - dist * dist) / (2 * upper * lower)
    return 180.0 - math.degrees(math.acos(max(-1.0, min(1.0, c))))
