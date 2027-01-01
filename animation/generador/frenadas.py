"""Frenadas del trote al reposo: el pie que acaba de pisar clava y absorbe, el otro cae adelante y se le junta, y el cuerpo se endereza sin rebotar.

    blender -b <copia de goblin_trote.blend> --python generador/frenadas.py -- <carpeta>      # escribe <carpeta>/frenadas.glb, no guarda

`jog-stop` frena cuando pisa el izquierdo (cuadro 0 del trote) y `jog-stop-r` cuando pisa el derecho (cuadro 16): es la misma cuenta.
Todo sale de las tablas de abajo, del trote elegido y del primer cuadro de `idle-loop`. Entre dos claves de una tabla se pasa sin sobresaltos
ni excesos, y cada curva sale a la velocidad que trae el trote. Brazos, cabeza y orejas llegan después: son resortes empujados por la frenada.
"""
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from arranques import (FPS, LADOS, OTRO, SIGNO, Cuerpo, al_mundo, bola_de, entre, girar, mezcla, plantado, raices,  # noqa: E402
                       reposo_del_goblin, resolver, rx, ry, rz, sstep, suavizar, tramo, tronco, vuelo)

TOTAL = 40                     # cuadros
RAIZ = 15                      # cuadros que tarda `Root` en detenerse: avanza medio metro escaso
# Pisadas: (pie, sale, pisa, metros delante de donde queda en el reposo, metros del tobillo a la línea media, alto del vuelo).
# `frena` es el que acaba de pisar al empezar; `otro` viene en el aire y sigue su vuelo hasta donde queda en el reposo.
PASOS = (("otro", 0, 10, 0.0, None, 0.05),
         ("frena", 13, 24, 0.0, None, 0.06))
TALON_SALE = 34                # grados de talón arriba con que un pie deja el suelo
TALON_PISA = -12               # y de punta arriba con que llega: pisa con el talón y apoya la planta
RODADA = 3                     # cuadros que tarda en apoyar la planta
TALON = 60                     # lo que `resolver` puede levantar un talón antes de hundir la cadera
ESTIRA = 0.975
SEPARA = 0.15                  # al pasar un pie junto al otro, lo mínimo de costado
EN_VUELO = ("Q", "Qd", "tobillo", "rumbo", "cab", "dedos")
# Curvas: (cuadro, valor). `None` es lo que tiene el trote al empezar o el reposo al terminar.
ALTURA = ((0, None), (5, 0.525), (12, 0.478), (17, 0.490), (25, 0.565), (33, 0.635), (TOTAL, None))       # cadera, metros: se sienta al frenar y después sube
ATRAS = ((0, None), (4, -0.060), (12, -0.180), (17, -0.165), (25, -0.070), (33, -0.015), (TOTAL, None))                # cadera delante de `Root`
PESO = ((0, None), (5, 0.022), (11, 0.006), (18, -0.022), (24, -0.008), (30, 0.008), (TOTAL, None))                    # cadera hacia `frena`
TRONCO = ((0, None), (12, -3.0), (18, -4.0), (30, 0.0), (TOTAL, None))      # grados adelante, sobre el reposo: se echa atrás una vez y vuelve, sin rebote
CUELGAN = 0.4                  # parte de lo que se echa el tronco que los brazos no siguen: cuelgan por su peso
MIRADA = 0.75                  # parte de lo que se echa el tronco que la cabeza devuelve: sigue mirando al frente
# Los brazos siguen el balance del trote al ritmo de las pisadas (cuadro del trote) y se van cayendo (cuánto queda de trote).
BALANCE = ((0, 0.0), (11, 14.0), (24, 27.0), (TOTAL, 34.0))
BRAZOS = ((0, 1.0), (11, 0.85), (22, 0.40), (TOTAL, 0.0))
LANZA = ((0, 0.0), (11, 4.0), (18, 5.0), (30, 0.0), (TOTAL, 0.0))       # grados que los dos brazos se van adelante al frenar y vuelven
CUERPO = ((0, 1.0), (6, 0.8), (18, 0.3), (28, 0.0), (TOTAL, 0.0))                                                    # lo mismo, el tronco
# Lo que llega después: resortes empujados por la aceleración del cuello. (hueso, Hz, amortiguado, grados por m/s² hacia atrás, por m/s² hacia arriba)
SUELTOS = (("Head", 2.6, 0.95, 0.20, 0.12), ("Ear", 4.2, 0.35, 0.55, 0.55))


def curva(claves, t, sale=0.0):
    """Cúbica por las claves que no se pasa de ellas (Fritsch-Carlson); empieza con la pendiente `sale` y termina quieta."""
    x, y = [k for k, _ in claves], [v for _, v in claves]
    d = [(y[i + 1] - y[i]) / (x[i + 1] - x[i]) for i in range(len(x) - 1)]
    m = [sale] + [0.0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, len(d))] + [0.0]
    i = next((i for i in range(len(d)) if t <= x[i + 1]), len(d) - 1)
    h = x[i + 1] - x[i]
    s = min(1.0, max(0.0, (t - x[i]) / h))
    return (y[i] * (2 * s ** 3 - 3 * s * s + 1) + m[i] * h * (s ** 3 - 2 * s * s + s)
            + y[i + 1] * (3 * s * s - 2 * s ** 3) + m[i + 1] * h * (s ** 3 - s * s))


def puntas(claves, primero, ultimo):
    return tuple((k, (primero if k == 0 else ultimo) if v is None else v) for k, v in claves)


def inclinacion(P):
    """Grados que el tronco va echado adelante, de la cadera al cuello."""
    d = P["Neck"][:3, 3] - P["Hips"][:3, 3]
    return math.degrees(math.atan2(-d[1], d[2]))


def resorte(empuje, hz, amortiguado):
    """Lo que sigue a `empuje` (un valor por cuadro) con un resorte: llega tarde, se pasa un poco y vuelve."""
    w, x, v, fuera = 2 * math.pi * hz, 0.0, 0.0, []
    for e in empuje:
        fuera.append(x)
        for _ in range(4):
            v += (w * w * (e - x) - 2 * amortiguado * w * v) / (4 * FPS)
            x += v / (4 * FPS)
    return fuera


def superponer(c, cuadros, raiz):
    """La cabeza y las orejas reciben la frenada tarde: cabecean hacia adelante y las orejas se vencen y rebotan."""
    cuello = np.array([C[:3, :3] @ q["tronco"]["Neck"][:3, 3] + C[:3, 3] for C, q in zip(raiz, cuadros)])
    acel = np.zeros_like(cuello)
    acel[1:-1] = (cuello[2:] - 2 * cuello[1:-1] + cuello[:-2]) * FPS ** 2
    for _ in range(2):                                                           # el empuje, repartido: que no dé tirones
        acel[1:-1] = (acel[:-2] + 2 * acel[1:-1] + acel[2:]) / 4
    for nombre, hz, amortiguado, atras, arriba in SUELTOS:
        a = resorte(acel[:, 1] * atras, hz, amortiguado)
        b = resorte(acel[:, 2] * arriba, hz, amortiguado)
        for t, q in enumerate(cuadros):
            queda = 1 - tramo(t, TOTAL - 10, TOTAL)
            ga, gb = math.radians(a[t] * queda), math.radians(b[t] * queda)
            P = q["tronco"]
            if nombre == "Head":
                girar(c, P, "Head", rx(ga + gb))
                continue
            for l, S in LADOS.items():
                for hueso, parte in ((S + "Ear1", 0.6), (S + "Ear2", 0.6)):
                    girar(c, P, hueso, rz(-SIGNO[l] * ga * parte) @ ry(SIGNO[l] * gb * parte))


def recorrido(c, l, frena, quieto, trote, otro):
    """El pie `l` por cuadro. `frena`: es el que acaba de pisar; `quieto`: dónde queda en el reposo; `trote(t)`: el pie del trote en el suelo de
    este clip; `otro`: el otro pie por cuadro, al que rodea al pasar."""
    plano = np.eye(3)
    bola1 = bola_de(c, l, quieto)

    def sitio(adel, lado):
        x = 0.0 if lado is None else SIGNO[l] * lado - quieto["tobillo"][0]
        return bola1 + np.array([x, -adel, 0.0])

    # cada tramo apoyado es (bola, rumbo, Q); el primero del pie que frena es el que trae del trote
    pasos = [p for p in PASOS if (p[0] == "frena") == frena]
    sitios = [(sitio(a, x), quieto["rumbo"] * (1 if x is None else 0.5), quieto["Q"] if x is None else plano, a == 0.0) for _, _, _, a, x, _ in pasos]
    a0 = trote(0)
    if frena:
        clavo = bola_de(c, l, a0)
    fuera = []
    for t in range(TOTAL + 1):
        hechos = [i for i, p in enumerate(pasos) if t >= p[2]]
        sigue = [i for i, p in enumerate(pasos) if t < p[2]]
        if not frena and t == 0:
            p = {**a0, "suelo": False}
        elif sigue and t > pasos[sigue[0]][1]:                                  # en el aire
            i = sigue[0]
            _, sale, pisa, _, _, alto = pasos[i]
            if i == 0 and sale == 0:
                antes = {**a0, "suelo": False}
            elif i:
                b, r, Q, _ = sitios[i - 1]
                antes = plantado(c, l, b, r, math.radians(TALON_SALE), Q)
            else:
                antes = plantado(c, l, clavo * (1, 1, 0) + (0, 0, c.alto), 0.0, math.radians(TALON_SALE), plano)
            b, r, Q, _ = sitios[i]
            meta = plantado(c, l, b, r, math.radians(TALON_PISA), Q)
            u = (t - sale) / (pisa - sale)
            p = vuelo(c, l, antes, meta, u, alto, otro[t], separa=SEPARA)
            if i == 0 and sale == 0:                                            # al principio, el vuelo que ya traía
                sigue_, w = trote(t), 1 - sstep(t / (pisa - 2))
                p.update(mezcla({k: p[k] for k in EN_VUELO}, {k: sigue_[k] for k in EN_VUELO}, w))
        else:
            if hechos:
                i = hechos[-1]
                bola, r, Q, ultimo = sitios[i]
                llega = pasos[i][2]
                cab = math.radians(TALON_PISA) * (1 - tramo(t, llega, llega + RODADA))
                if ultimo:
                    cab += quieto["cab"] * tramo(t, llega, llega + RODADA)
            else:                                                               # el que acaba de pisar: apoya la planta y no se mueve
                rueda = tramo(t, 0, RODADA)
                bola = clavo.copy()
                bola[2] += (c.alto - bola[2]) * rueda
                r, Q, cab = a0["rumbo"] * (1 - rueda), entre(a0["Q"], plano, rueda), a0["cab"] * (1 - rueda)
            if sigue:                                                           # levanta el talón para salir
                sale = pasos[sigue[0]][1]
                cab += math.radians(TALON_SALE) * tramo(t, sale - 6, sale)
            p = plantado(c, l, bola, r, cab, Q)
            if frena and not hechos:
                p["dedos"] = a0["dedos"] * (1 - tramo(t, 0, RODADA)) + p["dedos"] * tramo(t, 0, RODADA)
        fuera.append(p)
    return fuera


def frenada(c, frena):
    """Del trote, cuando pisa el pie `frena`, al reposo."""
    otro = OTRO[frena]
    ini = 0.0 if frena == "L" else c.n / 2
    velocidad = lambda t: 1 - tramo(t, 0, RAIZ)
    raiz = raices(c.v, 0.0, velocidad, lambda t: 0.0, TOTAL)
    fin = raiz[TOTAL][:3, 3]
    quieto = {l: {**c.reposo["pies"][l], "tobillo": c.reposo["pies"][l]["tobillo"] + fin, "suelo": True} for l in "LR"}
    avance = [0.0]
    for t in range(TOTAL):
        avance.append(avance[-1] + (velocidad(t) + velocidad(t + 1)) / 2)

    def del_trote(l):
        return lambda t: al_mundo(raiz[t], 0.0, c.fase(ini + avance[t])["pies"][l])

    clavado = plantado(c, frena, bola_de(c, frena, del_trote(frena)(0)), 0.0, 0.0, np.eye(3))
    pies = {otro: recorrido(c, otro, False, quieto[otro], del_trote(otro), [clavado] * (TOTAL + 1))}   # rodea al clavado...
    pies[frena] = recorrido(c, frena, True, quieto[frena], del_trote(frena), pies[otro])               # ...y éste, al salir, lo rodea a él

    trote = lambda x: c.fase(ini + x)
    F0, R = trote(0.0), c.reposo
    pendiente = lambda f: f(trote(1.0)) - f(F0)                                  # lo que cambia el trote en un cuadro
    altura = puntas(ALTURA, F0["cadera"][2], R["cadera"][2])
    atras = puntas(ATRAS, -F0["cadera"][1], -R["cadera"][1])
    peso = puntas(PESO, F0["cadera"][0] * SIGNO[frena], R["cadera"][0] * SIGNO[frena])
    echado = lambda F: inclinacion(tronco(c, F, F, lambda h: 0, F["cadera"], []))
    derecho = echado(R)
    adelante = puntas(tuple((k, None if v is None else derecho + v) for k, v in TRONCO), echado(F0), derecho)
    cuadros = []
    for t in range(TOTAL + 1):
        fase = trote(curva(BALANCE, t, 1.0))
        brazos, cuerpo = curva(BRAZOS, t), curva(CUERPO, t)
        pesos = lambda h: brazos if ("Arm" in h or "Hand" in h or "Shoulder" in h) else cuerpo
        cadera = np.array([curva(peso, t, SIGNO[frena] * pendiente(lambda F: F["cadera"][0])) * SIGNO[frena],
                           -curva(atras, t, -pendiente(lambda F: F["cadera"][1])),
                           curva(altura, t, pendiente(lambda F: F["cadera"][2]))])
        mide = tronco(c, R, fase, pesos, cadera, [])
        meta = curva(adelante, t, pendiente(echado))
        falta, P = meta - inclinacion(mide), mide
        giro = 0.0
        for _ in range(3):                                                       # lo que falta se reparte por la espalda y se corrige
            giro += falta
            espalda = [(h, rx(math.radians(giro * parte))) for h, parte in (("Hips", 0.35), ("Spine", 0.4), ("Chest", 0.45))]
            cabeza = [(h, rx(math.radians(-giro * MIRADA / 2))) for h in ("Neck", "Head")]
            P = tronco(c, R, fase, pesos, cadera, espalda + cabeza)
            falta = meta - inclinacion(P)
        for S in LADOS.values():                                                 # los brazos pesan: siguen de largo cuando el cuerpo frena
            girar(c, P, S + "UpperArm", rx(math.radians(-giro * CUELGAN - curva(LANZA, t))))
        rod = {}
        for l in "LR":
            desde, hasta = F0["piernas"][l], R["piernas"][l]
            recta = np.array([-0.05 * SIGNO[l], -1.0, -0.05])                   # apenas adentro, como en el trote: hacia afuera, en rana
            recta /= np.linalg.norm(recta)
            a, b = tramo(t, 0, 8), tramo(t, TOTAL - 10, TOTAL)
            saca = desde["saca"] * (1 - a) + recta * a
            saca = saca * (1 - b) + hasta["saca"] * b
            s = tramo(t, 0, TOTAL - 6)
            rod[l] = dict(saca=saca / np.linalg.norm(saca), rumbo=pies[l][t]["rumbo"], muslo=entre(desde["muslo"], hasta["muslo"], s),
                          canilla=entre(desde["canilla"], hasta["canilla"], s))
        cuadros.append(dict(tronco=P, pies={l: pies[l][t] for l in "LR"}, rodillas=rod))
    # los vecinos: el trote que traía antes y el reposo quieto después
    antes = []
    for k in (-2, -1):
        F, C = trote(k), raiz[0].copy()
        C[:3, 3] = C[:3, 3] + np.array([0, -1.0, 0]) * c.v / FPS * k
        pie = {l: {**al_mundo(C, 0.0, F["pies"][l]), "suelo": False} for l in "LR"}
        rod = {l: {**F["piernas"][l], "rumbo": pie[l]["rumbo"]} for l in "LR"}
        antes.append(dict(tronco=tronco(c, R, F, lambda h: 1, F["cadera"], []), pies=pie, rodillas=rod))
    despues = [dict(tronco=tronco(c, R, R, lambda h: 0, R["cadera"], []), pies=quieto,
                    rodillas={l: {**R["piernas"][l], "rumbo": quieto[l]["rumbo"]} for l in "LR"})] * 2
    cuadros = suavizar(c, cuadros, antes, despues, ras=False)      # al frenar, el pie llega resbalando apenas
    superponer(c, cuadros, raiz)
    return resolver(c, cuadros, raiz, TALON, ESTIRA)


def hacer(ob):
    """{nombre: (vista, raiz)}, como lo consume `trote.escribir`."""
    import bpy
    import trote as T
    if not hasattr(bpy.types.Action, "golpe_poses"):
        T.corregir_animaciones.register()
    T.M.usar(ob)
    cuerpo = Cuerpo(T.marcha(ob, T.correccion("jog-loop")[0]), reposo_del_goblin(ob))
    return {"jog-stop": frenada(cuerpo, "L"), "jog-stop-r": frenada(cuerpo, "R")}


if __name__ == "__main__" and "--" in sys.argv:
    import bpy
    import trote as T
    carpeta = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
    os.makedirs(carpeta, exist_ok=True)
    for nombre in ("jog-stop", "jog-stop-r"):
        if nombre in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[nombre])
    T.APARTE = ["frenadas"]
    T.exportar(os.path.join(carpeta, "frenadas.glb"))
