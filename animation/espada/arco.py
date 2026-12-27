"""Arco: postura, tensar, sostener y soltar. Referencia: Myths of Gallantium (combat-godot/work/referencias/gallantium-arquero-golem, 0:14 a 0:21).

En el juego estos clips mueven sólo de la columna hacia arriba, encima de las piernas que caminan; por eso la cadera siempre mira al frente.
Las manos se piden en metros desde el medio de los hombros, (izquierda, adelante, arriba), sin girar con el pecho: la flecha apunta siempre derecho.
"""
import numpy as np

import animador as N
import una_mano as U
from animador import X, Y, Z, curva, eje, marco, mundo, norm, rumbo

ARMA = "bow"
PIES = {"Left": ((.13, .20), 4), "Right": ((-.17, -.18), -34)}
FICHAS = {}


def P(t, pecho, izquierda, derecha, asta, cuerda, baja=.0):
    """`asta`: rumbo de la punta de arriba del arco; `cuerda`: 1 con los dedos en la cuerda, 0 con la mano suelta."""
    k = U.K(t, (0, 0, .88 - baja), (0, 2, 0), pecho, (0, 0, .5), (0, 0), (0, 0, .8))
    return dict(k, izquierda=izquierda, derecha=derecha, asta=asta, cuerda=cuerda)


def ficha(nombre, dura, claves, **mas):
    FICHAS[nombre] = dict(dict(nombre=nombre, dura=dura, cortes=[], claves=claves, pies=PIES, pasos=[], y=0), **mas)


GUARDIA = dict(pecho=(-14, 7, 0), izquierda=(.27, .26, -.36), derecha=(-.27, .14, -.44), asta=(-30, 52), cuerda=0)
ENGANCHA = dict(pecho=(-46, 6, 0), izquierda=(.03, .46, -.10), derecha=(-.01, .27, -.10), asta=(-90, 74), cuerda=1)
TENSA = dict(pecho=(-68, 1, 2), izquierda=(-.03, .67, .085), derecha=(-.055, .035, .085), asta=(-90, 82), cuerda=1)
SUELTA = dict(pecho=(-76, -1, 3), izquierda=(-.01, .68, .06), derecha=(-.20, -.20, .06), asta=(-60, 78), cuerda=.4)


def respira(t, u):
    return P(t, **dict(GUARDIA, pecho=(-14, 7 + 1.5 * u, 0), izquierda=(.27, .26, -.36 - .008 * u), derecha=(-.27, .14, -.44 - .008 * u)))


CICLO = 2.4
ficha("guard-loop", 3 * CICLO, [respira(CICLO * i / 2, i % 2) for i in range(7)], ciclo=(CICLO, 2 * CICLO))
ficha("draw", .62, [P(0, **GUARDIA), P(.16, **ENGANCHA), P(.22, **dict(ENGANCHA, pecho=(-50, 5, 0))),
                    P(.52, **dict(TENSA, pecho=(-67, 1, 2))), P(.62, **TENSA)])
TIEMBLA = 1.2
ficha("draw-hold-loop", 3 * TIEMBLA, [P(TIEMBLA * i / 2, **dict(TENSA, pecho=(-68 - .8 * (i % 2), 1, 2), izquierda=(-.03, .67, .085 + .004 * (i % 2)))) for i in range(7)],
      ciclo=(TIEMBLA, 2 * TIEMBLA))
ficha("loose", .46, [P(0, **TENSA), P(.07, **SUELTA), P(.20, **dict(SUELTA, pecho=(-74, 0, 3), izquierda=(0, .66, .03))),
                     P(.46, **dict(ENGANCHA, derecha=(-.16, .12, -.20), cuerda=.2))])


def mano_en(c, q, l, meta, polo):
    """Clavícula, brazo y antebrazo hasta la muñeca `meta`. Devuelve el giro del antebrazo."""
    R, (a, b), pecho, s = c.P, c.largo[l + "brazo"], q["G"]["Chest"], 1 if l == "Left" else -1
    clav = l + "Shoulder"
    q["Q"][clav] = q["Q"]["Chest"] + pecho @ (R[clav] - R["Chest"])
    desde, hacia = pecho @ norm(np.array([.75 * s, -.55, -.1])), norm(meta - q["Q"][clav])
    ax = np.cross(desde, hacia)
    g = np.degrees(np.arctan2(np.linalg.norm(ax), desde @ hacia))
    q["G"][clav] = (eje(ax, min(26, g * .3)) if g > .1 else np.eye(3)) @ pecho
    S = q["Q"][clav] + q["G"][clav] @ (R[l + "UpperArm"] - R[clav])
    n = meta - S
    u, r = norm(n), min(np.linalg.norm(n), (a + b) * .995)
    q.setdefault("corto", {})[l] = np.linalg.norm(n) - r
    x = (a * a - b * b + r * r) / (2 * r)
    p = norm(polo - (polo @ u) * u)
    codo, mano = S + u * x + p * np.sqrt(max(a * a - x * x, 0)), S + u * r
    brazo0, ante0, u0 = R[l + "LowerArm"] - R[l + "UpperArm"], R[l + "Hand"] - R[l + "LowerArm"], norm(R[l + "Hand"] - R[l + "UpperArm"])
    p0 = norm(brazo0 - (brazo0 @ u0) * u0)
    Gf = marco(mano - codo, p) @ marco(ante0, p0).T
    q["G"].update({l + "UpperArm": marco(codo - S, p) @ marco(brazo0, p0).T, l + "LowerArm": Gf})
    q["Q"].update({l + "UpperArm": S, l + "LowerArm": codo, l + "Hand": mano})
    return Gf


def poner_mano(c, q, l, Gf, H):
    """La mano en `H`; el antebrazo se lleva más de la mitad del giro a lo largo."""
    d, R = norm(q["Q"][l + "Hand"] - q["Q"][l + "LowerArm"]), H @ Gf.T
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    tw = (np.degrees(2 * np.arctan2(w @ d, 1 + np.trace(R))) + 180) % 360 - 180
    q["G"].update({l + "LowerArm": eje(d, tw * .6) @ Gf, l + "Hand": H})
    q.setdefault("tuerce", {})[l] = tw


def entre(A, B, u):
    R = B @ A.T
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    g = np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))
    return (eje(w, g * u) if g > .01 else np.eye(3)) @ A


def resolver(c, f):
    cuadros, ks = U.cuerpo(c, f), f["claves"]
    ts = [k["t"] for k in ks]
    for i, q in enumerate(cuadros):
        t = i / N.FPS
        izq, der = (q["medio"] + mundo(curva(ts, [k[n] for k in ks], t)) for n in ("izquierda", "derecha"))
        asta, u = norm(N.arco(ts, [rumbo(*k["asta"]) for k in ks], t)), curva(ts, [[k["cuerda"]] for k in ks], t)[0]
        filo = norm(-Y - (-Y @ asta) * asta)
        W = np.array([asta, filo, np.cross(asta, filo)]).T
        pecho = q["G"]["Chest"]
        H = W @ c.agarre["Left"]["M"].T
        poner_mano(c, q, "Left", mano_en(c, q, "Left", izq - H @ c.agarre["Left"]["punto"], pecho @ np.array([.6, .3, -.75])), H)
        q["asta"], q["filo"], q["empuna"], q["muesca"] = asta, filo, izq, der
        # la derecha engancha la cuerda con el codo alto, en línea con la flecha
        Hc = W @ c.agarre["Right"]["M"].T
        polo = norm((1 - u) * (pecho @ np.array([-.5, .5, -.7])) + u * np.array([-.55, .45, .35]))
        Gf = mano_en(c, q, "Right", der - u * (Hc @ c.agarre["Right"]["punto"]), polo)
        poner_mano(c, q, "Right", Gf, entre(Gf, Hc, u))
    return cuadros


def revisar(c, cuadros, f):
    q = cuadros[-1]
    print("  brazo corto (cm)", {l: round(100 * max(x["corto"][l] for x in cuadros), 1) for l in N.LADOS}, "antebrazo tuerce",
          {l: [round(min(x["tuerce"][l] for x in cuadros)), round(max(x["tuerce"][l] for x in cuadros))] for l in N.LADOS},
          "flecha", np.round(norm(q["empuna"] - q["muesca"]), 2), "tensa %.2f m" % np.linalg.norm(q["empuna"] - q["muesca"]))


def escribir(rig, c, cuadros, nombre):
    return N.escribir(rig, c, cuadros, nombre)      # el arco no se ve aquí: el juego lo monta en `LeftHand` con `montaje`


def montaje(c):
    """El arco respecto del hueso `LeftHand`: ejes del modelo (X, Y, Z) y origen."""
    A, B = c.agarre["Left"], c.base["LeftHand"]
    d, f = A["d"], A["f"]
    return [np.round(B.T @ v, 6).tolist() for v in (np.cross(d, f), d, f, A["punto"])]
