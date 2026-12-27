"""Golpes estilizados de espada a una mano: el otro brazo queda libre y el cuerpo puede girar, saltar y dar vueltas.

Usa las piernas y el brazo armado de `animador.py`. Lo que cambia respecto de la espada larga:
- Mano, hoja y brazo libre se piden vistos desde el pecho (rumbo 0 = hacia donde mira el pecho): en un giro el brazo va quieto y gira el cuerpo.
- La muñeca casi no pesa (`suelta`): manda la silueta.
- La hoja se estira sola con la velocidad de la punta (`ESTIRA`), como los cuadros corridos de un dibujo animado.
"""
import numpy as np

import animador as N
from animador import X, Y, Z, curva, eje, giro, marco, mundo, norm, rumbo

ESTIRA, LENTA, RAPIDA = .32, 14.0, 42.0      # cuánto crece la hoja y entre qué velocidades de la punta (m/s)
PIE = 60


def K(t, cadera, gira_cadera, gira_pecho, mano, hoja, libre, mira=0):
    """Una pose entera. `mano`: (rumbo, altura, metros) desde el medio de los hombros; `libre`: (rumbo, altura, fracción del brazo)."""
    return dict(t=t, cadera=cadera, gira_cadera=gira_cadera, gira_pecho=gira_pecho, mano=mano, hoja=hoja, libre=libre, mira=mira)


def al_aire(c, f, t, cad, Rh):
    """Piernas sin suelo: los pies van colgados de la cadera y dan vueltas con ella."""
    pies = {}
    for l in N.LADOS:
        k = f["aire"][l]
        x, y, z, yaw, cab = curva([q[0] for q in k], [[*q[1], *q[2:]] for q in k], t)
        H = cad + Rh @ (c.P[l + "UpperLeg"] - c.P["Hips"])
        tob = cad + Rh @ mundo((x, y, z))
        n, L = tob - H, sum(c.largo[l + "pierna"]) * .992
        tob = H + norm(n) * min(np.linalg.norm(n), L)
        Yw = Rh @ eje(Z, yaw)
        pies[l] = dict(H=H, tob=tob, Yw=Yw, Rh=Rh, Rp=Yw @ eje(X, cab), cab=cab, yaw=yaw, vuela=.5)
    return pies


def a_medida(c, f):
    """La misma ficha para otro cuerpo: lo que pisa crece con la pierna y lo que toma, con el brazo. Las fichas se escriben para el humano."""
    kp, kb = getattr(c, "medidas", (1, 1))
    if kp == kb == 1:
        return f
    plano = lambda p: tuple(x * kp for x in p)
    paso = lambda p: (*p[:3], plano(p[3]), p[4], p[5] * kp, *([[(k[0], plano(k[1]), k[2], k[3] * kp, k[4]) for k in p[6]]] if len(p) > 6 else []))
    f = dict(f, pies={l: (plano(p), y) for l, (p, y) in f["pies"].items()}, pasos=[paso(p) for p in f["pasos"]], y=f["y"] * kp,
             claves=[dict(k, cadera=plano(k["cadera"]), mano=(*k["mano"][:2], k["mano"][2] * kb)) for k in f["claves"]])
    if "aire" in f:
        f["aire"] = {l: [(k[0], plano(k[1]), *k[2:]) for k in v] for l, v in f["aire"].items()}
    if "vuela" in f:
        f["vuela"] = [(k[0], plano(k[1]), *k[2:]) for k in f["vuela"]]
    return f


def orejas(c, cuadros, atrasa=(3, 6)):
    """Las orejas llegan tarde: cada tramo repite el giro que tenía la cabeza unos cuadros antes."""
    G = [q["G"]["Head"] for q in cuadros]
    pasa = [np.zeros(3)]                    # el giro de cada cuadro, para sumar más de media vuelta sin que cambie de lado
    for A, B in zip(G, G[1:]):
        R = B @ A.T
        w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
        pasa.append(norm(w) * np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)) if np.linalg.norm(w) > 1e-9 else np.zeros(3))
    for l in N.LADOS:
        if l + "Ear1" not in c.P:
            return
        for i, q in enumerate(cuadros):
            for tramo, n in zip(("Ear1", "Ear2"), atrasa):
                w = -G[i].T @ sum((pasa[k] for k in range(max(1, i - n + 1), i + 1)), np.zeros(3))
                a = np.degrees(np.linalg.norm(w))
                q["G"][l + tramo] = G[i] @ eje(w, min(a, 34 if n == atrasa[0] else 58)) if a > .1 else G[i]


def pierna(c, l, q, yaw_cadera, aire):
    a, b = c.largo[l + "pierna"]
    if not aire:
        rod, p, r = N.rodilla(c, l, q["H"], q["tob"], q["yaw"], yaw_cadera)
    else:
        n = q["tob"] - q["H"]
        r, u = min(np.linalg.norm(n), (a + b) * .9995), norm(n)
        frente = q["Yw"] @ (-Y)
        if hasattr(c, "talla"):
            frente = q["Rh"] @ N.con_la_pierna(q["Rh"].T @ u, q["Rh"].T @ frente)      # respecto del cuerpo: vale cabeza abajo
        p = norm(frente - (frente @ u) * u)
        x = (a * a - b * b + r * r) / (2 * r)
        rod = q["H"] + u * x + p * np.sqrt(max(a * a - x * x, 0))
    q["dobla"] = 180 - np.degrees(np.arccos(np.clip((a * a + b * b - r * r) / (2 * a * b), -1, 1)))
    return rod, p


def cuerpo(c, f):
    P, claves = c.P, f["claves"]
    n, aire = round(f["dura"] * N.FPS) + 1, "aire" in f
    ts = [k["t"] for k in claves]
    canal = lambda nombre, t: curva(ts, [np.atleast_1d(k[nombre]) for k in claves], t)
    fp = dict(f, brazos=True)                # el pie que vuela sigue al cuerpo
    medio0 = (P["LeftUpperArm"] + P["RightUpperArm"]) / 2
    talones = {}
    if not aire:
        crudo = [N.apoyar(c, fp, i / N.FPS, mundo(canal("cadera", i / N.FPS)), giro(*canal("gira_cadera", i / N.FPS)), None)[0] for i in range(n)]
        talones = {l: N.alisar(np.array([[q[l]["cab"]] for q in crudo], float), 3)[:, 0] for l in N.LADOS}
    # la cabeza busca al rival: en un giro se queda atrás y llega antes que el cuerpo
    gp = np.array([canal("gira_pecho", i / N.FPS)[0] for i in range(n)])
    busca = np.clip((-gp + 180) % 360 - 180, -68, 68) + [canal("mira", i / N.FPS)[0] for i in range(n)]
    busca = N.alisar(busca[:, None], 4)[:, 0]
    cuadros = []
    for i in range(n):
        t, G, Q = i / N.FPS, {}, {}
        cad, gc, g = mundo(canal("cadera", t)), canal("gira_cadera", t), canal("gira_pecho", t)
        Rh = giro(*gc)
        if aire:
            pies = al_aire(c, f, t, cad, Rh)
        else:
            pies, cad = N.apoyar(c, fp, t, cad, Rh, {l: talones[l][i] for l in N.LADOS})
        G.update(Root=np.eye(3), Hips=Rh, Chest=giro(*g), Spine=giro(*((gc + g) / 2)))
        Q.update(Root=P["Root"], Hips=cad)
        for l in N.LADOS:
            q = pies[l]
            rod, p = pierna(c, l, q, gc[0], aire)
            for hueso, nuevo, viejo in (("UpperLeg", rod - q["H"], P[l + "LowerLeg"] - P[l + "UpperLeg"]),
                                        ("LowerLeg", q["tob"] - rod, P[l + "Foot"] - P[l + "LowerLeg"])):
                polo = np.cross(np.cross(q["tob"] - q["H"], p), nuevo) if hasattr(c, "talla") else p     # la bisagra: vale aun con la pierna plegada
                G[l + hueso] = marco(nuevo, polo) @ marco(viejo, -Y).T
            vuelo = 0 if q["vuela"] is None else np.sin(np.pi * q["vuela"])
            G[l + "Foot"] = q["Rp"]
            G[l + "Toes"] = q["Yw"] @ eje(X, max(0, q["cab"]) * (.6 + .4 * aire) * vuelo + min(0, q["cab"]))
            Q[l + "UpperLeg"], Q[l + "LowerLeg"], Q[l + "Foot"] = q["H"], rod, q["tob"]
        if f.get("marco") == "pecho":
            alza = curva([k[0] for k in f["alza"]], [[k[1]] for k in f["alza"]], t)[0] if "alza" in f else 0      # levanta la cara al caer
            G["Head"], G["Neck"] = G["Chest"] @ giro(0, 12 - alza, 0), G["Chest"] @ giro(0, 6 - alza * .4, 0)
        else:
            G["Head"] = giro(g[0] + busca[i], g[1] * .15, g[2] * .3)
            G["Neck"] = giro(g[0] + busca[i] * .45, g[1] * .6 + f.get("cuello", 0), g[2] * .6)
        for b in ("Spine", "Chest", "Neck", "Head"):
            Q[b] = Q[c.padre[b]] + G[c.padre[b]] @ (P[b] - P[c.padre[b]])
        F = G["Chest"] if f.get("marco") == "pecho" else eje(Z, g[0])
        q = dict(G=G, Q=Q, pies=pies, F=F, medio=Q["Chest"] + G["Chest"] @ (medio0 - P["Chest"]), suelta=f.get("suelta", .08), lados=f.get("manos_en", ("Right",)))
        q["d"] = F @ norm(N.arco(ts, [rumbo(*k["hoja"]) for k in claves], t))
        hacia = F @ norm(N.arco(ts, [rumbo(*k["mano"][:2]) for k in claves], t))
        q["puno"] = q["medio"] + hacia * curva(ts, [[k["mano"][2]] for k in claves], t)[0]
        sube = np.degrees(np.arccos(np.clip(-(hacia @ G["Chest"])[2], -1, 1)))
        q["abre"] = np.array([np.clip(sube, 18, 125) if "Left" in q["lados"] else 0, np.clip(sube, 18, 125)])
        q["libre"] = F @ norm(N.arco(ts, [rumbo(*k["libre"][:2]) for k in claves], t)), curva(ts, [[k["libre"][2]] for k in claves], t)[0]
        cuadros.append(q)
    return cuadros


def brazo_libre(c, q, l="Left"):
    P, (a, b), pecho = c.P, c.largo[l + "brazo"], q["G"]["Chest"]
    s, (u, extiende) = (1 if l == "Left" else -1), q["libre"]
    clav = l + "Shoulder"
    q["Q"][clav] = q["Q"]["Chest"] + pecho @ (P[clav] - P["Chest"])
    desde = pecho @ norm(np.array([.75 * s, -.55, -.1]))
    ax = np.cross(desde, u)
    g = np.degrees(np.arctan2(np.linalg.norm(ax), desde @ u))
    q["G"][clav] = (eje(ax, min(30, g * .32)) if g > .1 else np.eye(3)) @ pecho
    S = q["Q"][clav] + q["G"][clav] @ (P[l + "UpperArm"] - P[clav])
    r = (a + b) * np.clip(extiende, .35, .995)
    x = (a * a - b * b + r * r) / (2 * r)
    polo = pecho @ norm(np.array([.55 * s, .45, -.7]))        # el codo, abajo y hacia afuera
    p = norm(polo - (polo @ u) * u)
    codo, mano = S + u * x + p * np.sqrt(max(a * a - x * x, 0)), S + u * r
    brazo0, ante0, u0 = P[l + "LowerArm"] - P[l + "UpperArm"], P[l + "Hand"] - P[l + "LowerArm"], norm(P[l + "Hand"] - P[l + "UpperArm"])
    p0 = norm(brazo0 - (brazo0 @ u0) * u0)
    Gf = marco(mano - codo, p) @ marco(ante0, p0).T
    q["G"].update({l + "UpperArm": marco(codo - S, p) @ marco(brazo0, p0).T, l + "LowerArm": Gf, l + "Hand": Gf})
    q["Q"].update({l + "UpperArm": S, l + "LowerArm": codo, l + "Hand": mano})


def desenrollar(cuadros, f):
    """Si el antebrazo dio una vuelta entera durante el golpe, la deshace mientras vuelve a la guardia: el giro queda repartido y no se ve."""
    for l in cuadros[0]["lados"]:
        desenrollar_uno(cuadros, f, l)


def desenrollar_uno(cuadros, f, l):
    vueltas = np.round(cuadros[-1]["tuerce"][l] / 360)
    desde = f.get("vuelve", f["corte"][1] if "corte" in f else 0)
    for i, q in enumerate(cuadros):
        u = N.suave((i / N.FPS - desde) / max(f["dura"] - desde, .01))
        largo = norm(q["Q"][l + "Hand"] - q["Q"][l + "LowerArm"])
        q["G"][l + "LowerArm"] = eje(largo, -.6 * 360 * vueltas * u) @ q["G"][l + "LowerArm"]


def resolver(c, f):
    f = a_medida(c, f)
    cuadros = cuerpo(c, f)
    orejas(c, cuadros)
    manos = f.get("manos_en", ("Right",))    # con las dos en el mango no queda brazo libre
    if "Left" not in manos:
        for q in cuadros:
            brazo_libre(c, q)
    N.brazos(c, cuadros, dict(f, lados=manos, rodar=f.get("rodar", 1.5)))
    desenrollar(cuadros, f)
    punta = np.array([q["puno"] + q["d"] * getattr(c, "hoja", .97) for q in cuadros])
    v = np.r_[0, np.linalg.norm(np.diff(punta, axis=0), axis=1) * N.FPS]
    estira = N.alisar((1 + f.get("estira", ESTIRA) * N.suave((v - LENTA) / (RAPIDA - LENTA)))[:, None], 1)[:, 0]
    for i, q in enumerate(cuadros):
        q["estira"], q["punta"] = estira[i], punta[i]
        if "molinete" in f:                 # la espada da vueltas en la mano, que queda quieta
            ts, gs = zip(*f["molinete"])
            q["W"] = eje(q["W"][:, 2], curva(ts, [[g] for g in gs], i / N.FPS)[0]) @ q["W"]
        if "vuela" in f:                    # la espada suelta: [(t, (izquierda, adelante, arriba) desde la mano, vueltas en grados)]
            ts = [k[0] for k in f["vuela"]]
            v = curva(ts, [[*k[1], k[2]] for k in f["vuela"]], i / N.FPS)
            q["suelto"], q["W"] = mundo(v[:3]), eje(Z, v[3]) @ q["W"]
    return cuadros


def escribir(rig, c, cuadros, nombre):
    from mathutils import Quaternion
    accion = N.escribir(rig, c, cuadros, nombre)
    arma = rig.pose.bones["Weapon"]
    for i, q in enumerate(cuadros):
        t = getattr(c, "arma", 1.0)
        arma.scale = (t, t * q["estira"], t)
        if "suelto" in q:
            arma.location = (c.base["Weapon"].T @ q["G"]["RightHand"].T @ q["suelto"]).tolist()
            arma.keyframe_insert("location", frame=i)
        arma.keyframe_insert("scale", frame=i)
    for b, cu in c.dedos.get("Left", {}).items():    # la mano libre, en puño: abierta se veía floja
        rig.pose.bones[b].rotation_quaternion = Quaternion().slerp(Quaternion(cu), .9)
        rig.pose.bones[b].keyframe_insert("rotation_quaternion", frame=0)
    return accion


def revisar(c, cuadros, f):
    v = np.r_[0, np.linalg.norm(np.diff([q["punta"] for q in cuadros], axis=0), axis=1) * N.FPS]
    z = np.array([q["punta"][2] for q in cuadros])
    texto = "punta %.0f m/s (%.2f), más baja %.0f cm (%.2f)" % (v.max(), v.argmax() / N.FPS, 100 * z.min(), z.argmin() / N.FPS)
    peor = {}
    for i in range(1, len(cuadros)):
        A, B = cuadros[i - 1]["G"], cuadros[i]["G"]
        for b in B:
            pa = c.padre.get(b)
            if pa in B:
                g = N.angulo(A[pa].T @ A[b], B[pa].T @ B[b])
                if g > peor.get(b, (0,))[0]:
                    peor[b] = (g, i / N.FPS)
    texto += "\n  giro por cuadro: " + ", ".join("%s %.0f° (%.2f)" % (b, *x) for b, x in sorted(peor.items(), key=lambda x: -x[1][0])[:6])
    bajo = min((q["Q"][l + "Foot"][2] + (q["G"][l + "Foot"] @ (c.P[l + "Toes"] - c.P[l + "Foot"]))[2] - c.P[l + "Toes"][2], i / N.FPS) for i, q in enumerate(cuadros) for l in N.LADOS)
    cad = np.array([q["Q"]["Hips"][2] for q in cuadros])
    texto += "\n  pie más bajo %.1f cm (%.2f); cadera %.0f a %.0f cm; brazo corto %.0f cm; muñeca flex %.0f desv %.0f" % (
        100 * bajo[0], bajo[1], 100 * cad.min(), 100 * cad.max(), 100 * max(q["mide"]["Right"]["corto"] for q in cuadros),
        max(abs(q["mide"]["Right"]["flexion"]) for q in cuadros), max(abs(q["mide"]["Right"]["desvia"]) for q in cuadros))
    tuerce = np.array([q["tuerce"]["Right"] for q in cuadros])
    print(texto + "; antebrazo tuerce %.0f a %.0f°" % (tuerce.min(), tuerce.max()))
