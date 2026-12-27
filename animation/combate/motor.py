"""Cuerpo, cinemática y solución de una pose. Ejes del juego: +X izquierda del personaje, +Y arriba, +Z adelante."""
import numpy as np

from glb import Glb

LADOS = ("Left", "Right")
SIGNO = {"Left": 1.0, "Right": -1.0}
ARRIBA = np.array([0.0, 1.0, 0.0])
AYUDAS = ("ShoulderHalf", "ArmpitFix", "HipFix")


def norm(v):
    return v / max(np.linalg.norm(v), 1e-9)


def mat(q):
    x, y, z, w = q / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def quat(m):
    t = np.trace(m)
    if t > 0:
        s = np.sqrt(t + 1) * 2
        q = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4]
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(max(1 + m[i, i] - m[j, j] - m[k, k], 1e-12)) * 2
        q = [0.0, 0.0, 0.0, (m[k, j] - m[j, k]) / s]
        q[i] = s / 4
        q[j] = (m[j, i] + m[i, j]) / s
        q[k] = (m[k, i] + m[i, k]) / s
    return norm(np.array(q))


def slerp(a, b, u):
    d = float(a @ b)
    if d < 0:
        b, d = -b, -d
    if d > 0.9995:
        return norm(a + (b - a) * u)
    th = np.arccos(d)
    return (np.sin((1 - u) * th) * a + np.sin(u * th) * b) / np.sin(th)


def eje(a, grados):
    a = norm(np.asarray(a, float))
    th = np.radians(grados)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K


def giro(r):
    """(guiñada a la izquierda, inclinación adelante, ladeo a la izquierda) en grados."""
    y, p, l = r
    return eje((0, 1, 0), y) @ eje((1, 0, 0), p) @ eje((0, 0, 1), -l)


def entre(a, b):
    a, b = norm(a), norm(b)
    c = np.cross(a, b)
    s, d = np.linalg.norm(c), float(a @ b)
    if s < 1e-8:
        if d > 0:
            return np.eye(3)
        otro = norm(np.cross(a, [1, 0, 0] if abs(a[0]) < .9 else [0, 1, 0]))
        return eje(otro, 180)
    return eje(c / s, np.degrees(np.arctan2(s, d)))


def marco(d, n):
    d = norm(d)
    n = norm(n - (n @ d) * d)
    return np.column_stack([d, n, np.cross(d, n)])


def angulo(a, b):
    return float(np.arccos(np.clip((np.trace(a.T @ b) - 1) / 2, -1, 1)))


def dos_huesos(raiz, meta, a, b, polo):
    d = meta - raiz
    largo = np.clip(np.linalg.norm(d), abs(a - b) + 1e-4, a + b - 1e-4)
    u = norm(d)
    v = norm(polo - (polo @ u) * u)
    c = np.clip((a * a + largo * largo - b * b) / (2 * a * largo), -1, 1)
    return raiz + a * (c * u + np.sqrt(1 - c * c) * v), raiz + u * largo


class Cuerpo:
    def __init__(self, ruta):
        self.glb = g = Glb(ruta)
        j = g.j
        self.nodos = j["nodes"]
        self.piel = j["skins"][0]["joints"]
        self.ibm = g.datos(j["skins"][0]["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        self.padre = {h: i for i, nd in enumerate(self.nodos) for h in nd.get("children", [])}
        self.n = {nd["name"]: i for i, nd in enumerate(self.nodos) if "name" in nd}
        self.orden = []
        pila = [i for i in range(len(self.nodos)) if i not in self.padre]
        while pila:
            i = pila.pop()
            self.orden.append(i)
            pila += self.nodos[i].get("children", [])
        self.reposo = (np.array([nd.get("translation", [0, 0, 0]) for nd in self.nodos], float),
                       np.array([mat(np.array(nd.get("rotation", [0, 0, 0, 1]), float)) for nd in self.nodos]),
                       np.array([nd.get("scale", [1, 1, 1]) for nd in self.nodos], float))
        self.guardia = self.cuadro("2h-guard-loop")
        self.aire = self.cuadro("jump-air-ual-loop")
        self.Pg, self.Gg = self.fk(self.guardia)
        self.Prep, self.Grep = self.fk(self.reposo)
        self.largo = {}
        for l in LADOS:
            self.largo[l + "brazo"] = (self.dist(l + "UpperArm", l + "LowerArm"), self.dist(l + "LowerArm", l + "Hand"))
            self.largo[l + "pierna"] = (self.dist(l + "UpperLeg", l + "LowerLeg"), self.dist(l + "LowerLeg", l + "Foot"))
        self.brazo = sum(self.largo["Leftbrazo"])
        self.pierna = sum(self.largo["Leftpierna"])
        self.mallas()
        self.espada()
        self.ayudas()

    def cuadro(self, clip, k=0):
        T, R, S = (x.copy() for x in self.reposo)
        for (nodo, ruta), (_, val) in self.glb.animacion(clip).items():
            v = val[min(k, len(val) - 1)].astype(float)
            if ruta == "translation":
                T[nodo] = v
            elif ruta == "rotation":
                R[nodo] = mat(v)
            else:
                S[nodo] = v
        return T, R, S

    def fk(self, loc):
        T, R, S = loc
        P = np.zeros((len(self.nodos), 3))
        G = np.zeros((len(self.nodos), 3, 3))
        for i in self.orden:
            p = self.padre.get(i)
            if p is None:
                P[i], G[i] = T[i], R[i] * S[i]
            else:
                P[i], G[i] = P[p] + G[p] @ T[i], G[p] @ (R[i] * S[i])
        return P, G

    def global_de(self, loc, i):
        T, R, S = loc
        cadena = [i]
        while cadena[-1] in self.padre:
            cadena.append(self.padre[cadena[-1]])
        p, g = np.zeros(3), np.eye(3)
        for k in reversed(cadena):
            p, g = p + g @ T[k], g @ (R[k] * S[k])
        return p, g

    def pos(self, loc, nombre):
        return self.global_de(loc, self.n[nombre])[0]

    def rot(self, loc, nombre):
        u, _, vt = np.linalg.svd(self.global_de(loc, self.n[nombre])[1])
        return u @ vt

    def poner_rot(self, loc, nombre, G):
        i = self.n[nombre]
        u, _, vt = np.linalg.svd(self.global_de(loc, self.padre[i])[1])
        loc[1][i] = (u @ vt).T @ G

    def poner_pos(self, loc, nombre, p):
        i = self.n[nombre]
        pp, G = self.global_de(loc, self.padre[i])
        loc[0][i] = np.linalg.solve(G, p - pp)

    def dist(self, a, b):
        return float(np.linalg.norm(self.Pg[self.n[a]] - self.Pg[self.n[b]]))

    def mallas(self):
        g, j = self.glb, self.glb.j
        V, I, W, arma = [], [], [], []
        for nd in self.nodos:
            if "mesh" not in nd or "skin" not in nd:
                continue
            es_arma = "sword" in nd["name"]
            for prim in j["meshes"][nd["mesh"]]["primitives"]:
                at = prim["attributes"]
                n = len(g.datos(at["POSITION"]))
                V.append(g.datos(at["POSITION"]).astype(float))
                I.append(g.datos(at["JOINTS_0"]).astype(int))
                W.append(g.datos(at["WEIGHTS_0"]).astype(float))
                arma.append(np.full(n, es_arma))
        V, I, W, arma = np.vstack(V), np.vstack(I), np.vstack(W), np.concatenate(arma)
        self.arma_verts = V[arma], I[arma], W[arma]
        V, I, W = V[~arma], I[~arma], W[~arma]
        nombres = [self.nodos[h]["name"] for h in self.piel]
        principal = I[np.arange(len(I)), W.argmax(1)]
        pies = np.array([nombres[k].endswith(("Foot", "Toes")) for k in principal])
        self.pies_verts = V[pies], I[pies], W[pies]
        paso = max(1, len(V) // 700)
        self.cuerpo_verts = V[::paso], I[::paso], W[::paso]

    def piel_en(self, P, G, verts):
        V, I, W = verts
        M = np.zeros((len(self.piel), 4, 4))
        for k, h in enumerate(self.piel):
            A = np.eye(4)
            A[:3, :3], A[:3, 3] = G[h], P[h]
            M[k] = A @ self.ibm[k]
        Vh = np.c_[V, np.ones(len(V))]
        return np.einsum("vw,vwab,vb->va", W, M[I], Vh)[:, :3]

    def espada(self):
        mano = self.n["RightHand"]
        if len(self.arma_verts[0]):
            V = self.piel_en(self.Pg, self.Gg, self.arma_verts)
        else:
            nd = self.nodos[self.n["Espada2H"]]
            prim = self.glb.j["meshes"][nd["mesh"]]["primitives"]
            V = np.vstack([self.glb.datos(p["attributes"]["POSITION"]) for p in prim]).astype(float)
            V = V @ self.Gg[self.n["Espada2H"]].T + self.Pg[self.n["Espada2H"]]
        c = V.mean(0)
        _, _, vt = np.linalg.svd(V - c, full_matrices=False)
        hoja = vt[0]
        t = (V - self.Pg[mano]) @ hoja
        if t.max() < -t.min():
            hoja = -hoja
        filo = vt[1] - (vt[1] @ hoja) * hoja
        filo = norm(filo)
        plano = np.cross(filo, hoja)
        self.Rs = np.column_stack([plano, filo, hoja])
        self.empunadura = (self.Pg[mano] + self.Pg[self.n["LeftHand"]]) / 2
        self.espada_local = (V - self.empunadura) @ self.Rs
        self.muneca = {l: self.Rs.T @ (self.Pg[self.n[l + "Hand"]] - self.empunadura) for l in LADOS}
        self.mano_rel = {l: self.Rs.T @ self.Gg[self.n[l + "Hand"]] for l in LADOS}

    def ayudas(self):
        self.ayuda = {}
        nombres = [nd.get("name", "") for nd in self.nodos]
        lista = [(i, nm) for i, nm in enumerate(nombres) if any(a in nm for a in AYUDAS)]
        if not lista:
            return
        datos = {i: [] for i, _ in lista}
        motor = {i: nm.startswith("Left") and "Left" or "Right" for i, nm in lista}
        motor = {i: self.n[motor[i] + ("UpperLeg" if "HipFix" in nm else "UpperArm")] for i, nm in lista}
        X = {m: [] for m in set(motor.values())}
        for a in self.glb.j["animations"]:
            pistas = self.glb.animacion(a["name"])
            largo = max(len(v) for _, v in pistas.values())
            de = lambda i, r, d: pistas[i, r][1] if (i, r) in pistas else np.tile(d, (largo, 1))
            for m in X:
                X[m].append(de(m, "rotation", [0, 0, 0, 1.0]))
            for i, _ in lista:
                nd = self.nodos[i]
                datos[i].append(np.hstack([de(i, "translation", nd.get("translation", [0, 0, 0])), de(i, "rotation", nd.get("rotation", [0, 0, 0, 1])), de(i, "scale", nd.get("scale", [1, 1, 1]))]))
        X = {m: np.vstack(v).astype(float) for m, v in X.items()}
        for i, _ in lista:
            self.ayuda[i] = (motor[i], X[motor[i]], np.vstack(datos[i]).astype(float))

    def aplicar_ayudas(self, loc):
        for i, (m, X, Y) in self.ayuda.items():
            q = quat(loc[1][m])
            d = 1 - np.abs(X @ q)
            k = np.argpartition(d, 8)[:8]
            w = 1 / (d[k] + 2e-4) ** 1.5
            w /= w.sum()
            y = Y[k]
            r = y[:, 3:7] * np.sign(y[:, 3:7] @ y[0, 3:7])[:, None]
            loc[0][i], loc[1][i], loc[2][i] = w @ y[:, :3], mat(w @ r), w @ y[:, 7:]
