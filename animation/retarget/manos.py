"""Las manos: huesos de los dedos sacados de la malla, y agarres que se cierran solos sobre lo que se sostiene.

Un clip dice dónde va la muñeca y hacia dónde apunta el arma. Lo demás no es del clip:
  el cuerpo  trae los dedos (`poner_dedos`: los encuentra en la malla, sin medidas a mano);
  el objeto  trae su mango (un eje y un corte);
  el agarre  es una pose sólo de los dedos (`cerrar`), y se pone encima de cualquier clip.

Los huesos llevan los nombres del perfil humanoide de Godot. En todos, +X dobla hacia la palma y Z mira a la palma.
"""
import bpy
import numpy as np
from mathutils import Matrix, Vector

DEDOS = ("Index", "Middle", "Ring", "Little")
TRAMOS = ("Proximal", "Intermediate", "Distal")
TRAMOS_PULGAR = ("Metacarpal", "Proximal", "Distal")
FALANGE = 1.2                       # largo de la primera falange respecto de la segunda, desde el nudillo
LIMITE = (90.0, 105.0, 70.0)        # cuánto se dobla cada articulación de un dedo
JUNTA = 0.8                         # parte del abanico de los dedos que se cierra al sujetar
APOYO = 0.9                         # dónde cruza el mango la palma: 0 la muñeca, 1 los nudillos
PIEL = 0.0015                       # metros que la piel cede al apretar
# grados: (nudillo, segunda, punta) de índice a meñique; pulgar (opuesto, hacia los dedos, segunda, punta); junta
POSES = {
    "relaxed": ([(14, 22, 10), (18, 26, 12), (22, 30, 14), (26, 34, 16)], (20, 5, 10, 10), 0.45),
    "flat": ([(0, 0, 0)] * 4, (0, 0, 0, 0), 0.0),     # apoyada: los dedos rectos aunque descansen curvos
    "soft": ([(24, 32, 14), (28, 36, 16), (32, 40, 18), (36, 42, 20)], (30, 8, 14, 14), 0.6),      # caminando: con tono, sin apretar
    "loose_fist": ([(58, 70, 32), (62, 74, 34), (66, 76, 34), (70, 76, 34)], (55, 12, 28, 34), 0.8),      # corriendo
    "fist": ([(82, 95, 45), (84, 97, 45), (85, 97, 45), (86, 95, 45)], (75, 15, 35, 50), 0.9),
    "string": ([(12, 62, 45), (12, 62, 45), (14, 64, 45), (60, 85, 40)], (35, 5, 20, 15), 0.9),
}


def unidad(v):
    return v / max(np.linalg.norm(v), 1e-12)


def giro(eje, grados):
    a, (x, y, z) = np.radians(grados), unidad(np.asarray(eje, float))
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def encontrar(malla, muneca, lado):
    """Los dedos de una mano: {nombre: {"capas": [punta, anillo, anillo...] , "centros"}}, siguiendo la malla desde cada punta."""
    grupo = malla.vertex_groups[lado + "Hand"].index
    P = {v.index: np.array(v.co) for v in malla.data.vertices if any(g.group == grupo and g.weight > 0.3 for g in v.groups)}
    vecinos = {i: set() for i in P}
    for e in malla.data.edges:
        a, b = e.vertices
        if a in P and b in P:
            vecinos[a].add(b)
            vecinos[b].add(a)
    # qué tan lejos queda cada vértice de la muñeca, por la piel
    lejos = {i: np.linalg.norm(P[i] - muneca) if np.linalg.norm(P[i] - muneca) < 0.25 * max(np.linalg.norm(q - muneca) for q in P.values()) else np.inf for i in P}
    cola = sorted((i for i in P if lejos[i] < np.inf), key=lejos.get)
    while cola:
        i = cola.pop(0)
        for j in vecinos[i]:
            d = lejos[i] + np.linalg.norm(P[i] - P[j])
            if d < lejos[j] - 1e-9:
                lejos[j] = d
                cola.append(j)
    caras = [f for f in malla.data.polygons if all(v in P for v in f.vertices)]
    dedos, usados = [], set()
    for punta in sorted((i for i in P if lejos[i] < np.inf and all(lejos[i] >= lejos[j] for j in vecinos[i])), key=lejos.get, reverse=True):
        if punta in usados:
            continue
        cerca, frente = {punta}, {punta}
        for _ in range(3):
            frente = {j for i in frente for j in vecinos[i]} - cerca
            cerca |= frente
        hacia = unidad(P[punta] - np.mean([P[i] for i in cerca], axis=0))
        de_punta = [np.array(f.normal) for f in caras if punta in f.vertices]
        plano = max(de_punta, key=lambda n: n @ hacia) if de_punta else hacia
        # las caras que cierran la punta: cuántas son se sabe porque los anillos que siguen tienen los mismos vértices
        for parecido in (0.99, 0.95, 0.9, 0.8, 0.7, 0.6, 0.45):
            tapa, crece = {punta}, True
            while crece:
                crece = False
                for f in caras:
                    if np.dot(f.normal, plano) > parecido and tapa & set(f.vertices) and not set(f.vertices) <= tapa:
                        tapa |= set(f.vertices)
                        crece = True
            capas, vistos = [tapa], set(tapa)
            while True:
                sigue = {j for i in capas[-1] for j in vecinos[i]} - vistos
                if not sigue or len(sigue) > 1.5 * len(tapa) + 1 or len(capas) == 5:
                    break
                capas.append(sigue)
                vistos |= sigue
            if len(tapa) > 2 and len(capas) > 2 and len(tapa) == len(capas[1]) == len(capas[2]):
                break
        else:
            continue
        if usados & tapa:
            continue
        usados |= capas[0] | capas[1]
        dedos.append({"capas": capas, "centros": [np.mean([P[i] for i in c], axis=0) for c in capas]})
    return dedos, P


class Mano:
    """Una mano en reposo: sus dedos, los ejes de la palma y la piel de cada hueso."""

    def __init__(self, malla, rig, lado, pulgar):
        self.lado, self.malla = lado, malla
        self.muneca = np.array(rig.data.bones[lado + "Hand"].head_local)
        dedos, self.P = encontrar(malla, self.muneca, lado)
        if len(dedos) != 5:
            raise SystemExit("%s %s: encontré %d dedos en la malla, no 5" % (malla.name, lado, len(dedos)))
        dedos.sort(key=lambda d: min(np.linalg.norm(c - pulgar) for c in d["centros"][:3]))
        gordo, resto = dedos[0], dedos[1:]
        self.j = {}
        for d in resto:     # punta, tercera, segunda y nudillo
            c = d["centros"]
            d["junta"] = [c[2] + unidad(c[3] - c[2] if len(c) > 3 else c[2] - c[1]) * FALANGE * np.linalg.norm(c[2] - c[1]), c[2], c[1], c[0]]
        base = np.mean([d["junta"][0] for d in resto], axis=0)
        self.x = unidad(base - self.muneca)
        cruza = gordo["centros"][1] - base
        resto.sort(key=lambda d: -(d["junta"][0] @ unidad(cruza - self.x * (cruza @ self.x))))
        y = resto[0]["junta"][0] - resto[3]["junta"][0]
        self.y = unidad(y - self.x * (y @ self.x))                       # del meñique al índice
        self.n = np.cross(self.x, self.y) * (1 if lado == "Left" else -1)     # hacia donde mira la palma
        self.dedo = dict(zip(DEDOS, resto))
        c = gordo["centros"]
        gordo["junta"] = [self.muneca + (c[2] - self.muneca) * 0.42, c[2], c[1], c[0]]
        self.dedo["Thumb"] = gordo
        self.huesos = {}     # {hueso: (padre, desde, hasta, ejes con X = bisagra e Y = a lo largo)}
        for nombre, d in self.dedo.items():
            padre = lado + "Hand"
            for k, tramo in enumerate(TRAMOS_PULGAR if nombre == "Thumb" else TRAMOS):
                a, b = d["junta"][k], d["junta"][k + 1]
                largo = unidad(b - a)
                yema = 0.3 * self.n - self.y if nombre == "Thumb" else self.n     # la yema del pulgar mira a los dedos
                z = unidad(yema - largo * (yema @ largo))
                hueso = lado + nombre + tramo
                self.huesos[hueso] = (padre, a, b, np.column_stack([np.cross(largo, z), largo, z]))
                padre = hueso
        self.pesos = self._pesos()
        # la piel como puntos repartidos sobre las caras, cada uno mezcla de vértices
        self.orden = sorted(self.P)
        en, filas = {v: i for i, v in enumerate(self.orden)}, []
        for f in malla.data.polygons:
            if all(v in en for v in f.vertices):
                v = list(f.vertices)
                for t in range(1, len(v) - 1):
                    for p in range(5):
                        for q in range(5 - p):
                            fila = np.zeros(len(self.orden))
                            for i, w in ((v[0], 1 - (p + q) / 4), (v[t], p / 4), (v[t + 1], q / 4)):
                                fila[en[i]] += w
                            filas.append(fila)
        self.puntos = np.unique(np.array(filas).round(6), axis=0)
        self.V = np.array([self.P[i] for i in self.orden])
        nombres = [lado + "Hand"] + list(self.huesos)
        self.W = np.array([[self.pesos.get(i, {lado + "Hand": 1.0}).get(b, 0.0) for b in nombres] for i in self.orden])
        self.de_quien = self.puntos @ self.W      # cuánto es cada punto de cada hueso
        self.nombres = nombres

    def _pesos(self):
        """{vértice: {hueso: peso}}. En un anillo, mitad y mitad; entre el nudillo y el primer anillo, de la mano al dedo."""
        partes = {}
        for nombre, d in self.dedo.items():
            t = [self.lado + nombre + x for x in (TRAMOS_PULGAR if nombre == "Thumb" else TRAMOS)]
            mano = self.lado + "Hand"
            for k, capa in enumerate(d["capas"]):
                for v in capa:
                    if k == 0:
                        w = {t[2]: 1.0}
                    elif k == 1:
                        w = {t[2]: 0.5, t[1]: 0.5}
                    elif k == 2:
                        w = {t[1]: 0.5, t[0]: 0.5} if nombre != "Thumb" else {t[1]: 0.45, t[0]: 0.45, mano: 0.1}
                    else:
                        a, b = d["junta"][0], d["junta"][1]
                        s = np.clip((self.P[v] - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 1.0)
                        if s <= 0.05:
                            continue
                        w = min(1.0, 0.4 + s) if nombre != "Thumb" else 0.6 * s
                        w = {t[0]: w, mano: 1 - w}
                    partes.setdefault(v, []).append(w)
        return {v: {b: sum(w.get(b, 0.0) for w in ws) / len(ws) for b in {b for w in ws for b in w}} for v, ws in partes.items()}

    def mover(self, pose):
        """{hueso: (giro, corrimiento)} desde el reposo, con `pose` = {hueso: giro en los ejes del hueso}"""
        T = {self.lado + "Hand": (np.eye(3), np.zeros(3))}
        for b, (padre, a, _, E) in self.huesos.items():
            R, t = T[padre]
            G = E @ pose.get(b, np.eye(3)) @ E.T
            T[b] = R @ G, R @ (a - G @ a) + t
        return T

    def piel(self, pose):
        T = self.mover(pose)
        V = sum(self.W[:, [i]] * (self.V @ T[b][0].T + T[b][1]) for i, b in enumerate(self.nombres))
        return self.puntos @ V

    def es_de(self, *huesos):
        return self.de_quien[:, [self.nombres.index(self.lado + h) for h in huesos]].sum(1) > 0.45


class Mango:
    """Lo que se sostiene, cerca de la mano: un eje y el contorno del corte, en el reposo de la mano."""

    def __init__(self, origen, eje, corte):
        self.o, self.eje = np.asarray(origen, float), unidad(np.asarray(eje, float))
        a = np.array([1.0, 0, 0]) if abs(self.eje[0]) < 0.8 else np.array([0, 1.0, 0])
        self.u = unidad(np.cross(self.eje, a))
        self.v = np.cross(self.eje, self.u)
        p = np.array([[(q - self.o) @ self.u, (q - self.o) @ self.v] for q in corte])
        p = p[np.lexsort((p[:, 1], p[:, 0]))]
        cruz = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
        mitades = []
        for q in (p, p[::-1]):
            h = []
            for x in q:
                while len(h) > 1 and cruz(h[-2], h[-1], x) <= 1e-12:
                    h.pop()
                h.append(x)
            mitades += h[:-1]
        self.c = np.array(mitades)
        d = np.roll(self.c, -1, axis=0) - self.c
        self.normal = np.column_stack([d[:, 1], -d[:, 0]]) / np.linalg.norm(d, axis=1)[:, None]

    def distancia(self, puntos):
        q = np.column_stack([(puntos - self.o) @ self.u, (puntos - self.o) @ self.v])
        return np.max(np.einsum("ij,kij->ki", self.normal, q[:, None, :] - self.c[None]), axis=1)

    def en(self, origen):
        otro = object.__new__(Mango)
        otro.__dict__.update(self.__dict__, o=np.asarray(origen, float))
        return otro


def corte_de(verts, aristas, origen, eje):
    """El corte de una malla con el plano que cruza el mango por `origen`; de haber varias piezas, sólo lo que rodea al eje."""
    h = (verts - origen) @ eje
    corte = [verts[a] + (verts[b] - verts[a]) * h[a] / (h[a] - h[b]) for a, b in aristas if h[a] * h[b] < 0]
    cerca = [p for p in corte if np.linalg.norm(p - origen - eje * ((p - origen) @ eje)) < 0.045]
    return cerca if len(cerca) > 2 else None


def barra(origen, eje, radio, lados=8):
    a = unidad(np.cross(eje, [0.3, 0.5, 0.8]))
    b = np.cross(unidad(eje), a)
    return [origen + radio * (a * np.cos(t) + b * np.sin(t)) for t in np.arange(lados) * 2 * np.pi / lados]


def apoyar(mano, mango):
    """El mango sobre la palma: cruza a `APOYO` de los nudillos y toca la piel sin entrar en ella."""
    nudillo = np.mean([mano.dedo[d]["junta"][0] for d in DEDOS], axis=0)
    base = mano.muneca + (nudillo - mano.muneca) * APOYO
    piel = mano.piel({})[mano.es_de("Hand")]
    piel = piel[np.abs((piel - base) @ mano.x) < 0.06]
    lo, hi = -0.02, 0.10
    for _ in range(24):
        m = (lo + hi) / 2
        if mango.en(base + mano.n * m).distancia(piel).min() > -PIEL:
            hi = m
        else:
            lo = m
    return mango.en(base + mano.n * hi)


def pose_de(mano, dedos, pulgar, junta, eje=None, desde_reposo=True):
    """{hueso: giro} con los grados de cada articulación, desde el reposo o (las poses fijas) desde el dedo recto."""
    pose = {}
    plano = unidad(eje - mano.n * (eje @ mano.n)) if eje is not None else mano.y
    recto = np.cross(plano, mano.n)
    recto = recto * np.sign(recto @ mano.x)
    for nombre, grados in zip(DEDOS, dedos):
        antes = mano.x
        for tramo, g in zip(TRAMOS, grados):
            E = mano.huesos[mano.lado + nombre + tramo][3]
            if not desde_reposo:     # lo que ya venía doblado
                ya = np.degrees(np.arctan2(np.cross(antes, E[:, 1]) @ E[:, 0], antes @ E[:, 1]))
                g = max(0.0, g - max(0.0, ya)) if g else -ya
            antes = E[:, 1]
            pose[mano.lado + nombre + tramo] = giro([1, 0, 0], g)
        h = mano.lado + nombre + TRAMOS[0]
        largo = mano.huesos[h][3][:, 1]
        largo = unidad(largo - mano.n * (largo @ mano.n))
        abre = np.degrees(np.arctan2(np.cross(largo, recto) @ mano.n, largo @ recto))
        pose[h] = giro([0, 0, 1], np.clip(abre * junta, -25, 25)) @ pose[h]
    m, p, d = (mano.lado + "Thumb" + x for x in TRAMOS_PULGAR)
    E = mano.huesos[m][3]
    # el pulgar se opone girando alrededor del largo de la mano, y así la yema queda mirando a los dedos; después cruza
    opone, cruza = E.T @ np.cross(mano.y, mano.n), E.T @ np.cross(mano.y, mano.x)
    pose[m] = giro(opone, pulgar[0]) @ giro(cruza, pulgar[1])
    pose[p], pose[d] = giro([1, 0, 0], pulgar[2]), giro([1, 0, 0], pulgar[3])
    return pose


def cerrar(mano, mango):
    """Los grados con que cada dedo se cierra hasta tocar: primero el nudillo, y lo que sigue continúa hasta tocar también."""
    dedos = [[0.0, 0.0, 0.0] for _ in DEDOS]
    pulgar = [0.0, 0.0, 0.0, 0.0]
    pose = lambda: pose_de(mano, dedos, pulgar, JUNTA, mango.eje)
    for i, nombre in enumerate(DEDOS):
        for k in range(3):
            suyos = mano.es_de(*(nombre + t for t in TRAMOS[k:]))
            propios = mano.es_de(nombre + TRAMOS[k])
            tope = None
            for g in np.arange(0.0, LIMITE[k] + 0.1, 2.0):
                dedos[i][k] = float(g)
                d = mango.distancia(mano.piel(pose()))
                if tope is None:     # si ya partía apretado contra el mango, se detiene cuando empeora
                    tope = min(-PIEL, d[propios].min() - 0.0005), min(-3 * PIEL, d[suyos].min() - 0.0005)
                if d[propios].min() < tope[0] or (k < 2 and d[suyos].min() < tope[1]):
                    dedos[i][k] = max(0.0, float(g) - 2.0)
                    break
    # el pulgar busca: que la yema toque el mango o los dedos, sin entrar en ninguno
    medio = mano.es_de("ThumbProximal")
    yema, todo = mano.es_de("ThumbDistal"), mano.es_de("ThumbProximal", "ThumbDistal")
    otros = mano.es_de(*(d + t for d in DEDOS[:3] for t in TRAMOS))
    cerrada = mano.piel(pose())
    fijos, sobre = cerrada[otros], cerrada[mano.es_de("IndexIntermediate", "MiddleIntermediate")].mean(0)

    def costo(p):
        pulgar[:] = p
        q = mano.piel(pose())
        d = mango.distancia(q[todo])
        entre = np.sqrt(((q[todo][:, None] - fijos[None]) ** 2).sum(2)).min(1)
        toca = min(abs(mango.distancia(q[yema]).min()), max(entre.min() - 0.002, 0.0))
        entra = np.maximum(-d - PIEL, 0).max() + np.maximum(0.005 - entre, 0).max()
        cierra = np.linalg.norm(q[yema].mean(0) - sobre)     # abraza: termina sobre los dedos y no al costado
        pega = max(mango.distancia(q[medio]).min(), 0.0)     # que no se arquee lejos del mango
        return 90 * entra + 6 * toca + 2 * pega + cierra + 2e-5 * sum(abs(x) for x in p)
    mejor = min(((costo(p), p) for p in ([a, b, c, d] for a in (20, 40, 60, 80) for b in (-20, 0, 20) for c in (5, 35) for d in (5, 35))), key=lambda x: x[0])
    paso = 12.0
    tope = ((0, 100), (-25, 45), (0, 60), (0, 80))
    while paso > 0.7:
        antes = mejor[0]
        for i in range(4):
            for s in (-paso, paso):
                p = list(mejor[1])
                p[i] = float(np.clip(p[i] + s, *tope[i]))
                c = costo(p)
                if c < mejor[0]:
                    mejor = c, p
        if mejor[0] > antes - 1e-6:
            paso /= 2
    pulgar[:] = mejor[1]
    return dedos, pulgar


def medir(mano, mango, pose):
    """Cuánto entra la mano en el mango y cuántos dedos lo tocan."""
    d = mango.distancia(mano.piel(pose))
    toca = {n: float(d[mano.es_de(*(n + t for t in (TRAMOS_PULGAR if n == "Thumb" else TRAMOS)))].min()) * 1000 for n in ("Thumb",) + DEDOS}
    return {"entra_mm": round(max(0.0, -1000 * float(d.min())), 1), "dedo_a_mm": {k: round(v, 1) for k, v in toca.items()}}


def poner_dedos(rig, malla, pulgar):
    """Agrega los huesos de los dedos al esqueleto y reparte los pesos de la mano. Devuelve {lado: Mano}
    `malla` es una, o {lado: malla} si cada mano es una pieza."""
    manos = {l: Mano(malla[l] if isinstance(malla, dict) else malla, rig, l, np.array(pulgar) * [s, 1, 1]) for l, s in (("Left", 1), ("Right", -1))}
    bpy.context.view_layer.objects.active = rig
    rig.hide_set(False)
    bpy.ops.object.mode_set(mode="EDIT")
    for mano in manos.values():
        for b, (padre, desde, hasta, E) in mano.huesos.items():
            h = rig.data.edit_bones.new(b)
            h.head, h.tail, h.parent = Vector(desde), Vector(hasta), rig.data.edit_bones[padre]
            h.align_roll(Vector(E[:, 2]))
    bpy.ops.object.mode_set(mode="OBJECT")
    for mano in manos.values():
        malla = mano.malla
        de_mano = malla.vertex_groups[mano.lado + "Hand"]
        grupos = {b: malla.vertex_groups.new(name=b) for b in mano.huesos}
        grupos[mano.lado + "Hand"] = de_mano
        for v, w in mano.pesos.items():
            total = next(g.weight for g in malla.data.vertices[v].groups if g.group == de_mano.index)
            de_mano.remove([v])
            for b, x in w.items():
                if x > 0:
                    grupos[b].add([v], x * total, "REPLACE")
    return manos


def poner_pose(rig, pose):
    """La pose de los dedos en el esqueleto. Los ejes de `Mano` son los del hueso (X bisagra, Y a lo largo)."""
    for b, G in pose.items():
        rig.pose.bones[b].rotation_mode = "QUATERNION"
        rig.pose.bones[b].rotation_quaternion = Matrix(G.tolist()).to_quaternion()
