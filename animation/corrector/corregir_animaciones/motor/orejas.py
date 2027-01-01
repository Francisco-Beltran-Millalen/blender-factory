"""Las orejas van detrás de la cabeza. El original ya trae su atraso; aquí se suma el del giro que la cabeza tiene de más en la corrección."""
import math

import numpy as np
from mathutils import Quaternion, Vector

from . import curvas as K
from . import poses as P

CADENAS = ("LeftEar1", "LeftEar2"), ("RightEar1", "RightEar2")
CUELGAN = "Head"
RESORTE = (4.5, .55), (3.5, .5)       # vueltas por segundo y freno, de la base y de la punta: más bajo = más atrás y más tarde
TOPE = math.radians(26), math.radians(18)      # lo más que se suma en cada una; se acerca de a poco
CALMA = 5                             # cuadros en que lo sumado se apaga antes del final: ahí se une con el trote
FPS, PASOS = 60.0, 6


def atraso(meta, frecuencia, freno, tope, ciclo):
    """Lo que le falta a un resorte para alcanzar a `meta` (un giro, como eje por ángulo, en cada cuadro)."""
    n, w, dt = len(meta), 2 * math.pi * frecuencia, 1 / (FPS * PASOS)
    vueltas, largo = 6 if ciclo else 1, (n - 1) * PASOS
    x, v, fuera = meta[0].copy(), np.zeros(3), np.zeros((n, 3))
    for paso in range(vueltas * largo + 1):
        en = paso - (vueltas - 1) * largo
        if en >= 0 and en % PASOS == 0:
            fuera[en // PASOS] = x - meta[en // PASOS]
        t = ((paso + 1) % largo if ciclo else min(paso + 1, largo)) / PASOS
        i = min(int(t), n - 2)
        v += (w * w * (meta[i] + (meta[i + 1] - meta[i]) * (t - i) - x) - 2 * freno * w * v) * dt
        x = x + v * dt
    a = np.linalg.norm(fuera, axis=1, keepdims=True)
    return fuera * np.where(a > 1e-9, tope * np.tanh(a / tope) / np.maximum(a, 1e-9), 1)


def seguir(ob, accion, original, densas, ciclo, en_rumbo=lambda v, vuelve=1: v):
    """Escribe en `densas` las orejas de `accion`, que ya tiene puesta la cabeza corregida. `en_rumbo`: cómo se ve desde un camino que dobla."""
    huesos = ob.data.bones
    if any(h not in huesos for par in CADENAS for h in par):
        return
    n = len(densas[CUELGAN])
    P.mostrar(ob, original)
    G = P.muestrear(ob, [CUELGAN, *(h for par in CADENAS for h in par)], range(n))
    P.mostrar(ob, accion)
    cabeza = [m.to_quaternion() for m in P.muestrear(ob, [CUELGAN], range(n))[CUELGAN]]
    de_mas = np.zeros((n, 3))
    for k, (a, b) in enumerate(zip(G[CUELGAN], cabeza)):
        q = b @ a.to_quaternion().inverted()
        eje, angulo = (q if q.w >= 0 else -q).to_axis_angle()
        de_mas[k] = np.array(eje) * angulo
    de_mas = en_rumbo(de_mas)
    base = atraso(de_mas, *RESORTE[0], TOPE[0], ciclo)
    punta = atraso(de_mas + base, *RESORTE[1], TOPE[1], ciclo)
    if not ciclo:
        x = np.minimum(1, np.arange(n)[::-1] / CALMA)[:, None]
        base, punta = base * x * x * (3 - 2 * x), punta * x * x * (3 - 2 * x)
    base, punta = en_rumbo(base, -1), en_rumbo(punta, -1)
    for par in CADENAS:
        lleva = cabeza
        for h, suma in zip(par, (base, punta)):
            padre = huesos[h].parent.name
            cuelga = huesos[padre].matrix_local.inverted() @ huesos[h].matrix_local
            suyas = K.numeros([(G[padre][k] @ cuelga).inverted() @ G[h][k] for k in range(n)])
            gira, r = [], cuelga.to_quaternion()
            for k in range(n):
                v = Vector(suma[k])
                en = lleva[k] @ r
                q = en.inverted() @ (Quaternion(v.normalized(), v.length) if v.length > 1e-8 else Quaternion()) @ en @ Quaternion(suyas[k, 3:])
                if k and q.dot(Quaternion(densas[h][k - 1, 3:])) < 0:
                    q = -q
                densas[h][k] = [*suyas[k, :3], *q]
                gira.append(en @ q)
            lleva = gira
