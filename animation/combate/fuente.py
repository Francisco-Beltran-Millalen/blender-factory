"""Lee la pose de un clip ya hecho y la traduce a canales del animador, para que el siguiente golpe arranque ahí."""
from types import SimpleNamespace

import numpy as np

from animar import Animador
from glb import Glb
from libre import rumbo
from motor import LADOS, eje, giro, mat, norm, quat, slerp


def orto(M):
    u, _, vt = np.linalg.svd(M)
    return u @ vt


def angulos(R):
    """Inversa de `motor.giro`: (guiñada, inclinación, ladeo) en grados."""
    p = np.arcsin(np.clip(-R[1, 2], -1, 1))
    y = np.arctan2(R[0, 2], R[2, 2])
    z = np.arctan2(R[1, 0], R[1, 1])
    return np.degrees([y, p, -z])


def pose(cuerpo, ruta, clip, cuadro):
    """Pose local de un clip de cualquier biblioteca, con los nodos del cuerpo base (se emparejan por nombre)."""
    g = Glb(ruta)
    nombres = [n.get("name") for n in g.j["nodes"]]
    T, R, S = (x.copy() for x in cuerpo.reposo)
    for (nodo, ruta_), (_, val) in g.animacion(clip).items():
        i = cuerpo.n[nombres[nodo]]
        v = val[min(cuadro, len(val) - 1)].astype(float)
        if ruta_ == "translation":
            T[i] = v
        elif ruta_ == "rotation":
            R[i] = mat(v)
        else:
            S[i] = v
    return T, R, S


def canales(cuerpo, loc, hf=.15):
    """Canales, marco del arma y pies de una pose, medidos contra la base de guardia."""
    c = cuerpo
    base = Animador.base(SimpleNamespace(c=c), "guardia")
    G, P = base["G"], base["P"]
    rot = lambda n: c.rot(loc, n)
    pos = lambda n: c.pos(loc, n)
    Dh = rot("Hips") @ G["Hips"].T
    Ds = rot("Spine") @ G["Spine"].T
    Dc = rot("Chest") @ G["Chest"].T
    Dcab = mat(slerp(np.array([0, 0, 0, 1.0]), quat(Dc), hf))
    raiz = (pos("Root") - P["Root"]) / c.pierna
    v = dict(root=(raiz[0], raiz[2]), hrot=angulos(Dh), spine=angulos(Dh.T @ Ds), chest=angulos(Ds.T @ Dc),
             head=angulos(Dcab.T @ rot("Head") @ G["Head"].T), hf=hf,
             hips=(pos("Hips") - P["Hips"] - (pos("Root") - P["Root"])) / c.pierna)
    Qc = rot("Chest") @ c.Gg[c.n["Chest"]].T
    F = rumbo(Qc)
    O = (pos("LeftUpperArm") + pos("RightUpperArm")) / 2
    Rs = rot("RightHand") @ c.mano_rel["Right"].T
    g = pos("RightHand") - Rs @ c.muneca["Right"]
    local = F.T @ Rs
    polo = {}
    for l in LADOS:
        s, e, w = pos(l + "UpperArm"), pos(l + "LowerArm"), pos(l + "Hand")
        u = norm(w - s)
        polo[l] = F.T @ norm((e - s) - ((e - s) @ u) * u)
    Z = Rs.T @ rot("LeftHand") @ c.mano_rel["Left"].T
    arma = dict(p=F.T @ (g - O) / c.brazo, d=local[:, 2].copy(), e=local[:, 1].copy(), polo=polo,
                fi=float(np.degrees(np.arctan2(Z[1, 0], Z[0, 0]))))
    pies = {}
    for l in LADOS:
        M = rot(l + "Foot") @ G[l + "Foot"].T
        yaw, cab, _ = angulos(M)
        bola = pos(l + "Toes")
        tobillo = bola - giro((yaw, 0, 0)) @ (P[l + "Toes"] - P[l + "Foot"])
        d = (tobillo - P[l + "Foot"] - (pos("Root") - P["Root"])) / c.pierna
        pies[l] = dict(x=float(d[0]), alto=float(d[1]), z=float(d[2]), giro=float(yaw), talon=float(cab))
    return v, arma, pies


def fundir(cuerpo, cuadros, origen, n):
    """Corrige los primeros `n` cuadros para que el cero sea exactamente `origen`, sin saltos."""
    primero = tuple(x.copy() for x in cuadros[0])
    I = np.array([0, 0, 0, 1.0])
    for t in range(min(n, len(cuadros))):
        u = t / n
        w = 1 - u * u * (3 - 2 * u)
        T, R, S = cuadros[t]
        for i in cuerpo.piel:
            dR = orto(origen[1][i]) @ orto(primero[1][i]).T
            R[i] = mat(slerp(I, quat(dR), w)) @ R[i]
            T[i] = T[i] + w * (origen[0][i] - primero[0][i])
    for loc in cuadros[:n]:
        cuerpo.aplicar_ayudas(loc)
