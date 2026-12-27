"""El juego de pies en guardia: dos guardias y los pasos que llevan de una a otra.

Regla: la punta del pie de delante mira al rival y la del de atrás, al lado. Dar el paso cambia el pie de delante, y con
él la cadera y el lado de la espada; las manos no cambian de lugar en el mango (la derecha siempre arriba).

- guardia izquierda (`guard`): pie izquierdo delante, espada a la derecha. Es la aprobada.
- guardia derecha (`…-lead-right`): pie derecho delante, espada a la izquierda. Las piernas son el espejo; los brazos no.
- `guard-step-<rumbo>`: avanza sin cambiar de guardia. Sale primero el pie del lado al que se va.
- `guard-pass-<rumbo>`: pasa el pie de atrás y termina en la otra guardia.
- `guard-switch`: cambia de guardia en el sitio. `guard-shift`: levanta los pies en el sitio, para girar.
El sufijo `-lead-right` dice con qué pie delante **empieza** el clip. Todos empiezan y terminan en la pose exacta de una guardia.
"""
import numpy as np

from combo import C, E

LADO = {"left": 1, "right": -1}
RUMBOS = {"forward": 0, "forward-left": 45, "left": 90, "back-left": 135, "back": 180, "back-right": -135, "right": -90, "forward-right": -45}
SIGUE = .5                       # cuánto late la velocidad: 0 pareja, 1 se detiene entre pasos


def pies(g):
    """Los pies de la guardia con el lado `g` delante, respecto del cuerpo."""
    s = LADO[g]
    a, b = ("Left", "Right") if s > 0 else ("Right", "Left")
    x = (.13, .15) if s > 0 else (.13, .15)
    return {a: ((s * x[0], .28), -5 * s), b: ((-s * x[1], -.30), -50 * s)}


def cuerpo(g):
    s = LADO[g]
    return (-28 * s, 4, 0), (-32 if s > 0 else 26, 6, 0)


ESPADA = {"left": ((-16, -36, .50), (0, 46), (42, 42)), "right": ((30, -36, .47), (-8, 44), (46, 44))}


def espada(t, g, **mas):
    p, h, a = ESPADA[g]
    return E(t, p, h, abre=a, **mas)


def otra(g):
    return "right" if g == "left" else "left"


def paso(nombre, desde, hasta, avance, dura, vuelos, z=.765):
    """`avance`: (izquierda, adelante) en metros. `vuelos`: (pie, sale, llega, alto) en partes de la duración; cada pie va a su lugar en la
    guardia de llegada. Un pie con alto 0 sólo gira sobre la planta."""
    v, fin = np.array(avance, float), pies(hasta)
    s = lambda u: u - SIGUE / (2 * np.pi) * np.sin(2 * np.pi * u)
    pasos = [(l, a * dura, b * dura, tuple(np.array(fin[l][0]) + v), fin[l][1], alto) for l, a, b, alto in vuelos]
    (h0, p0), (h1, p1) = cuerpo(desde), cuerpo(hasta)
    n, claves = 12, []
    cambia = desde != hasta
    largo = max(np.linalg.norm(v), .01)
    rumbo = v / largo
    for i in range(n + 1):
        u = i / n
        # la cadera manda: gira antes que el pecho, y el pecho antes que la espada
        cad = N_suave((u - .04) / .70)
        pec = N_suave((u - .10) / .74)
        onda = np.sin(np.pi * u)
        inclina = 5 * rumbo[1] * onda * min(1, largo / .5)
        gc = [h0[k] + (h1[k] - h0[k]) * cad for k in range(3)]
        gp = [p0[k] + (p1[k] - p0[k]) * pec for k in range(3)]
        if not cambia:                                  # sin paso, la cadera acompaña al empuje y vuelve
            giro = 5 * np.sin(2 * np.pi * u) * LADO[desde]
            gc[0] += giro
            gp[0] += giro * .3
        claves.append(C(u * dura, (*(v * s(u)), .80 - (.80 - z) * onda ** .7),
                        (gc[0], gc[1] + inclina * .5, gc[2] - 3 * rumbo[0] * onda), (gp[0], gp[1] + inclina, gp[2] - 4 * rumbo[0] * onda)))
    f = dict(nombre=nombre, dura=dura, suelta=.3, cortes=[], marcas={}, pies=pies(desde), pasos=pasos, cuerpo=claves, cabeceo=30,
             desde=desde, hasta=hasta, avance=tuple(v), recorre=[tuple(v * s(i / round(dura * 60))) for i in range(round(dura * 60) + 1)])
    if not cambia:
        return dict(f, brazos=True, espada=[])
    # la espada cruza por delante del vientre con la punta siempre hacia el rival
    lado = LADO[hasta]
    f["espada"] = [espada(0, desde), E(dura * .55, (8 - 6 * lado, -33, .52), (2 * lado, 50), abre=(44, 44)), espada(dura * .92, hasta), espada(dura, hasta)]
    return f


def N_suave(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def sufijo(g):
    return "-lead-right" if g == "right" else ""


def sin_cambiar(g, rumbo):
    r = np.radians(RUMBOS[rumbo])
    d = np.array([np.sin(r), np.cos(r)])
    delante, detras = ("Left", "Right") if g == "left" else ("Right", "Left")
    # sale el pie que está del lado al que se va: así las piernas se abren y nunca se cruzan
    primero = delante if d[1] + LADO[g] * d[0] > .01 else detras
    segundo = detras if primero == delante else delante
    largo = .58 if abs(d[0]) > .9 else .54
    return paso("guard-step-" + rumbo + sufijo(g), g, g, d * largo, .42, [(primero, .02, .48, .06), (segundo, .49, .95, .05)])


# dónde deja el cuerpo cada paso que cambia de guardia, visto desde la izquierda delante: (a la derecha, adelante)
PASES = {"forward": (0, .84), "forward-side": (.42, .56), "side": (.60, .06), "back-side": (.40, -.44), "back": (0, -.72)}


def cambiando(g, hacia):
    s = LADO[g]
    x, y = PASES[hacia]
    lado = "right" if s > 0 else "left"
    rumbo = hacia.replace("side", lado)
    atras, delante = ("Right", "Left") if s > 0 else ("Left", "Right")
    if y >= 0:              # el de atrás pasa por delante; el que queda gira sobre la planta y después se acerca
        vuelos = [(atras, .03, .51, .09), (delante, .52, .95, .05)]
    else:                   # el de delante pasa hacia atrás; el otro gira la punta al frente y se acerca
        vuelos = [(delante, .03, .51, .08), (atras, .52, .95, .05)]
    f = paso("guard-pass-" + rumbo + sufijo(g), g, otra(g), (-s * x, y), .48 if hacia != "side" else .46, vuelos, z=.75)
    # mientras el cuerpo pasa por encima, el pie que queda ya va girando
    queda = delante if y >= 0 else atras
    f["pasos"].insert(0, (queda, .14 * f["dura"], .44 * f["dura"], f["pies"][queda][0], f["pies"][queda][1] * .4 + pies(otra(g))[queda][1] * .6, .0))
    f["pasos"].sort(key=lambda q: q[1])
    return f


def en_el_sitio(g):
    delante, detras = ("Left", "Right") if g == "left" else ("Right", "Left")
    return [paso("guard-switch" + sufijo(g), g, otra(g), (0, 0), .40, [(delante, .02, .47, .07), (detras, .48, .95, .08)], z=.76),
            paso("guard-shift" + sufijo(g), g, g, (0, 0), .40, [(detras, .02, .48, .045), (delante, .49, .95, .045)], z=.78)]


def esquiva_derecha(rumbo, giro, lejos=1.7, dura=.60):
    """La esquiva saliendo de la guardia derecha: en el aire las piernas cambian y se cae en la izquierda."""
    r = np.radians(giro)
    d = np.array([np.sin(r), np.cos(r)])
    fin, ini = pies("left"), pies("right")
    primero = {90: "Left", -90: "Right", 0: "Left", 180: "Right"}[giro]
    segundo = "Right" if primero == "Left" else "Left"
    pasos = [(primero, .0, .30, tuple(np.array(fin[primero][0]) + d * lejos), fin[primero][1], .09, "salta"),
             (segundo, .03, .44, tuple(np.array(fin[segundo][0]) + d * lejos), fin[segundo][1], .12, "salta")]
    (h0, p0), (h1, p1) = cuerpo("right"), cuerpo("left")
    claves = []
    for u in np.linspace(0, 1, 13):
        x, y = d * lejos * (2 * u - u * u)
        hunde, e, k = .115 * np.sin(np.pi * min(1, u * 1.05)) ** .8, np.sin(np.pi * u), N_suave(u / .6)
        ladea = d[0] * e * (1 - 1.6 * u)
        claves.append(C(u * dura, (x, y, .80 - hunde), (h0[0] + (h1[0] - h0[0]) * k, 4 + 7 * e * d[1], -9 * ladea),
                        (p0[0] + (p1[0] - p0[0]) * k, 6 + 12 * e * d[1], -13 * ladea)))
    return dict(nombre="step-%s-lead-right" % rumbo, dura=dura, suelta=.3, cortes=[], marcas={}, quieto=True, pies=ini, pasos=pasos, cuerpo=claves,
                espada=[espada(0, "right"), E(dura * .32, (8, -33, .51), (0, 50), abre=(44, 44)), espada(dura * .6, "left"), espada(dura, "left")],
                desde="right", hasta="left", esquiva=True)


def todas():
    f = []
    for g in ("left", "right"):
        f += [sin_cambiar(g, r) for r in RUMBOS] + [cambiando(g, h) for h in PASES] + en_el_sitio(g)
    f += [esquiva_derecha(r, a) for r, a in (("forward", 0), ("back", 180), ("left", 90), ("right", -90))]
    return {x["nombre"]: x for x in f}


FICHAS = todas()
