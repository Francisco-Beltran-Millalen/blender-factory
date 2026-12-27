"""De un pedido corto a la ficha entera. Quien pide un combo dice qué golpes van y en qué orden:

    nombre = "combo"
    golpes = ["derecha", "izquierda", "arriba"]

y de aquí salen la guardia, los pasos, hacia dónde apunta cada pie, los blancos y los tiempos. Lo que la ficha ya trae
escrito se respeta. Lo demás (carga, peso, giro del cuerpo, postura) lo ponen las reglas de `mover.py`.

Un golpe puede ser una tabla para cambiarle algo: `{ tipo = "arriba", alto = 0.7, velocidad = 14.0 }`. Para todos a la vez:
`con = "espada-2h"` (cuánto pesa el arma, de `armas.toml`), `exagera = 1.4` (1 es lo de siempre: más carga, más giro, más
recorrido) y `avance` (metros por golpe, en el goblin).
"""
import tomllib

import numpy as np


# desde dónde viene: la hoja va hacia el otro lado. X a la izquierda del personaje, -Y al frente, Z arriba
GOLPES = {
    "derecha": dict(corte=[0.93, 0.0, -0.35], alto=0.88, velocidad=15.0),
    "izquierda": dict(corte=[-0.95, 0.0, -0.30], alto=0.88, velocidad=15.0),
    "arriba": dict(corte=[0.10, -0.35, -0.93], alto=0.92, velocidad=16.0, carga=0.33, espera=0.17),
    "diagonal derecha": dict(corte=[0.68, -0.15, -0.72], alto=0.90, velocidad=15.0),
    "diagonal izquierda": dict(corte=[-0.68, -0.15, -0.72], alto=0.90, velocidad=15.0),
}
# la guardia: dónde va la base de los dedos de cada pie, y cuántos grados se abre
GUARDIA = {"Left": [0.14, -0.22, 8], "Right": [-0.14, 0.22, 30], "gira": -28}
GIRO_CADERA = 45.0                 # grados que gira la cadera hacia el lado de la carga, y al final hacia el otro
DELANTE, ATRAS, SIGUE = 8, 9, 0.8  # grados que se abre el pie respecto de adonde termina la cadera, y qué parte de su giro alcanza
FONDO = 0.44                       # metros entre los pies en guardia
PREPARA = 0.72                     # segundos antes de cargar: un golpe que se carga más largo llega más tarde
ALCANCE, AVANCE = 0.62, 0.36       # metros del pie de adelante al blanco, y lo que se corre el blanco en cada golpe
DESPEGA, PISA = 0.60, 0.21         # segundos antes del golpe en que el pie da el paso y llega: primero hay suelo
EMPIEZA, LISTO = 0.24, 0.05        # y en que el otro pie empieza a girar sobre los dedos y termina, antes que la cadera
REGRESA, VUELVE, TERMINA = (0.50, 1.03), (1.07, 1.37), 1.70     # después del último golpe
SOSTIENE = 0.27                    # segundos de más que un golpe exagerado se queda plantado antes de volver a la guardia
CARGA, ESPERA = 0.27, 0.10         # los de `mover.py`
CUADRO = 1 / 30
HOMBRO = 1.0                       # metros del suelo al hombro en guardia
CENTRADO = 0.95                    # cuánto se corre el blanco hacia el pie que recibe el peso
CRUZADO = 0.14                     # metros que se pierde de alcance si la mano de arriba tiene que cruzar
DEDOS = ["bola a", "bola b", "punta"]


def lado_del_giro(corte):
    """Hacia dónde gira el cuerpo en un corte: 1 a la izquierda. Desde arriba se carga sobre el hombro derecho."""
    return 1.0 if abs(corte[0]) < 0.3 or corte[0] > 0 else -1.0


def alcance(alto):
    """Lo que queda del pie al blanco: a un blanco bajo o muy alto el brazo llega menos lejos, y el cuerpo pone una parte."""
    return float(np.sqrt(ALCANCE ** 2 - (0.7 * (HOMBRO - alto)) ** 2))


def fuerza_del_giro(g):
    return g.get("cuerpo", 1.0) * (1.0 if abs(g["corte"][0]) >= 0.3 else 0.6)


def completar(ficha):
    if "golpe" in ficha or "golpes" in ficha:
        ficha.setdefault("empieza", "2h-guard-loop")
        ancha = 1.0 + 0.45 * (ficha.get("exagera", 1.0) - 1.0)     # la base se abre y se alarga con la fuerza del golpe
        ficha.setdefault("postura", {k: [v[0] * ancha, v[1] * ancha, v[2]] if k in ("Left", "Right") else v for k, v in GUARDIA.items()})
        ficha.setdefault("arma", [{"desde": 0.0}])
    if "golpes" not in ficha:
        return ficha
    postura, golpes = ficha["postura"], []
    mas = ficha.get("exagera", 1.0) - 1.0     # 0 es el golpe de siempre
    avance = ficha.get("avance", AVANCE + 0.12 * mas)
    primero = postura["Left"][1] - avance - ALCANCE
    en = 0.0
    for i, g in enumerate(ficha["golpes"]):
        g = {"tipo": g} if isinstance(g, str) else dict(g)
        if g["tipo"] not in GOLPES:
            raise SystemExit("no conozco el golpe «%s»; hay: %s" % (g["tipo"], ", ".join(GOLPES)))
        g = {**GOLPES[g.pop("tipo")], **g}
        g["velocidad"] *= 1.0 + 0.2 * mas
        en = g.setdefault("en", round(en + ficha.get("prepara", PREPARA) + 0.10 * mas + g.get("carga", CARGA) + g.get("espera", ESPERA), 2))
        # delante de donde cae el peso, que es el pie que da el paso: el derecho en el primero, y se turnan
        pisa = postura["Right" if i % 2 == 0 else "Left"][0]
        mismo = pisa * lado_del_giro(g["corte"]) > 0     # gira hacia el pie que recibe: el cuerpo entero se va a ese lado
        g.setdefault("blanco", [(CENTRADO if mismo else 0.2) * pisa, primero - i * avance + ALCANCE - alcance(g["alto"]), g["alto"]])
        for clave in ("exagera", "termina", "cierra"):     # `termina`: grados que el pecho queda pasado del frente
            if clave in ficha:
                g.setdefault(clave, ficha[clave])
        golpes.append(g)
    ficha["golpe"] = golpes
    fin = golpes[-1]["en"]
    ficha.setdefault("duracion", round(fin + TERMINA + (SOSTIENE if "exagera" in ficha else 0.0), 2))
    ficha.setdefault("reposo", {"hasta": 0.11, "vuelve": ficha["duracion"] - 0.12})
    ficha.setdefault("mira", [{"desde": 0.0, "lugar": [0.0, golpes[-1]["blanco"][1] - 1.7, 0.90]}])
    if "apoyo" not in ficha:
        pasos(ficha, golpes)
    if "arriba" in ficha:     # con la mano de arriba cruzada se alcanza menos: el blanco se acerca, los pies no cambian
        for g in golpes:
            if lado_del_giro(g["corte"]) * (1 if ficha["arriba"] == "Right" else -1) < 0:
                g["blanco"] = [g["blanco"][0], g["blanco"][1] + ficha.get("cerca", CRUZADO), g["blanco"][2]]
    return ficha


def pasos(ficha, golpes):
    """El pie de atrás pasa adelante en cada golpe; el que queda atrás empuja con el talón arriba. Al final vuelve la guardia."""
    postura = ficha["postura"]
    inicio = {l: postura[l][1] for l in ("Left", "Right")}
    y, apoyo = dict(inicio), []
    abierto = {l: dict(pie=l, desde=0.0) for l in inicio}     # el apoyo que está en curso

    def poner(lado, desde, grados, con=None):
        gira = [[t, g - postura[lado][2]] for t, g in grados] if isinstance(grados, list) else grados - postura[lado][2]
        abierto[lado] = dict(pie=lado, desde=desde, mueve=[0.0, y[lado] - inicio[lado]], gira=gira)
        if con:
            abierto[lado]["con"] = con

    def soltar(lado, hasta):
        apoyo.append({**abierto[lado], "hasta": hasta})

    delante = min(inicio, key=inicio.get)
    abre = {l: postura[l][2] for l in inicio}
    for g in golpes:
        t, detras = g["en"], "Left" if delante == "Right" else "Right"
        apuro = min(1.0, g.get("exagera", 1.0) - 1.0)     # mientras más fuerte, más caen juntos el pie, el cuerpo y la hoja
        despega, pisa = DESPEGA - 0.16 * apuro, PISA - 0.12 * apuro
        cadera = SIGUE * GIRO_CADERA * lado_del_giro(g["corte"]) * fuerza_del_giro(g)     # hacia la izquierda
        hacia = {"Left": cadera, "Right": -cadera}     # lo mismo, en grados hacia afuera de cada pie
        soltar(detras, t - despega)
        y[detras] = g["blanco"][1] + alcance(g["blanco"][2])
        poner(detras, t - pisa, DELANTE + hacia[detras] / 2)
        soltar(delante, t - EMPIEZA)
        poner(delante, t - EMPIEZA + CUADRO, [[t - EMPIEZA, abre[delante]], [t - LISTO, ATRAS + hacia[delante]]], DEDOS)
        abre = {detras: DELANTE + hacia[detras] / 2, delante: ATRAS + hacia[delante]}
        delante = detras
    fin = golpes[-1]["en"] + (SOSTIENE if "exagera" in ficha else 0.0)
    soltar("Right", fin + REGRESA[0])
    y["Right"] = y["Left"] + inicio["Right"] - inicio["Left"]
    poner("Right", fin + REGRESA[1], postura["Right"][2])
    soltar("Left", fin + VUELVE[0])     # y el izquierdo vuelve a apuntar al frente, sobre los dedos
    poner("Left", fin + VUELVE[0] + CUADRO, [[fin + VUELVE[0], abre["Left"]], [fin + VUELVE[1], postura["Left"][2]]], DEDOS)
    soltar("Left", fin + VUELVE[1])
    poner("Left", fin + VUELVE[1] + CUADRO, postura["Left"][2])
    ficha["apoyo"] = apoyo + list(abierto.values())
    ficha.setdefault("vuelve_a", [0.0, y["Left"] - inicio["Left"]])


def leer(ruta):
    with open(ruta, "rb") as fh:
        ficha = completar(tomllib.load(fh))
    ficha["duracion"] = round(ficha["duracion"] * 30) / 30     # cuadros enteros a 30 y a 60
    return ficha
