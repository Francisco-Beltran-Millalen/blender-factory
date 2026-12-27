"""Cierra una mano abierta sobre un mango. Sólo mueve vértices, y sólo de la copia que sale al juego.

Todo en los ejes del hueso de la mano: +y hacia los dedos, +x hacia donde mira la palma, z a lo largo del mango. El mango es una barra
de radio `grosor` que pasa por `punto`; las aristas de uno cuadrado quedan dentro de la carne. Cada nudillo se dobla hasta que su falange toca el mango, así que otra mano u otro
mango dan otro puño sin escribir ángulos. Pide dedos de anillos de vértices, como los del goblin.
"""
import math

import numpy as np

DEDOS, ANILLO = 4, 6
TOPE = [math.radians(a) for a in (95, 105, 80)]
HUNDE = .002      # la piel cede


def giro(eje, a):
    x, y, z = np.asarray(eje, float) / np.linalg.norm(eje)
    c, s = math.cos(a), math.sin(a)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + s * k + (1 - c) * k @ k


def dentro(p, punto, grosor):
    """Cuánto se mete cada punto en el mango (negativo: a qué distancia está)."""
    return grosor - np.linalg.norm(p[:, :2] - punto[:2], axis=1)


def islas(quedan, vecinos):
    quedan, fuera = set(quedan), []
    while quedan:
        pila, isla = [quedan.pop()], set()
        while pila:
            i = pila.pop()
            isla.add(i)
            nuevos = vecinos[i] & quedan
            quedan -= nuevos
            pila += nuevos
        fuera.append(isla)
    return fuera


def dedos(P, mano, vecinos):
    """Los cuatro dedos, cada uno como lista de anillos del nudillo a la punta."""
    def cortes():
        for lado in np.linspace(-.6, .6, 25):       # los nudillos no caen en línea recta con la mano
            alto = {i: P[i][1] + lado * P[i][2] for i in mano}
            for corte in sorted(alto.values()):
                yield islas([i for i in mano if alto[i] > corte], vecinos)
    grupos = next((g for g in cortes() if len(g) == DEDOS and all(len(x) == 3 * ANILLO for x in g)), None)
    if grupos is None:
        raise SystemExit("no se reconocen los cuatro dedos de la mano")
    salida = []
    for g in sorted(grupos, key=lambda g: np.mean([P[i][2] for i in g])):
        anillos = [{v for i in g for v in vecinos[i]} - g]
        resto = set(g)
        while resto:
            anillos.append({i for i in resto if vecinos[i] & anillos[-1]})
            resto -= anillos[-1]
        if [len(a) for a in anillos[1:]] != [ANILLO] * 3:
            raise SystemExit("un dedo no tiene tres anillos de %d" % ANILLO)
        salida.append([sorted(a) for a in anillos])
    return salida


def pulgar(P, mano, vecinos, rumbo):
    """El pulgar, de la base a la punta: se crece desde su punta, siempre por el vértice más hacia afuera."""
    alto = {i: float(P[i] @ rumbo) for i in mano}
    puesto = [max(mano, key=alto.get)]
    while len(puesto) < 3 * ANILLO:
        borde = {v for i in puesto for v in vecinos[i]} & set(mano) - set(puesto)
        puesto.append(max(borde, key=alto.get))
    return [sorted(puesto[2 * ANILLO:]), sorted(puesto[ANILLO:2 * ANILLO]), sorted(puesto[:ANILLO])]


def muestras(P, desde, hasta, vecinos, partes=(.25, .5, .75, 1.)):
    """Puntos sobre la falange: sus aristas a lo largo, que son lo primero que toca."""
    pares = [(i, j) for i in desde for j in vecinos[i] if j in hasta]
    return np.array([P[i] + (P[j] - P[i]) * t for i, j in pares for t in partes])


def doblar(P, anillos, angulos):
    Q = P.copy()
    for k, a in enumerate(angulos):
        base, lejos = anillos[k], [i for x in anillos[k + 1:] for i in x]
        centro = Q[base].mean(0)
        Q[lejos] = (Q[lejos] - centro) @ giro((0, 0, -1), a).T + centro
        if k:                                          # el anillo que dobla gira la mitad, o la falange se aplasta
            Q[base] = (Q[base] - centro) @ giro((0, 0, -1), a / 2).T + centro
    return Q


def cerrar_dedo(P, anillos, vecinos, punto, grosor):
    """Los tres dobleces a la vez: cada articulación rodea el mango a un radio más medio dedo, sin meter la piel más de `HUNDE`."""
    medio = np.mean([np.linalg.norm(P[a] - P[a].mean(0), axis=1).mean() for a in anillos[1:]])
    def costo(angulos):
        Q = doblar(P, anillos, angulos)
        d = [dentro(muestras(Q, anillos[k], set(anillos[k + 1]), vecinos, (.4, .7, 1.)), punto, grosor) for k in range(3)]
        roza = np.array([x.max() for x in d])          # de cada falange, su punto más metido
        lejos = [abs(np.linalg.norm(Q[a].mean(0)[:2] - punto[:2]) - grosor - medio) for a in anillos[1:]]
        return np.clip(roza - HUNDE, 0, None).sum() * 2 + sum(lejos) + .002 * max(0, .5 - min(angulos[1:]))
    angulos = np.array(min(((a, b, c) for a in np.linspace(.8, TOPE[0], 8) for b in np.linspace(.2, TOPE[1], 10)
                            for c in np.linspace(.1, TOPE[2], 8)), key=costo))
    for paso in (.08, .04, .02):
        for _ in range(4):
            angulos = min((np.clip(angulos + (np.array(d) - 1) * paso, 0, TOPE) for d in np.ndindex(3, 3, 3)), key=costo)
    P[:] = doblar(P, anillos, angulos)
    return [round(math.degrees(a)) for a in angulos]


def cerrar_pulgar(P, anillos, vecinos, punto, grosor, meta):
    """Busca los giros de sus dos articulaciones que dejan la yema cerca de `meta` sin atravesar el mango."""
    base, medio, punta = anillos
    largo = P.copy()
    c0 = P[base].mean(0)

    def pone(x):
        Q = largo.copy()
        v = np.array(x[:3])
        R = giro(v, np.linalg.norm(v)) if np.linalg.norm(v) > 1e-6 else np.eye(3)
        H = giro(v, np.linalg.norm(v) / 2) if np.linalg.norm(v) > 1e-6 else np.eye(3)
        Q[base] = (largo[base] - c0) @ H.T + c0
        Q[medio + punta] = (largo[medio + punta] - c0) @ R.T + c0
        c1 = Q[medio].mean(0)
        w = np.array(x[3:])
        if np.linalg.norm(w) > 1e-6:
            Q[punta] = (Q[punta] - c1) @ giro(w, np.linalg.norm(w)).T + c1
        return Q

    def costo(x):
        Q = pone(x)
        toca = np.concatenate([dentro(muestras(Q, base, set(medio), vecinos), punto, grosor),
                               dentro(muestras(Q, medio, set(punta), vecinos), punto, grosor)])
        return (np.clip(toca - HUNDE, 0, None).sum() * 400 + np.linalg.norm(Q[punta].mean(0) - meta) * 40
                + .15 * np.dot(x[:3], x[:3]) + .3 * np.dot(x[3:], x[3:]))
    azar = np.random.default_rng(1)
    mejor, valor, ancho = np.zeros(6), costo(np.zeros(6)), .8
    for vuelta in range(2500):
        x = mejor + azar.normal(size=6) * ancho
        if np.linalg.norm(x[:3]) < 1.5 and np.linalg.norm(x[3:]) < .9:
            c = costo(x)
            if c < valor:
                mejor, valor = x, c
        ancho = max(.02, ancho * .998)
    P[:] = pone(mejor)
    return [round(math.degrees(np.linalg.norm(mejor[:3]))), round(math.degrees(np.linalg.norm(mejor[3:])))]


def cerrar(P, mano, vecinos, caras, punto, grosor, rumbo_pulgar, corre):
    """Mueve `P` (ejes de la mano) en el sitio. Devuelve cuánto se corrió la mano y lo que dobló cada dedo."""
    lista = dedos(P, mano, vecinos)
    gordo = pulgar(P, mano, vecinos, np.asarray(rumbo_pulgar, float))
    moviles = {i for d in lista for a in d[1:] for i in a} | {i for a in gordo for i in a}
    palma = [t for t in caras if not set(t) & moviles]
    B = np.array([(a, b, 1 - a - b) for a in np.linspace(0, 1, 7) for b in np.linspace(0, 1 - a, 5)])
    piel = np.concatenate([B @ P[list(t)] for t in palma])
    piel = piel + [0, -corre, 0]
    cerca = piel[np.abs(piel[:, 1] - punto[1]) < grosor]
    lado = (punto[0] - grosor + HUNDE) - cerca[:, 0].max()
    paso = np.array([lado, -corre, 0.])
    P[list(mano)] += paso
    angulos = [cerrar_dedo(P, d, vecinos, punto, grosor) for d in lista]
    indice = max(lista, key=lambda d: P[d[1]].mean(0) @ rumbo_pulgar)
    meta = P[indice[2]].mean(0) + (P[indice[2]].mean(0) - P[indice[0]].mean(0)) * .35 + np.array([.012, -.004, 0])
    return paso, angulos, cerrar_pulgar(P, gordo, vecinos, punto, grosor, meta)
