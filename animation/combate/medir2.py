"""Medidas propias de los clips pesados: cadena del golpe, velocidad de la cabeza, alcance y cruces con el cuerpo."""
import numpy as np

from motor import angulo, mat, norm, quat, slerp


def orto(M):
    u, _, vt = np.linalg.svd(M)
    return u @ vt


def arma_de(c, P, G):
    """Marco del arma reconstruido desde la mano derecha: (empuñadura, ejes [plano, filo, largo])."""
    r = c.n["RightHand"]
    Rs = orto(G[r]) @ c.mano_rel["Right"].T
    return P[r] - Rs @ c.muneca["Right"], Rs


def dist_segmentos(a, b, c, d):
    u = np.linspace(0, 1, 24)[:, None]
    p, q = a + (b - a) * u, c + (d - c) * u
    return float(np.linalg.norm(p[:, None] - q[None], axis=2).min())


def cruce(c, P, G, largo):
    g, Rs = arma_de(c, P, G)
    d = Rs[:, 2]
    a, b = g + d * largo[0], g + d * largo[1]
    torso = dist_segmentos(a, b, P[c.n["Hips"]], P[c.n["Neck"]])
    cabeza = dist_segmentos(a, b, P[c.n["Head"]], P[c.n["Head"]] + np.array([0, .12, 0]))
    return min(torso, cabeza)


def medir(c, cuadros, ficha, arma):
    """`arma` = dict(largo=(culata, punta), cabeza=distancia, filo=(desde, hasta, adelanto))."""
    datos = []
    for loc in cuadros:
        P, G = c.fk(loc)
        g, Rs = arma_de(c, P, G)
        datos.append(dict(P=P, hips=orto(G[c.n["Hips"]]), chest=orto(G[c.n["Chest"]]),
                          brazo=norm(P[c.n["RightLowerArm"]] - P[c.n["RightUpperArm"]]), eje=Rs[:, 2], g=g, Rs=Rs,
                          cabeza=g + Rs[:, 2] * arma["cabeza"], cruce=cruce(c, P, G, arma["largo"])))
    vel = lambda k: [np.degrees(angulo(datos[i - 1][k], datos[i][k])) * 60 for i in range(1, len(datos))]
    dirv = lambda k: [np.degrees(np.arccos(np.clip(datos[i - 1][k] @ datos[i][k], -1, 1))) * 60 for i in range(1, len(datos))]
    series = dict(cadera=vel("hips"), pecho=vel("chest"), brazo=dirv("brazo"), arma=dirv("eje"))
    cab = [float(np.linalg.norm(datos[i]["cabeza"] - datos[i - 1]["cabeza"]) * 60) for i in range(1, len(datos))]
    marks = ficha.get("marks") or {}
    out = {"cabeza_ms": round(max(cab), 1), "cabeza_en": int(np.argmax(cab)) + 1,
           "cruce_cm": round(min(d["cruce"] for d in datos) * 100), "cruce_en": int(np.argmin([d["cruce"] for d in datos])),
           "cabeza_alto_min_cm": round(min(d["cabeza"][1] for d in datos) * 100)}
    lleva = []
    for i in range(1, len(datos)):
        paso = datos[i]["cabeza"] - datos[i - 1]["cabeza"]
        if np.linalg.norm(paso) * 60 > 12:
            lleva.append((float(norm(paso) @ datos[i]["Rs"][:, 1]), i))
    if lleva:
        dentro = [x for x, i in lleva if marks.get("release", 0) <= i <= marks.get("recover", len(datos))]
        out["filo_adelante_en_golpe"] = [round(min(dentro), 2), round(float(np.mean(dentro)), 2)] if dentro else None
    if "release" in marks:
        a, b = marks["release"] - 2, min([marks["recover"] + 3, len(datos) - 1] + [k - 1 for k in ficha.get("cortes", [])])
        picos = {n: a + int(np.argmax(s[a - 1:b])) for n, s in series.items()}
        out["picos"] = picos
        out["cadena_en_orden"] = picos["cadera"] <= picos["pecho"] <= picos["brazo"] <= picos["arma"]
        out["series"] = {n: [round(float(x)) for x in s[a - 1:b]] for n, s in series.items()}
        out["desde"] = a
        out["velocidades"] = {n: round(float(max(s[a - 1:b]))) for n, s in series.items()}
        pasa = []
        d0, d1, adelanto = arma["filo"]
        for i in range(marks["release"], marks["recover"] + 1):
            d = datos[i]
            for s in np.linspace(d0, d1, 40):
                p = d["g"] + d["Rs"][:, 2] * s + d["Rs"][:, 1] * adelanto
                if p[2] > 0 and abs(p[1] - 1.0) < .12:
                    pasa.append((i, float(np.hypot(p[0], p[2]))))
        if pasa:
            dist = [x for _, x in pasa]
            out["a_1m_de_alto"] = dict(cuadros=sorted({i for i, _ in pasa}), dist_m=[round(min(dist), 2), round(max(dist), 2)])
        alto = []
        for i in range(marks["release"], marks["recover"] + 1):
            p = datos[i]["cabeza"]
            if p[2] > 0:
                alto.append((i, round(float(p[1]), 2), round(float(np.hypot(p[0], p[2])), 2)))
        out["cabeza_al_frente"] = alto[::2]
    return out


def mezcla(c, de, a, k):
    T = de[0] + (a[0] - de[0]) * k
    R = np.array([mat(slerp(quat(x), quat(y), k)) for x, y in zip(de[1], a[1])])
    return T, R, de[2]


def encadenar(c, clips, marks, ataques, largo, n=7):
    """Funde el final de cada `release` con el comienzo de cada `windup` y mide lo más cerca que pasa el arma."""
    out = {}
    for x in ataques:
        for y in ataques:
            fin = clips[x][marks[x]["recover"]]
            peor = 9.0
            for i in range(1, n + 1):
                loc = mezcla(c, fin, clips[y][i], i / n)
                P, G = c.fk(loc)
                peor = min(peor, cruce(c, P, G, largo))
            out[f"{x}>{y}"] = round(peor * 100)
    return out


def guardia_exacta(c, loc, ref):
    P, _ = c.fk(loc)
    Q, _ = c.fk(ref)
    huesos = [i for nm, i in c.n.items() if i in c.piel]
    return float(np.linalg.norm(P[huesos] - Q[huesos], axis=1).max() * 100)


def mano_izquierda(c, cuadros):
    """Cuánto se sale la muñeca izquierda de su sitio en el mango (distancia al eje y posición a lo largo)."""
    radio, alto = float(np.hypot(*c.muneca["Left"][:2])), float(c.muneca["Left"][2])
    peor = 0.0
    for loc in cuadros:
        P, G = c.fk(loc)
        g, Rs = arma_de(c, P, G)
        r = Rs.T @ (P[c.n["LeftHand"]] - g)
        peor = max(peor, float(np.hypot(np.hypot(r[0], r[1]) - radio, r[2] - alto)))
    return peor * 100
