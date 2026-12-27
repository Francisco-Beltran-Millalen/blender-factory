"""Animador de golpes de espada a dos manos por poses clave en el espacio, para el humano.

Una ficha dice dónde están los pies, la cadera, el pecho y la espada en unos pocos instantes; aquí se interpolan y se
resuelven piernas y brazos. Ejes de la ficha: (izquierda, adelante, arriba) en metros; los giros positivos van a la izquierda.
Direcciones = (rumbo, altura) en grados: rumbo 0 es adelante, 90 la izquierda, -90 la derecha.

- El talón de un pie apoyado sube solo lo necesario para que la pierna alcance; si no basta, baja la cadera.
- El codo y cuánto resbala el mango en la mano se eligen mirando el clip entero, para doblar poco la muñeca y no saltar.
"""
import json
import os

import numpy as np

LADOS = ("Left", "Right")
FPS = 60
AQUI = os.path.dirname(os.path.abspath(__file__))
RETARGET = os.path.join(os.path.dirname(AQUI), "retarget")


def norm(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def eje(a, g):
    a, g = norm(a), np.radians(g)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(g) * K + (1 - np.cos(g)) * K @ K


X, Y, Z = np.eye(3)


def giro(guinada, inclina, ladea):
    return eje(Z, guinada) @ eje(X, inclina) @ eje(Y, ladea)


def rumbo(az, el):
    a, e = np.radians(az), np.radians(el)
    return np.array([np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)])


def mundo(p):
    return np.array([p[0], -p[1], p[2]], float)


def marco(largo, otro):
    x = norm(largo)
    y = norm(otro - (otro @ x) * x)
    return np.array([x, y, np.cross(x, y)]).T


def angulo(A, B):
    return np.degrees(np.arccos(np.clip((np.trace(A.T @ B) - 1) / 2, -1, 1)))


def suave(u):
    u = np.clip(u, 0, 1)
    return u * u * (3 - 2 * u)


def curva(ts, vs, t):
    """Hermite por las claves; se detiene donde el canal da la vuelta, así no se pasa."""
    ts, vs = np.array(ts, float), np.array(vs, float)
    h = np.diff(ts)
    d = np.diff(vs, axis=0) / h[:, None]
    m = np.zeros_like(vs)
    for i in range(1, len(ts) - 1):
        a, b = d[i - 1], d[i]
        w0, w1 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        ok = a * b > 1e-12
        m[i] = np.where(ok, (w0 + w1) / (w0 / np.where(ok, a, 1) + w1 / np.where(ok, b, 1)), 0)
    i = int(np.clip(np.searchsorted(ts, t, "right") - 1, 0, len(h) - 1))
    u = np.clip((t - ts[i]) / h[i], 0, 1)
    return ((2 * u**3 - 3 * u**2 + 1) * vs[i] + (u**3 - 2 * u**2 + u) * h[i] * m[i]
            + (-2 * u**3 + 3 * u**2) * vs[i + 1] + (u**3 - u**2) * h[i] * m[i + 1])


def arco(ts, vs, t):
    """Catmull-Rom sobre direcciones: la hoja no frena en cada clave."""
    ts, vs = np.array(ts, float), np.array(vs, float)
    n = len(ts)
    m = np.zeros_like(vs)
    for i in range(1, n - 1):
        h0, h1 = ts[i] - ts[i - 1], ts[i + 1] - ts[i]
        m[i] = ((vs[i] - vs[i - 1]) / h0 * h1 + (vs[i + 1] - vs[i]) / h1 * h0) / (h0 + h1)
    i = int(np.clip(np.searchsorted(ts, t, "right") - 1, 0, n - 2))
    h = ts[i + 1] - ts[i]
    u = np.clip((t - ts[i]) / h, 0, 1)
    return ((2 * u**3 - 3 * u**2 + 1) * vs[i] + (u**3 - 2 * u**2 + u) * h * m[i]
            + (-2 * u**3 + 3 * u**2) * vs[i + 1] + (u**3 - u**2) * h * m[i + 1])


class Humano:
    def __init__(self, rig, ruta_agarres, arma="sword-2h"):
        h = rig.data.bones
        self.orden = [b.name for b in h if "Skirt" not in b.name]
        self.P = {b.name: np.array(b.head_local) for b in h}
        self.padre = {b.name: b.parent.name if b.parent else None for b in h}
        self.base = {b.name: np.array(b.matrix_local.to_3x3()) for b in h}
        P = self.P
        self.largo = {l + m: [np.linalg.norm(P[l + b] - P[l + a]) for a, b in zip(t, t[1:])] for l in LADOS for m, t in
                      (("brazo", ("UpperArm", "LowerArm", "Hand")), ("pierna", ("UpperLeg", "LowerLeg", "Foot")))}
        with open(ruta_agarres, encoding="utf-8") as fh:
            datos = json.load(fh)
        with open(os.path.join(RETARGET, "armas.json"), encoding="utf-8") as fh:
            ficha = json.load(fh)[arma]
        self.dedos = datos["poses"][arma]
        self.agarre, self.ejes_mano = {}, {}
        for l in LADOS:
            E = np.array(datos["ejes"][l])
            d = norm(E @ np.array(ficha["eje"]))
            nudillo = P[l + "MiddleProximal"] - P[l + "Hand"]
            f = norm(nudillo - (nudillo @ d) * d)      # el filo, del lado de los nudillos
            puno = np.array(datos["armas"][arma]["puno"][l]) 
            if np.linalg.norm(puno - P[l + "Hand"]) > 0.3:
                puno = puno + P[l + "Hand"]
            h = norm(nudillo)
            r = P[l + "IndexProximal"] - P[l + "LittleProximal"]
            r = norm(r - (r @ h) * h)
            self.ejes_mano[l] = (h, r, np.cross(r, h) * (1 if l == "Left" else -1))
            self.agarre[l] = dict(d=d, f=f, M=np.array([d, f, np.cross(d, f)]).T, punto=puno - P[l + "Hand"])


def pie_en(f, lado, t):
    """(planta, guiñada, altura, avance del paso o None)"""
    p, y = np.array(f["pies"][lado][0], float), f["pies"][lado][1]
    for l, t0, t1, q, y1, alto, *modo in f["pasos"]:
        if l != lado or t < t0:
            continue
        q = np.array(q, float)
        if t >= t1:
            p, y = q, y1
            continue
        u = (t - t0) / (t1 - t0)
        if modo and isinstance(modo[0], list):         # vuelo por puntos: [(t, (izquierda, adelante), guiñada, altura, cabeceo)]
            por = [(t0, p, y, 0, modo[0][0][4] * .7)] + modo[0] + [(t1, q, y1, 0, 0)]
            v = curva([k[0] for k in por], [[*k[1], *k[2:]] for k in por], t)
            return v[:2], v[2], v[3], u, v[4]
        s = suave(u) * .55 + .45 * (u ** 1.5)          # sale despacio y llega con velocidad
        if modo:                                       # salto: el pie sale con el cuerpo y llega frenando
            s = 1 - (1 - u) ** 2
        return p + (q - p) * s, y + (y1 - y) * suave(u), alto * np.sin(np.pi * u ** .8), (u if alto > .04 else None), q[1] < p[1] - .05
    return p, y, 0.0, None, False


def con_la_pierna(u, frente):
    """`frente` llevado con la pierna desde colgar derecha hasta `u`: patada adelante, rodilla arriba; patada atrás, rodilla abajo. No salta nunca."""
    v, k = np.cross(-Z, u), -u[2]
    return frente + np.cross(v, frente) + np.cross(v, np.cross(v, frente)) / max(1 + k, .05)


def rodilla(c, l, H, tob, yaw, yaw_cadera):
    """(rodilla, hacia dónde apunta, distancia): sigue al pie y un poco a la cadera."""
    a, b = c.largo[l + "pierna"]
    n = tob - H
    r = min(np.linalg.norm(n), (a + b) * .9995)
    u = norm(n)
    frente = giro(yaw * .7 + yaw_cadera * .3, 0, 0) @ -Y + X * (.12 if l == "Left" else -.12)
    if hasattr(c, "talla"):
        frente = con_la_pierna(u, frente)
    p = norm(frente - (frente @ u) * u)
    x = (a * a - b * b + r * r) / (2 * r)
    return H + u * x + p * np.sqrt(max(a * a - x * x, 0)), p, r


def tobillo(c, l, H, tob, Rp, yaw, Rh):
    """Cuánto sube la punta del pie hacia la canilla, como lo mide `generador/revisar_cuerpo.py`."""
    P = c.P
    yc = np.degrees(np.arctan2(Rh[1, 0], Rh[0, 0]))
    can = norm(tob - rodilla(c, l, H, tob, yaw, yc)[0])
    can0, pie0 = norm(P[l + "Foot"] - P[l + "LowerLeg"]), P[l + "Toes"] - P[l + "Foot"]
    return angulo_v(can, norm(Rp @ pie0)) - angulo_v(can0, norm(pie0)) + np.degrees(np.arctan2(can0[1], -can0[2]))


def apoyar(c, f, t, cad, Rh, talon):
    """Pies y cadera: sube el talón lo justo para que la pierna alcance y, si no basta, baja la cadera."""
    P, pies = c.P, {}
    for l in LADOS:
        pos, yaw, alto, vuela, atras = pie_en(f, l, t)
        pies[l] = dict(bola=mundo((pos[0], pos[1], 0)) + Z * (P[l + "Toes"][2] + alto), yaw=yaw, vuela=vuela, atras=atras)
    baja = 0.0
    for _ in range(12):
        falta = 0.0
        for l in LADOS:
            q = pies[l]
            H = cad + Rh @ (P[l + "UpperLeg"] - P["Hips"])
            L = sum(c.largo[l + "pierna"]) * .992
            Yw, v = eje(Z, q["yaw"]), q["vuela"]
            if talon is not None:
                minimo = talon[l]
            elif v is None:
                puntas = f.get("puntas", {}).get(l)          # el talón que pide la ficha: [(t, grados)]
                minimo = curva([k[0] for k in puntas], [[k[1]] for k in puntas], t)[0] if puntas else 0.0
            elif not isinstance(q["atras"], (bool, np.bool_)):
                minimo = q["atras"]
            else:
                minimo = f.get("cabeceo", 38) * np.sin(np.pi * min(1, v * 1.25)) + (24 if q["atras"] else -14) * suave((v - .7) / .3)
            for cab in np.arange(min(minimo, 70), 71, 1.0):
                Rp = Yw @ eje(X, cab)
                tob = q["bola"] + Rp @ (P[l + "Foot"] - P[l + "Toes"])
                if np.linalg.norm(H - tob) <= L and tobillo(c, l, H, tob, Rp, q["yaw"], Rh) <= 48:
                    break
            q.update(H=H, tob=tob, Rp=Rp, Yw=Yw, cab=cab)
            lejos = np.linalg.norm(H - tob) - L
            if hasattr(c, "talla") and v is not None:        # el pie que pasa pegado a la cadera va por debajo: si no, el muslo gira de golpe
                n, corto = tob - H, .5 * L
                llano = np.hypot(n[0], n[1])
                sobra = n[2] + np.sqrt(max(corto ** 2 - llano ** 2, 0)) if llano < corto else 0
                if sobra > 0:
                    q["bola"], q["tob"] = q["bola"] - Z * sobra, tob - Z * sobra
            if "brazos" in f and v is not None and lejos > 0:      # el pie que vuela sigue al cuerpo; no lo arrastra hacia el suelo
                q["bola"] = q["bola"] + norm(H - tob) * lejos * 1.02
                q["tob"], lejos = q["tob"] + norm(H - tob) * lejos * 1.02, 0
            falta = max(falta, lejos)
        if falta < 1e-4:
            break
        if baja > .05 and hasattr(c, "talla"):            # ya se hundió bastante: el pie que no alcanza se arrastra
            for l in LADOS:
                q = pies[l]
                lejos = np.linalg.norm(q["H"] - q["tob"]) - sum(c.largo[l + "pierna"]) * .992
                if lejos > 0:
                    q["bola"] = q["bola"] + norm((q["H"] - q["tob"]) * [1, 1, 0]) * lejos * 1.3
            continue
        cad, baja = cad - Z * falta * 1.05, baja + falta
    return pies, cad


def empunar(cuadros, claves):
    """Hoja y puño de cada cuadro, desde las claves. El puño se mide desde el medio de los hombros."""
    tp = [k["t"] for k in claves]
    D = [rumbo(*k["hoja"]) for k in claves]
    V = [rumbo(*k["puno"][:2]) for k in claves]
    for i, q in enumerate(cuadros):
        t = i / FPS
        q["d"] = norm(arco(tp, D, t))
        q["puno"] = q["medio"] + norm(arco(tp, V, t)) * curva(tp, [[k["puno"][2]] for k in claves], t)[0]
        if "abre" in claves[0]:             # ángulo del brazo con el tronco que pide la pose: (izquierdo, derecho)
            q["abre"] = curva(tp, [k["abre"] for k in claves], t)


def acomodar(c, cuadros, f, vueltas=3):
    """Mueve un poco puño y hoja de cada clave hacia donde los dos brazos llegan sin forzarse. `firme` dice cuánto se resiste
    la hoja a cambiar (1 = normal); en los cortes el filo tiene que seguir yendo delante."""
    claves = [dict(k) for k in f["espada"]]
    sep, azar = f.get("manos", .15), np.random.default_rng(3)
    ini = {k["t"]: k for k in f["espada"]}
    igual = lambda a, b: a["puno"] == b["puno"] and a["hoja"] == b["hoja"]
    unicas = [k for n, k in enumerate(claves) if not any(igual(f["espada"][n], x) for x in f["espada"][:n])]
    for vuelta in range(vueltas):
        for k in unicas:
            i = min(round(k["t"] * FPS), len(cuadros) - 1)
            corta = any(a - .02 <= k["t"] <= b + .02 for a, b in f["cortes"])
            o = ini[k["t"]]
            q = {**cuadros[i], "Q": dict(cuadros[i]["Q"]), "G": dict(cuadros[i]["G"])}
            otros = [x for x in claves if x is not k]
            if "abre" in k:
                q["abre"] = np.array(k["abre"], float)

            def nota(x):
                k2 = dict(k, puno=(x[0], x[1], x[2]), hoja=(x[3], x[4]))
                q["d"] = rumbo(*k2["hoja"])
                q["puno"] = q["medio"] + rumbo(x[0], x[1]) * x[2]
                pide = .15 * k.get("firme", 1) * (angulo_v(rumbo(*o["hoja"]), q["d"]) / 6) ** 2 \
                    + (np.linalg.norm(rumbo(x[0], x[1]) * x[2] - rumbo(*o["puno"][:2]) * o["puno"][2]) / .06) ** 2 * .3 * k.get("fija", 1)
                e = norm(-Z - (-Z @ q["d"]) * q["d"])
                angs = FILOS[::2]
                if corta:
                    todas = sorted(otros + [k2], key=lambda y: y["t"])
                    par = [dict(medio=cuadros[min(max(i + s, 0), len(cuadros) - 1)]["medio"]) for s in (-1, 1)]
                    tp = [y["t"] for y in todas]
                    for s, z in zip((-1, 1), par):
                        z["p"] = norm(arco(tp, [rumbo(*y["hoja"]) for y in todas], k["t"] + s / FPS)) \
                            + norm(arco(tp, [rumbo(*y["puno"][:2]) for y in todas], k["t"] + s / FPS)) * x[2]
                    v = par[1]["p"] - par[0]["p"]
                    e = norm(v - (v @ q["d"]) * q["d"])
                    angs = np.array([-12., 0, 12])
                W = ejes(q["d"], angs) @ np.array([q["d"], e, np.cross(q["d"], e)]).T
                alcanzar(c, q, W[0], sep, 4)
                r = sum(costos(c, q, l, W, sep, CODOS[::2], RESBALA[::2], RUEDA[::2])[0].min((1, 2, 3)) for l in LADOS)
                return r.min() + pide

            x = np.array([*k["puno"], *k["hoja"]], float)
            mejor, antes = nota(x), None
            antes, paso = mejor, np.array([9, 9, .03, 9, 9]) / (1 + vuelta)
            for _ in range(40):
                y = x + azar.normal(size=5) * paso
                y[2] = np.clip(y[2], .22, .72)
                n = nota(y)
                if n < mejor:
                    x, mejor = y, n
            k["puno"], k["hoja"] = tuple(x[:3]), tuple(x[3:])
            k["nota"] = mejor
            if vuelta == 0:
                k["antes"] = antes
    for k in claves:                       # poses pedidas iguales (la guardia al empezar y al terminar) quedan iguales
        j = next(j for j in unicas if igual(ini[j["t"]], ini[k["t"]]))
        k["puno"], k["hoja"] = j["puno"], j["hoja"]
    print("ACOMODA  t: costo antes -> después, puño y hoja")
    for k in unicas:
        print("  %.2f: %5.1f -> %5.1f  puño (%4d %4d %.2f)  hoja (%4d %4d)" % (k["t"], k["antes"], k["nota"], *k["puno"], *k["hoja"]))
    return claves


def angulo_v(a, b):
    return np.degrees(np.arccos(np.clip(a @ b, -1, 1)))


def resolver(c, f):
    P = c.P
    N = round(f["dura"] * FPS) + 1
    cuerpo = f["cuerpo"]
    tc = [k["t"] for k in cuerpo]
    canal = lambda n, t: curva(tc, [np.atleast_1d(k[n]) for k in cuerpo], t)
    cuadros = []
    medio0 = (P["LeftUpperArm"] + P["RightUpperArm"]) / 2
    # primera vuelta: cuánto sube cada talón; se anticipa y se suaviza, y en la segunda es el mínimo
    talones = {l: np.zeros(N) for l in LADOS}
    crudo = [apoyar(c, f, i / FPS, mundo(canal("cadera", i / FPS)), giro(*canal("gira_cadera", i / FPS)), None)[0] for i in range(N)]
    for l in LADOS:
        v = np.array([q[l]["cab"] for q in crudo], float)
        pisa = np.array([q[l]["vuela"] is None for q in crudo])
        ancho = np.array([max([v[i]] + [v[j] for j in range(max(0, i - 3), min(N, i + 4)) if pisa[j]]) if pisa[i] else v[i] for i in range(N)])
        talones[l] = alisar(ancho[:, None], 5)[:, 0]
    for i in range(N):
        t = i / FPS
        G, Q = {}, {}                       # giro desde el reposo y lugar de cada hueso
        cad = mundo(canal("cadera", t))
        gc, gp = canal("gira_cadera", t), canal("gira_pecho", t)
        Rh = giro(*gc)
        pies, cad = apoyar(c, f, t, cad, Rh, {l: talones[l][i] for l in LADOS})
        G["Root"], Q["Root"] = np.eye(3), P["Root"]
        G["Hips"], Q["Hips"] = Rh, cad
        G["Chest"] = giro(*gp)
        G["Spine"] = giro(*((gc + gp) / 2))
        for l in LADOS:
            q = pies[l]
            a, b = c.largo[l + "pierna"]
            rod, p, r = rodilla(c, l, q["H"], q["tob"], q["yaw"], gc[0])
            p0 = -Y
            for hueso, nuevo, viejo in (("UpperLeg", rod - q["H"], P[l + "LowerLeg"] - P[l + "UpperLeg"]),
                                        ("LowerLeg", q["tob"] - rod, P[l + "Foot"] - P[l + "LowerLeg"])):
                G[l + hueso] = marco(nuevo, p) @ marco(viejo, p0).T
            G[l + "Foot"] = q["Rp"]
            vuelo = 0 if q["vuela"] is None else np.sin(np.pi * q["vuela"])
            G[l + "Toes"] = q["Yw"] @ eje(X, max(0, q["cab"]) * .6 * vuelo + min(0, q["cab"]))
            Q[l + "UpperLeg"], Q[l + "LowerLeg"], Q[l + "Foot"] = q["H"], rod, q["tob"]
            q["dobla"] = 180 - np.degrees(np.arccos(np.clip((a * a + b * b - r * r) / (2 * a * b), -1, 1)))
        # el rostro mira al frente
        mira = np.clip(-gp[0] + canal("mira", t)[0], -68, 68)
        G["Head"] = giro(gp[0] + mira, gp[1] * .15, gp[2] * .3)
        G["Neck"] = giro(gp[0] + mira * .45, gp[1] * .6, gp[2] * .6)
        for b in ("Spine", "Chest", "Neck", "Head"):
            pa = c.padre[b]
            Q[b] = Q[pa] + G[pa] @ (P[b] - P[pa])
        medio = Q["Chest"] + G["Chest"] @ (medio0 - P["Chest"])
        cuadros.append(dict(G=G, Q=Q, medio=medio, pies=pies, suelta=f.get("suelta", 1.0)))
    if "brazos" in f:                     # brazos y espada quietos respecto del pecho, copiados de una pose aprobada
        return cuadros
    if f.get("acomoda", True):
        f = dict(f, espada=acomodar(c, cuadros, f))
    empunar(cuadros, f["espada"])
    brazos(c, cuadros, f)
    return cuadros


def puno_en(q, l, H, A, sep):
    return q["puno"] - (q["d"] * sep if l == "Left" else 0) - H @ A["punto"]


def alcanzar(c, q, W, sep, vueltas=30):
    """Clavículas y puño: acerca el puño hasta que llegan los dos brazos."""
    P = c.P
    for _ in range(vueltas):
        mal = 0
        for l in q.get("lados", LADOS):
            A = c.agarre[l]
            pm = puno_en(q, l, W @ A["M"].T, A, sep)
            clav = l + "Shoulder"
            q["Q"][clav] = q["Q"]["Chest"] + q["G"]["Chest"] @ (P[clav] - P["Chest"])
            desde = q["G"]["Chest"] @ norm(np.array([.75 if l == "Left" else -.75, -.55, -.1]))
            hacia = norm(pm - q["Q"][clav])
            ax = np.cross(desde, hacia)
            g = np.degrees(np.arctan2(np.linalg.norm(ax), desde @ hacia))
            q["G"][clav] = (eje(ax, min(34, g * .42) if "abre" in q else min(24, g * .28)) if g > .1 else np.eye(3)) @ q["G"]["Chest"]
            S = q["Q"][clav] + q["G"][clav] @ (P[l + "UpperArm"] - P[clav])
            q["Q"][l + "UpperArm"] = S
            r = pm - S
            falta = np.linalg.norm(r) - sum(c.largo[l + "brazo"]) * .985
            if falta > 0:
                q["puno"] = q["puno"] - norm(r) * falta * .7
                mal = max(mal, falta)
        if mal < 5e-4:
            break
    q["corto"] = mal


def marcos(x, y):
    x = norm(x)
    y = norm(y - (y * x).sum(-1, keepdims=True) * x)
    return np.stack([x, y, np.cross(x, y)], -1)


def ejes(a, g):
    """Giros (n,3,3) de `g` grados alrededor de los ejes `a` (n,3)."""
    a, g = np.broadcast_to(norm(a), np.shape(g) + (3,)), np.radians(g)
    K = np.zeros(a.shape + (3,))
    K[..., 0, 1], K[..., 0, 2], K[..., 1, 0] = -a[..., 2], a[..., 1], a[..., 2]
    K[..., 1, 2], K[..., 2, 0], K[..., 2, 1] = -a[..., 0], -a[..., 1], a[..., 0]
    return np.eye(3) + np.sin(g)[..., None, None] * K + (1 - np.cos(g))[..., None, None] * K @ K


CODOS, RESBALA, RUEDA, FILOS = np.arange(0, 360, 15.), np.arange(-45, 31, 15.), np.arange(-80, 81, 20.), np.arange(0, 360, 15.)
# [cómodo, límite] de cada movimiento, en grados: (lado negativo, lado positivo). Hombro, codo y antebrazo, de `generador/cuerpo.toml`;
# la muñeca separada en flexión y desviación son los rangos clínicos usuales (flexión 80, extensión 70, radial 20, cubital 35).
RANGOS = {"hombro": ((-60, 50), (-90, 90)), "codo": ((10, 120), (3, 145)), "antebrazo": ((-55, 55), (-80, 88)),
          "flexion": ((-40, 35), (-70, 75)), "desvia": ((-10, 25), (-20, 35))}


def pasa(v, nombre, peso=1.0):
    """Costo de un ángulo: casi nada dentro de lo cómodo y mucho fuera del límite."""
    (a, b), (m, n) = RANGOS[nombre]
    v = np.nan_to_num(v)
    fuera = np.maximum(np.maximum(a - v, v - b), 0) / np.where(v < a, a - m, n - b)
    return peso * (fuera ** 2 * 2 + np.maximum(fuera - 1, 0) ** 2 * 60 + (np.abs(v - (a + b) / 2) / (b - a)) ** 2 * .5)


def camino_corto(desde, hacia, v):
    e, c = np.cross(desde, hacia), (desde * hacia).sum(-1, keepdims=True)
    return v * c + np.cross(e, v) + e * (e * v).sum(-1, keepdims=True) / np.maximum(1 + c, 1e-6)


def sobre(e, a, b):
    """Grados con signo de `a` a `b` alrededor de `e`."""
    s = lambda x, y: (x * y).sum(-1)
    return np.degrees(np.arctan2(s(np.cross(a, b), e), s(a, b) - s(a, e) * s(b, e)))


def articulaciones(c, l, pecho, S, codo, pm, H):
    """Los ángulos de una persona: los mismos que mide `generador/revisar_cuerpo.py`, y la muñeca en sus dos movimientos."""
    s = 1 if l == "Left" else -1
    dot = lambda x, y: (x * y).sum(-1)
    u, f = norm(codo - S), norm(pm - codo)
    biceps = norm(f - u * dot(f, u)[..., None])
    ul, bl = u @ pecho, biceps @ pecho
    elevacion = np.degrees(np.arccos(np.clip(-ul[..., 2], -1, 1)))
    rumbo_ = np.degrees(np.arctan2(-ul[..., 1], s * ul[..., 0]))
    rumbo_ = np.where(rumbo_ < -135, rumbo_ + 360, rumbo_)
    cero = camino_corto(np.broadcast_to(-Z, ul.shape), ul, np.broadcast_to(-Y, ul.shape))
    flexion = np.degrees(np.arccos(np.clip(dot(u, f), -1, 1)))
    hombro = np.where((elevacion > 120) | (flexion < 15), 0, -s * sobre(ul, cero, bl))
    A = c.ejes_mano[l]                      # dedos, pulgar, dorso, en reposo
    h, r, n = H @ A[0], H @ A[1], H @ A[2]
    delante = norm(np.cross(np.cross(u, biceps), f))
    ante = -s * sobre(f, delante, camino_corto(h, f, r))
    # del antebrazo visto desde la mano: hacia el dorso es flexión, hacia el pulgar es desviación cubital
    flex = np.degrees(np.arctan2(dot(f, n), dot(f, h)))
    desv = np.degrees(np.arcsin(np.clip(dot(f, r), -1, 1)))
    return dict(elevacion=elevacion, rumbo=rumbo_, hombro=hombro, codo=flexion, antebrazo=ante, flexion=flex, desvia=desv)


def mano(c, l, W, res, rueda):
    """La mano que toma el mango: basculada `res` y rodada `rueda` grados alrededor de él."""
    return ejes(W[..., :, 2], res) @ ejes(W[..., :, 0], rueda) @ W @ c.agarre[l]["M"].T


def brazo(c, q, l, W, res, rueda, polo, sep):
    """Resuelve un brazo para muchas opciones a la vez: W (...,3,3), res y rueda (...), polo (...,3)."""
    P, A = c.P, c.agarre[l]
    a, b = c.largo[l + "brazo"]
    S = q["Q"][l + "UpperArm"]
    H = mano(c, l, W, res, rueda)
    pm = q["puno"] - (q["d"] * sep if l == "Left" else 0) - H @ A["punto"]
    n = pm - S
    r = np.minimum(np.linalg.norm(n, axis=-1, keepdims=True), (a + b) * .9995)
    u = norm(n)
    x = (a * a - b * b + r * r) / (2 * r)
    p = norm(polo - (polo * u).sum(-1, keepdims=True) * u)
    codo = S + u * x + p * np.sqrt(np.maximum(a * a - x * x, 0))
    pm = S + u * r
    return dict(H=H, codo=codo, pm=pm, p=p, S=S, corto=np.linalg.norm(n, axis=-1) - r[..., 0],
                mide=articulaciones(c, l, q["G"]["Chest"], S, codo, pm, H))


def girar(c, l, o, antes=None):
    """Los giros de los huesos: el codo es una bisagra y el antebrazo reparte su giro con la muñeca."""
    P = c.P
    brazo0, ante0 = P[l + "LowerArm"] - P[l + "UpperArm"], P[l + "Hand"] - P[l + "LowerArm"]
    u0 = norm(P[l + "Hand"] - P[l + "UpperArm"])
    p0 = norm(brazo0 - (brazo0 @ u0) * u0)
    Gu = marco(o["codo"] - o["S"], o["p"]) @ marco(brazo0, p0).T
    Gf = marco(o["pm"] - o["codo"], o["p"]) @ marco(ante0, p0).T
    R, d = o["H"] @ Gf.T, norm(o["pm"] - o["codo"])
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    tw = (np.degrees(2 * np.arctan2(w @ d, 1 + np.trace(R))) + 180) % 360 - 180
    if antes is not None:                       # sin dar la vuelta de golpe al pasar por 180
        tw += 360 * np.round((antes - tw) / 360)
    return Gu, eje(d, tw * .6) @ Gf, tw


def costos(c, q, l, W, sep, codos=CODOS, resbala=RESBALA, rueda=RUEDA):
    """W (n,3,3) -> costo (n, codos, resbala, rueda) y polos (codos, 3)"""
    s = 1 if l == "Left" else -1
    pecho = q["G"]["Chest"]
    g = pecho @ norm(np.array([s * .55, .15, -.85]))
    u = norm(q["puno"] - q["Q"][l + "UpperArm"])
    g = norm(g - (g @ u) * u)
    polos = ejes(u, codos) @ g
    forma = (len(W), len(codos), len(resbala), len(rueda))
    R, Q = np.broadcast_to(resbala[:, None], forma), np.broadcast_to(rueda, forma)
    o = brazo(c, q, l, W[:, None, None, None], R, Q, polos[None, :, None, None], sep)
    m = o["mide"]
    local = (o["codo"] - (q["Q"]["LeftUpperArm"] + q["Q"]["RightUpperArm"]) / 2) @ pecho / getattr(c, "talla", 1.0)
    # el codo no entra en las costillas ni se levanta por encima del hombro sin necesidad
    costilla = np.maximum(0, .17 - s * local[..., 0]) * (local[..., 1] > -.20) * (local[..., 2] < .12)
    arriba = np.maximum(0, m["elevacion"] - 75) / 25
    if "abre" in q:
        # alto pero hacia afuera: un brazo casi vertical deja el codo contra la oreja
        afuera = np.maximum(0, .20 - s * local[..., 0]) * np.clip((m["elevacion"] - 85) / 20, 0, 1)
        arriba = np.sqrt(((m["elevacion"] - q["abre"][0 if l == "Left" else 1]) / 11) ** 2
                         + (np.maximum(0, m["elevacion"] - 128) / 5) ** 2 + (afuera / .04) ** 2)
    cruza = np.maximum(np.maximum(-45 - m["rumbo"], m["rumbo"] - 130), 0) * np.sin(np.radians(m["elevacion"])) / 15
    tope = 1.0 if l == "Right" else .6         # la izquierda, en el pomo, va más suelta
    # En una persona la mano se abre y rueda por el mango; aquí va fija, así que `suelta` (1 = nada) deja que la muñeca pase de lo
    # posible para que manden codos, hombros y hoja. El tope sólo cuida que la malla no se retuerza.
    k, retuerce = q.get("suelta", 1.0), 0
    if k < 1:
        retuerce = sum((np.maximum(0, abs(np.nan_to_num(m[n])) - x) / 6) ** 2 for n, x in (("flexion", 95), ("desvia", 55), ("antebrazo", 120)))
    return (pasa(m["hombro"], "hombro") + pasa(m["codo"], "codo", .6) + pasa(m["antebrazo"], "antebrazo", k)
            + pasa(m["flexion"], "flexion", 1.5 * k) + pasa(m["desvia"], "desvia", 1.5 * k) + retuerce + (costilla / .04) ** 2 + arriba ** 2 + cruza ** 2
            + (((R + 10) / 30) ** 2 * .6 + (Q / 45) ** 2 * .8) * tope * k + (o["corto"] / .01) ** 2), polos


def camino(costo, paso):
    """Programación dinámica: costo (T, n), paso(t) -> (n, n) de `t-1` (columna) a `t` (fila)."""
    acum, atras = costo[0], []
    for t in range(1, len(costo)):
        total = acum[None] + paso(t)
        atras.append(total.argmin(1))
        acum = total.min(1) + costo[t]
    k = [int(acum.argmin())]
    for v in reversed(atras):
        k.append(int(v[k[-1]]))
    return k[::-1]


def alisar(x, n=3):
    k = np.hanning(2 * n + 3)[1:-1]
    y = np.pad(x, ((n, n),) + ((0, 0),) * (x.ndim - 1), mode="edge")
    return np.apply_along_axis(lambda v: np.convolve(v, k / k.sum(), "valid"), 0, y)


def brazos(c, cuadros, f):
    sep, lados = f.get("manos", .15), f.get("lados", LADOS)      # `lados`: las manos que toman el mango
    # referencia que acompaña a la hoja sin rodar, y el filo como un ángulo desde ella
    e = np.array([0, 0, -1.0])
    for q in cuadros:
        e = norm(e - (e @ q["d"]) * q["d"])
        q["e0"] = e
    T, base = len(cuadros), []
    punta = np.array([q["puno"] + q["d"] * 1.0 for q in cuadros])
    corre = np.gradient(punta, axis=0) * FPS
    quiere = np.zeros((T, len(FILOS)))
    for t, q in enumerate(cuadros):
        W = np.array([q["d"], q["e0"], np.cross(q["d"], q["e0"])]).T
        Ws = ejes(q["d"], FILOS) @ W
        alcanzar(c, q, W, sep)
        quiere[t] = sum(costos(c, q, l, Ws, sep, CODOS[::2], RESBALA[::2], RUEDA[::2])[0].min((1, 2, 3)) for l in lados)
        for t0, t1 in f["cortes"]:
            peso = suave((t / FPS - t0 + .06) / .06) * suave((t1 + .06 - t / FPS) / .06)
            v = norm(corre[t] - (corre[t] @ q["d"]) * q["d"])
            fuera = np.degrees(np.arccos(np.clip(Ws[:, :, 1] @ v, -1, 1)))
            quiere[t] += peso * (fuera / 9) ** 2
    dif = abs((FILOS[:, None] - FILOS[None] + 180) % 360 - 180)
    r = camino(quiere, lambda t: (dif / 15) ** 2 * f.get("rodar", 4.0) + np.where(dif > 45, 200, 0))
    ang = alisar(np.degrees(np.unwrap(np.radians(FILOS[r])))[:, None], 4)[:, 0]
    for t, q in enumerate(cuadros):
        W = np.array([q["d"], q["e0"], np.cross(q["d"], q["e0"])]).T
        q["W"] = eje(q["d"], ang[t]) @ W
        q["e"] = q["W"][:, 1]
        alcanzar(c, q, q["W"], sep)
    forma = (len(CODOS), len(RESBALA), len(RUEDA))
    dj = ((RESBALA[:, None] - RESBALA[None]) / 15) ** 2 * 2.0
    dr = ((RUEDA[:, None] - RUEDA[None]) / 20) ** 2 * 2.0
    for l in lados:
        CP = [costos(c, q, l, q["W"][None], sep) for q in cuadros]
        polos = [p for _, p in CP]

        def paso(t):
            dp = np.degrees(np.arccos(np.clip(polos[t] @ polos[t - 1].T, -1, 1)))
            m = (dp / 5) ** 2 + np.where(dp > 32, 80, 0)
            return m, dj, dr

        ruta = camino3([x[0] for x, _ in CP], paso)
        res = alisar(np.array([[RESBALA[j]] for _, j, _ in ruta]), 5)[:, 0]
        rue = alisar(np.array([[RUEDA[k]] for _, _, k in ruta]), 6)[:, 0]
        pol = alisar(np.array([polos[t][i] for t, (i, _, _) in enumerate(ruta)]), 5)
        giro_mano = 0 if "lados" in f else None
        for t, q in enumerate(cuadros):
            o = brazo(c, q, l, q["W"], np.array(res[t]), np.array(rue[t]), pol[t], sep)
            Gu, Gf, giro_mano = girar(c, l, o, giro_mano)
            giro_mano = giro_mano if "lados" in f else None
            q.setdefault("tuerce", {})[l] = giro_mano
            q["G"].update({l + "UpperArm": Gu, l + "LowerArm": Gf, l + "Hand": o["H"]})
            q["Q"].update({l + "LowerArm": o["codo"], l + "Hand": o["pm"]})
            q.setdefault("mide", {})[l] = dict({k: float(v) for k, v in o["mide"].items()}, resbala=res[t], rueda=rue[t], corto=float(o["corto"]))
        if f.get("alisa_giro"):                    # con la muñeca muy doblada el giro del antebrazo cambia de golpe: se reparte en varios cuadros
            tuerce = np.array([[q["tuerce"][l]] for q in cuadros])
            for q, tw, liso in zip(cuadros, tuerce[:, 0], alisar(tuerce, f["alisa_giro"])[:, 0]):
                largo = norm(q["Q"][l + "Hand"] - q["Q"][l + "LowerArm"])
                q["G"][l + "LowerArm"] = eje(largo, (liso - tw) * .6) @ q["G"][l + "LowerArm"]
                q["tuerce"][l] = liso


def camino3(costo, paso):
    """Como `camino`, con tres elecciones que cambian por separado: se minimiza una dimensión cada vez."""
    acum, atras = costo[0], []
    for t in range(1, len(costo)):
        v, idx = acum, []
        for d, m in enumerate(paso(t)):
            x = np.moveaxis(v, d, -1)[..., None, :] + m          # (..., nuevo, viejo)
            idx.append(np.moveaxis(x.argmin(-1), -1, d))
            v = np.moveaxis(x.min(-1), -1, d)
        atras.append(idx)
        acum = v + costo[t]
    k = [tuple(int(x) for x in np.unravel_index(acum.argmin(), acum.shape))]
    for idx in reversed(atras):
        n = list(k[-1])
        for d in (2, 1, 0):
            n[d] = int(idx[d][tuple(n)])
        k.append(tuple(n))
    return k[::-1]


def poner_hueso_del_arma(rig, c, objeto):
    """La espada cuelga de su propio hueso, `Weapon`, hijo de la mano derecha: así puede bascular dentro del puño."""
    import bpy
    A = c.agarre["Right"]
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    b = rig.data.edit_bones.new("Weapon")
    b.head = (c.P["RightHand"] + A["punto"]).tolist()
    b.tail = (c.P["RightHand"] + A["punto"] + A["d"] * .15).tolist()
    b.parent = rig.data.edit_bones["RightHand"]
    bpy.ops.object.mode_set(mode="OBJECT")
    b = rig.data.bones["Weapon"]
    c.P["Weapon"], c.base["Weapon"], c.padre["Weapon"] = np.array(b.head_local), np.array(b.matrix_local.to_3x3()), "RightHand"
    c.orden.append("Weapon")
    objeto.vertex_groups["RightHand"].name = "Weapon"


def escribir(rig, c, cuadros, nombre):
    import bpy
    from mathutils import Matrix, Quaternion
    accion = bpy.data.actions.new(nombre)
    accion.use_fake_user = True
    rig.animation_data_create().action = accion
    previo = {}
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"
        b.matrix_basis = Matrix()
    for i, q in enumerate(cuadros):
        if "W" in q:
            q["G"]["Weapon"] = q["W"] @ c.agarre["Right"]["M"].T
        for b in c.orden:
            if b not in q["G"]:
                continue
            pa = c.padre[b]
            Gp = q["G"][pa] if pa in q["G"] else np.eye(3)
            local = c.base[b].T @ Gp.T @ q["G"][b] @ c.base[b]
            cu = Matrix(local.tolist()).to_quaternion()
            if b in previo and cu.dot(previo[b]) < 0:
                cu.negate()
            previo[b] = cu
            pb = rig.pose.bones[b]
            pb.rotation_quaternion = cu
            pb.keyframe_insert("rotation_quaternion", frame=i)
            if b == "Hips":
                pb.location = (c.base[b].T @ (q["Q"][b] - c.P[b])).tolist()
                pb.keyframe_insert("location", frame=i)
    for l in LADOS:
        for b, cu in c.dedos.get(l, {}).items():
            rig.pose.bones[b].rotation_quaternion = Quaternion(cu)
            rig.pose.bones[b].keyframe_insert("rotation_quaternion", frame=0)
    return accion


def informe(c, f, cuadros):
    punta = np.array([q["puno"] + q["d"] * 1.05 for q in cuadros])
    vel = np.linalg.norm(np.diff(punta, axis=0), axis=1) * FPS
    filo = [np.degrees(np.arccos(np.clip(norm(punta[i + 1] - punta[i]) @ q["e"], -1, 1))) for i, q in enumerate(cuadros[:-1])]
    print("          izquierda                              derecha")
    print("  t    hom cod ant flex desv | bas rue    hom cod ant flex desv | bas rue   punta filo")
    for i in range(0, len(cuadros), 4):
        k = min(i, len(vel) - 1)
        print("%.2f  " % (i / FPS) + "   ".join("%4d%4d%4d%5d%5d |%4d%4d" % tuple(cuadros[i]["mide"][l][n] for n in (
            "hombro", "codo", "antebrazo", "flexion", "desvia", "resbala", "rueda")) for l in LADOS) + "   %5.1f %4d" % (vel[k], filo[k]))


def segmentos(a, b, c, d):
    """Distancia mínima entre los tramos ab y cd (muestreada)."""
    u = np.linspace(0, 1, 25)
    p, q = a + (b - a) * u[:, None], c + (d - c) * u[:, None]
    return np.linalg.norm(p[:, None] - q[None], axis=-1).min()


def revisar(c, cuadros, f):
    """Lo que no se ve en una tira: saltos, pies que resbalan, hoja que atraviesa el cuerpo."""
    peor = {}
    for i in range(1, len(cuadros)):
        A, B = cuadros[i - 1]["G"], cuadros[i]["G"]
        for b in B:
            pa = c.padre.get(b)
            if pa in B and b in A:
                g = angulo(A[pa].T @ A[b], B[pa].T @ B[b])
                if g > peor.get(b, (0,))[0]:
                    peor[b] = (g, i / FPS)
    print("GIRO MÁXIMO POR CUADRO:", ", ".join("%s %.0f° (%.2f)" % (b, *v) for b, v in sorted(peor.items(), key=lambda x: -x[1][0])[:8]))
    for l in LADOS:
        bola = np.array([q["Q"][l + "Foot"] + q["G"][l + "Foot"] @ (c.P[l + "Toes"] - c.P[l + "Foot"]) for q in cuadros])
        mueve = np.linalg.norm(np.diff(bola, axis=0), axis=1)
        quieto = [m for i, m in enumerate(mueve) if not any(p[0] == l and p[1] - .02 <= i / FPS <= p[2] + .02 for p in f["pasos"])]
        print("PIE", l, "resbala apoyado %.1f mm por cuadro; bajo el suelo %.1f mm" % (1000 * max(quieto), 1000 * max(0, (c.P[l + "Toes"][2] - bola[:, 2]).max())))
    mide = {"cabeza": ("Neck", "Head", .11), "tronco": ("Hips", "Chest", .15), "cuello": ("Chest", "Neck", .13),
            "muslo izq": ("LeftUpperLeg", "LeftLowerLeg", .08), "muslo der": ("RightUpperLeg", "RightLowerLeg", .08),
            "canilla izq": ("LeftLowerLeg", "LeftFoot", .06), "canilla der": ("RightLowerLeg", "RightFoot", .06)}
    toca = {}
    for i, q in enumerate(cuadros):
        a, b = q["puno"] + q["d"] * .10, q["puno"] + q["d"] * .95
        for n, (x, y, r) in mide.items():
            fin = q["Q"][y] + (q["G"]["Head"] @ np.array([0, 0, .12]) if n == "cabeza" else 0)
            d = segmentos(a, b, q["Q"][x], fin) - r
            if d < toca.get(n, (9,))[0]:
                toca[n] = (d, i / FPS)
        if b[2] < 0:
            toca["suelo"] = min(toca.get("suelo", (0, 0)), (b[2], i / FPS))
    print("HOJA A:", ", ".join("%s %.0f cm (%.2f)" % (n, 100 * d, t) for n, (d, t) in toca.items()))
    for l in LADOS:
        for n, (_, (lo, hi)) in RANGOS.items():
            v = np.array([q["mide"][l][n] for q in cuadros])
            mal = np.maximum(lo - v, v - hi)
            print("  %-5s %-9s de %4.0f° (%.2f) a %4.0f° (%.2f)  rango %d a %d  %s" % (
                l, n, v.min(), v.argmin() / FPS, v.max(), v.argmax() / FPS, lo, hi, "FUERA %d cuadros, %.0f°" % ((mal > 3).sum(), mal.max()) if mal.max() > 3 else "bien"))
