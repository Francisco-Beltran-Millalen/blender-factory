"""Prueba `revisar_cuerpo.py` con poses armadas a mano, de las que se sabe el ángulo sin medirlo.

    python3 generador/probar_revisar_cuerpo.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from revisar_cuerpo import ABAJO, ARRIBA, COSTADO, FRENTE, Cuerpo, faltas  # noqa: E402

LARGOS = {"UpperArm": 0.21, "LowerArm": 0.18, "UpperLeg": 0.26, "LowerLeg": 0.33, "Foot": 0.14}
TODOS = ("Hips", "Spine", "Chest", "Neck", "Head")


class Maniqui:
    """Un esqueleto de pie en la postura anatómica neutra, con los ejes de hueso iguales a los del mundo salvo la mano,
    que lleva los dedos en Y."""

    def __init__(self):
        lugar = {"Hips": (0, 0.7, 0), "Spine": (0, 0.8, 0), "Chest": (0, 0.9, 0), "Neck": (0, 1.1, 0),
                 "Head": (0, 1.2, 0)}
        for lado, x in (("Left", 1.0), ("Right", -1.0)):
            lugar.update({lado + "Shoulder": (0.03 * x, 1.05, 0), lado + "UpperArm": (0.14 * x, 1.05, 0),
                          lado + "LowerArm": (0.14 * x, 0.84, 0), lado + "Hand": (0.14 * x, 0.66, 0),
                          lado + "UpperLeg": (0.08 * x, 0.66, 0), lado + "LowerLeg": (0.08 * x, 0.40, 0),
                          lado + "Foot": (0.08 * x, 0.07, 0), lado + "Toes": (0.08 * x, 0.02, 0.13)})
        self.reposo = {}
        for h, p in lugar.items():
            m = np.eye(4)
            m[:3, 3] = p
            if h.endswith("Hand"):
                m[:3, :3] = np.array([[1.0, 0, 0], [0, -1, 0], [0, 0, -1]])
            self.reposo[h] = m


def girar(eje, grados):
    a, (x, y, z) = np.radians(grados), np.asarray(eje, float)
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def medir(lado="Right", brazo=np.eye(3), codo=0.0, palma=0.0, muneca=0.0, rodilla=0.0):
    """El maniquí con el hombro girado `brazo`, el codo y la rodilla doblados y la palma girada (+ = hacia arriba)."""
    m = Maniqui()
    c = Cuerpo(m)
    costado = np.array([1.0, 0, 0])
    adentro = -1.0 if lado == "Left" else 1.0
    antebrazo = brazo @ girar(costado, -codo)
    mano = antebrazo @ girar(ABAJO, adentro * palma) @ girar(costado, -muneca)
    canilla = girar(costado, rodilla)
    D = {h: np.eye(3) for h in m.reposo}
    D.update({lado + "UpperArm": brazo, lado + "LowerArm": antebrazo, lado + "Hand": mano,
              lado + "LowerLeg": canilla, lado + "Foot": canilla, lado + "Toes": canilla})
    P = dict(c.lugar)
    P[lado + "LowerArm"] = P[lado + "UpperArm"] + brazo @ ABAJO * LARGOS["UpperArm"]
    P[lado + "Hand"] = P[lado + "LowerArm"] + antebrazo @ ABAJO * LARGOS["LowerArm"]
    P[lado + "Foot"] = P[lado + "LowerLeg"] + canilla @ ABAJO * LARGOS["LowerLeg"]
    P[lado + "Toes"] = P[lado + "Foot"] + canilla @ (c.lugar[lado + "Toes"] - c.lugar[lado + "Foot"])
    pose = {h: ((D[h] @ c.giro[h])[None], P[h][None]) for h in m.reposo}
    return c.medir(pose), P


def igual(nombre, valor, esperado):
    assert abs(float(np.squeeze(valor)) - esperado) < 0.5, "%s: %.1f, se esperaba %.1f" % (
        nombre, float(np.squeeze(valor)), esperado)


def rotado(lado, grados):
    """El brazo colgando, rotado sobre su largo: positivo hacia afuera."""
    return girar(ARRIBA, grados if lado == "Left" else -grados)


for lado in ("Left", "Right"):
    afuera = COSTADO[lado]
    en_cruz = girar(FRENTE, 90.0 if lado == "Left" else -90.0)

    # reposo: nada gira, nada falta
    m, _ = medir(lado)
    assert not faltas(m), faltas(m)

    # regla: hombro rotado hacia adentro, doblar el codo lleva la mano al cuerpo; hacia afuera, la aleja
    m, P = medir(lado, rotado(lado, -80.0), codo=90.0)
    igual("rotación interna", m["hombro", "rotacion", lado], -80.0)
    assert (P[lado + "Hand"] - P[lado + "LowerArm"]) @ afuera < -0.15, "la mano no fue hacia el cuerpo"
    m, P = medir(lado, rotado(lado, 60.0), codo=90.0)
    igual("rotación externa", m["hombro", "rotacion", lado], 60.0)
    assert (P[lado + "Hand"] - P[lado + "LowerArm"]) @ afuera > 0.1, "la mano no fue hacia afuera"

    # con el brazo en cruz, la misma rotación interna baja la mano
    m, P = medir(lado, en_cruz @ rotado(lado, -80.0), codo=90.0)
    igual("interna en cruz", m["hombro", "rotacion", lado], -80.0)
    igual("elevación en cruz", m["hombro", "elevacion", lado], 90.0)
    assert (P[lado + "Hand"] - P[lado + "LowerArm"]) @ ABAJO > 0.15, "la mano no bajó"

    # la palma y la muñeca, con el codo a 90°
    m, _ = medir(lado, codo=90.0, palma=70.0)
    igual("supinación", m["antebrazo", "giro", lado], 70.0)
    m, _ = medir(lado, codo=90.0, palma=-70.0, muneca=40.0)
    igual("pronación", m["antebrazo", "giro", lado], -70.0)
    igual("muñeca", m["muneca", "doblez", lado], 40.0)

    # la rodilla dobla hacia atrás sin girar el muslo
    m, _ = medir(lado, rodilla=70.0)
    igual("rodilla", m["rodilla", "flexion", lado], 70.0)
    igual("muslo", m["cadera", "rotacion", lado], 0.0)

    # lo imposible se acusa: el codo doblado al revés aparece como un hombro que pasa su rango
    m, _ = medir(lado, codo=-60.0)
    assert any(f["que"] == "hombro rotacion" for f in faltas(m)), "no acusó el codo al revés"
    m, _ = medir(lado, codo=160.0)
    assert any(f["que"] == "codo flexion" for f in faltas(m)), "no acusó el codo de más"
    m, _ = medir(lado, codo=90.0, muneca=130.0)
    assert any(f["que"] == "muneca doblez" for f in faltas(m)), "no acusó la muñeca"

print("bien")
