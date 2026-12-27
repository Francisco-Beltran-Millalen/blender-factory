"""Las guardias del cambio de guardias de HEMATICS (WeaCDGdYc2M, 2:07) y la espada en reposo.

Cada una es la subida desde la guardia y termina quieta; `empaquetar.py` saca de su último cuadro el ciclo `…-hold-loop`.
"""
from combo import C, E

LISTO = (-28, 4, 0), (-32, 6, 0)
PIES = {"Left": ((.13, .28), -5), "Right": ((-.15, -.30), -50)}
GUARDIA = (-16, -36, .50), (0, 46)


def subir(nombre, t, cadera, gc, gp, puno, hoja, abre, pasa=None, pasos=(), firme=3, fija=2):
    """De la guardia a una pose en `t` segundos. `pasa`: una clave de espada a mitad de camino, si la hoja tiene que rodear algo."""
    medio = lambda a, b, u: tuple(x + (y - x) * u for x, y in zip(a, b))
    espada = [E(0, *GUARDIA, abre=(42, 42))]
    if pasa:
        espada.append(E(t * .5, *pasa, abre=medio((42, 42), abre, .6)))
    fin = dict(puno=puno, hoja=hoja, abre=abre, firme=firme, fija=fija)
    espada += [dict(t=t, **fin), dict(t=t + .12, **fin)]
    return dict(nombre=nombre, dura=round((t + .12) * 60) / 60, suelta=.3, sube=t, cortes=[], marcas={}, pies=PIES, pasos=list(pasos), espada=espada,
                cuerpo=[C(0, (0, 0, .80), *LISTO), C(t * .55, medio((0, 0, .77), cadera, .5), medio(LISTO[0], gc, .65), medio(LISTO[1], gp, .6)),
                        C(t, cadera, gc, gp), C(t + .12, cadera, gc, gp)])


T = .42
FICHAS = {f["nombre"]: f for f in (
    subir("stance-plow-right", T, (-.02, -.06, .74), (-42, 3, -1), (-58, 4, -3), (-62, -34, .42), (12, 26), (46, 52)),
    subir("stance-plow-left", T, (.02, .02, .75), (-14, 3, 1), (16, 4, 3), (54, -34, .44), (-12, 26), (52, 48)),
    subir("stance-ox-right", T, (-.02, -.06, .75), (-44, 2, -1), (-62, 0, -4), (-54, 26, .40), (16, -10), (100, 92), ((-40, 0, .44), (4, 30))),
    subir("stance-ox-left", T, (.02, .02, .75), (-14, 2, 1), (20, 0, 4), (52, 24, .42), (-16, -10), (92, 100), ((30, 0, .46), (-2, 30))),
    subir("stance-roof", T, (0, -.02, .77), (-30, 0, 0), (-34, -5, 0), (-4, 66, .44), (176, 24), (124, 124), ((-10, 30, .46), (-20, 84))),
    subir("stance-roof-right", T, (-.02, -.06, .77), (-40, 2, -1), (-56, 0, -2), (-52, -2, .38), (-158, 58), (62, 58), ((-34, -14, .44), (-40, 74))),
    subir("stance-roof-left", T, (.02, 0, .77), (-14, 2, 1), (14, 0, 2), (48, 0, .40), (158, 58), (58, 62), ((20, -14, .46), (40, 74))),
    subir("stance-fool", T, (0, -.02, .74), (-28, 4, 0), (-26, 8, 0), (0, -60, .52), (0, -24), (34, 34)),
    subir("stance-tail-right", T, (-.02, -.08, .73), (-48, 4, -2), (-72, 8, -4), (-72, -56, .46), (-160, -20), (44, 40), ((-50, -56, .48), (-62, -12))),
    subir("stance-tail-left", T, (.02, .02, .73), (-10, 4, 2), (30, 8, 4), (70, -54, .46), (160, -18), (40, 46), ((46, -56, .48), (62, -12))),
    subir("stance-long", T, (0, .10, .73), (-22, 6, 0), (-12, 12, 0), (0, 4, .67), (0, 8), (78, 84)),
    # sin rival cerca: de pie, los pies casi juntos y la hoja baja a un lado, fuera del camino de las piernas
    subir("carry", .5, (0, 0, .875), (-10, 1, 0), (-14, 2, 0), (-38, -62, .46), (-74, -34), (30, 26), pasos=[
        ("Right", .04, .28, (-.13, -.07), -24, .06), ("Left", .24, .46, (.12, .05), 6, .05)], firme=2, fija=1),
)}
