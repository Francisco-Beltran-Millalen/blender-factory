"""Quita doblez de muñeca: busca, cuadro a cuadro, hacia dónde sacar cada codo y cuánto rodar el arma (con `relaja=2`,
también cuánto ladearla, poco) y suaviza el resultado. Vale cero en el primer y el último cuadro."""
import hashlib
import os
import pickle

import numpy as np

from motor import LADOS, angulo, dos_huesos, eje, entre, marco, mat, norm, quat, slerp

GIROS = (-75, -60, -45, -30, -15, 0, 15, 30, 45, 60, 75)
CACHE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "combat-godot",
                                      "work", "anim3", "ajustes"))


def guardado(animador, calcular, *fuentes):
    """Buscar es lento: se guarda por el contenido de la ficha, del cuerpo y de estos archivos."""
    c = animador.c
    firma = pickle.dumps((animador.f, c.muneca, c.mano_rel, c.empunadura, animador.T, calcular.__name__))
    for archivo in (__file__,) + fuentes:
        with open(archivo, "rb") as fh:
            firma += fh.read()
    ruta = os.path.join(CACHE, hashlib.md5(firma).hexdigest() + ".pickle")
    if os.path.exists(ruta):
        with open(ruta, "rb") as fh:
            return pickle.load(fh)
    valor = calcular()
    os.makedirs(CACHE, exist_ok=True)
    with open(ruta, "wb") as fh:
        pickle.dump(valor, fh)
    return valor


def girar(W, p):
    """`p` = (rodar, ladear hacia el plano, ladear hacia el filo) en grados, en los ejes del arma."""
    return W @ eje((0, 0, 1), p[0]) @ eje((0, 1, 0), p[1]) @ eje((1, 0, 0), p[2])


def doblez(c, lado, S, muneca, H, polo):
    """(vaivén y torsión de la muñeca en grados, codo) como los deja `Animador.brazo_ik`, sin tocar la pose."""
    codo, mano = dos_huesos(S, muneca, *c.largo[lado + "brazo"], polo)
    u = norm(mano - S)
    p = (codo - S) - ((codo - S) @ u) * u
    d = norm(mano - codo)
    Sg, Eg, Wg = (c.Pg[c.n[lado + k]] for k in ("UpperArm", "LowerArm", "Hand"))
    ug = norm(Wg - Sg)
    ng = norm(np.cross((Eg - Sg) - ((Eg - Sg) @ ug) * ug, ug))
    H0 = marco(mano - codo, norm(np.cross(p, u))) @ marco(Wg - Eg, ng).T @ c.Gg[c.n[lado + "Hand"]]
    q = quat(H @ H0.T)
    if q[3] < 0:
        q = -q
    torsion = 2 * np.arctan2(q[:3] @ d, q[3])
    vaiven = angulo(eje(d, np.degrees(torsion)) @ H0, H)
    return np.degrees(vaiven), np.degrees(torsion), codo


def hombro(c, loc, lado, marco_hombro, muneca):
    """Donde queda el hombro según adónde va la muñeca (la parte de clavícula de `Animador.brazo_ik`)."""
    pecho, P, dg, T = marco_hombro[lado]
    R = entre(dg, pecho.T @ (muneca - P))
    parcial = mat(slerp(np.array([0, 0, 0, 1.0]), quat(R), min(.28, np.radians(22) / max(angulo(np.eye(3), R), 1e-3))))
    return P + pecho @ parcial @ c.Gg[c.n["Chest"]].T @ c.Gg[c.n[lado + "Shoulder"]] @ T


def probar(animador, loc, g, W, fi, polos, antes, p, tronco, hombros):
    """Mejor codo de cada lado para un arma girada `p`: (nota, [giro derecho, izquierdo])."""
    c = animador.c
    W_ = girar(W, p)
    total = (p[0] / 30) ** 2 + (p[1] / 22) ** 2 + (p[2] / 22) ** 2 + float(np.sum(((p - antes[2:]) / 20) ** 2))
    a, ab = tronco
    giros = []
    for k, lado in enumerate(("Right", "Left")):
        Z = eje((0, 0, 1), fi) if lado == "Left" else np.eye(3)
        muneca, H = g + W_ @ Z @ c.muneca[lado], W_ @ Z @ c.mano_rel[lado]
        S = hombro(c, loc, lado, hombros, muneca)
        u = norm(muneca - S)
        notas = []
        for sw in GIROS:
            v, t, codo = doblez(c, lado, S, muneca, H, eje(u, sw) @ polos[lado])
            dentro = max(0.0, .2 - float(np.linalg.norm(codo - a - ab * np.clip((codo - a) @ ab / (ab @ ab), 0, 1)))) / .05
            nota = (max(0, v - 35) / 30) ** 2 + .15 * (v / 60) ** 2 + (max(0, abs(t) - 80) / 40) ** 2
            nota += .5 * (sw / 60) ** 2 + ((sw - antes[k]) / 45) ** 2 + 2 * dentro ** 2
            notas.append((nota, sw))
        nota, sw = min(notas)
        total += nota
        giros.append(sw)
    return total, giros


def buscar(animador, loc, g, W, fi, polos, Qc, antes):
    """(codo derecho, codo izquierdo, rodar, ladear, ladear) en grados. Con `relaja=1` sólo rueda: el filo no cambia."""
    c = animador.c
    tronco = c.pos(loc, "Hips"), c.pos(loc, "Neck") - c.pos(loc, "Hips")
    hombros = {}
    for lado in LADOS:
        clav = c.n[lado + "Shoulder"]
        dg = c.Gg[c.n["Chest"]].T @ (c.Pg[c.n[lado + "Hand"]] - c.Pg[clav])
        hombros[lado] = c.rot(loc, "Chest"), c.pos(loc, lado + "Shoulder"), dg, loc[0][c.n[lado + "UpperArm"]]
    p = np.zeros(3)
    mejor = probar(animador, loc, g, W, fi, polos, antes, p, tronco, hombros)
    ejes = (0,) if animador.f["relaja"] == 1 else (1, 2, 0)
    for paso in (16, 8):
        for k in ejes:
            for signo in (-1, 1):
                otro = p.copy()
                otro[k] += signo * paso
                nota = probar(animador, loc, g, W, fi, polos, antes, otro, tronco, hombros)
                if nota[0] < mejor[0]:
                    mejor, p = nota, otro
    return np.array(mejor[1] + list(p), float)


def suavizar(crudo, T, sigma=3.5, borde=9):
    x = np.array([crudo[t] for t in range(T + 1)])
    r = int(3 * sigma)
    nucleo = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    nucleo /= nucleo.sum()
    y = np.array([np.convolve(np.pad(x[:, k], r, mode="edge"), nucleo, "valid") for k in range(x.shape[1])]).T
    u = np.clip(np.minimum(np.arange(T + 1), T - np.arange(T + 1)) / borde, 0, 1)
    return y * (u * u * (3 - 2 * u))[:, None]


def aplicar(animador, loc, g, W, fi, polos, ajuste):
    c = animador.c
    W = girar(W, ajuste[2:])
    out = {}
    for k, lado in enumerate(("Right", "Left")):
        Z = eje((0, 0, 1), fi) if lado == "Left" else np.eye(3)
        u = norm(g + W @ Z @ c.muneca[lado] - c.pos(loc, lado + "UpperArm"))
        out[lado] = eje(u, ajuste[k]) @ polos[lado]
    return W, out
