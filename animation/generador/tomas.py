"""Tomas largas de trote para motion matching: recorridos con curvatura y velocidad que cambian, mirando hacia donde se avanza.

RETIRADO: sus clips están rechazados (`personajes/goblin/export/goblin_states.json`), `trote.py` no los exporta y ningún árbol los pide. Queda como
referencia; sólo sirve para mirarlas.

    blender -b <copia de goblin_trote.blend> --python generador/tomas.py -- <carpeta>

Exporta `<carpeta>/tomas.glb` y no guarda el `.blend`.

Es `doblar.py` con el rumbo y la velocidad como funciones cualesquiera del tiempo. Cada toma es una fila de `TOMAS`: tramos de giro y
cambios de velocidad. De ahí salen el camino, los pies clavados y la respuesta del cuerpo. Todas empiezan y terminan en el trote recto.

- El pie libre pisa bajo la cadera, con el rumbo que el cuerpo tendrá a la mitad de ese apoyo. No se abren las piernas.
- A otra velocidad cambian el largo de la zancada y algo la cadencia, no sólo la reproducción.
- La cabeza, el pecho y la cadera se adelantan al giro; la inclinación y los brazos lo siguen con retraso.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(1, os.path.join(AQUI, "..", "corrector"))
import doblar  # noqa: E402
import trote  # noqa: E402

# Tramos de giro: (cuadro en que empieza, grados, cuántos dura[, cuadros de entrada y salida]); sin el cuarto, sube y baja sin meseta.
# Velocidad: (cuadro, parte del trote), y entre claves cambia suave. `-r`: la toma también sobre el otro pie.
CHICOS = [(32 + 36 * i, g, 12 + abs(g) // 3) for i, g in enumerate((10, -20, 30, -40, 40, -30, 20, -10))]     # cada 4 cuadros de fase
TOMAS = {
    "jog-arc-forward-{a}-{b}": dict(cuadros=352, giros=CHICOS, otro_pie=True),
    "jog-arc-forward-{a}-wide": dict(cuadros=256, giros=[(36, 110, 170, 40)]),
    "jog-arc-forward-{a}-tight": dict(cuadros=272, giros=[(36, 360, 180, 30)]),
    "jog-arc-forward-{a}-wide-tight": dict(cuadros=272, giros=[(32, 70, 150, 45), (108, 170, 105, 40)]),
    "jog-arc-forward-{a}-tight-wide": dict(cuadros=272, giros=[(32, 170, 105, 40), (60, 70, 150, 45)]),
    "jog-arc-forward-{a}-{b}-wide": dict(cuadros=304, giros=[(32, 50, 75), (90, -100, 115, 45), (188, 50, 75)]),
    "jog-arc-forward-{a}-{b}-tight": dict(cuadros=272, giros=[(32, 40, 30), (58, -80, 40), (96, 80, 40), (134, -80, 40), (172, 75, 36), (206, -35, 26)]),
    "jog-arc-forward-{a}-speed": dict(cuadros=320, giros=[(78, 110, 76, 28), (178, -50, 40)],
                                      velocidad=[(34, 1.0), (82, 0.62), (130, 0.62), (176, 1.1), (232, 1.1), (272, 1.0)]),
    "jog-forward-speed": dict(cuadros=352, giros=[], otro_pie=True, sin_lado=True,
                              velocidad=[(24, 1.0), (60, 0.6), (112, 0.6), (146, 1.1), (192, 1.1), (222, 0.75), (250, 0.75), (276, 1.1),
                                         (290, 1.1), (316, 1.0)]),
}

PASO = 16                       # cuadros del trote por pisada: las tomas empiezan y terminan en un múltiplo
SUELO = 0.024                   # alto de la articulación de los dedos al apoyar
VUELVE = 0.7                    # parte del vuelo en que el pie libre ya llegó a su línea
INERCIA = 7                     # cuadros en que el pie conserva, de lado y de giro, la velocidad con que sale o con que llega
ANTES_DEL_APOYO = 2             # la marcha da el apoyo cuando baja la punta; el talón ya está quieto un poco antes
ZANCADA, CADENCIA = 0.65, 0.35  # la velocidad r se reparte: zancada r^0.65, cadencia r^0.35
# lo que responde el cuerpo en una curva cerrada (grados y metros)
CUERPO = dict(
    fuerza=11.0,                                    # m/s² de aceleración hacia el centro que se notan casi enteros
    ladea=dict(cadera=10, pecho=16, cabeza=-13),     # hacia adentro; la cabeza vuelve a nivelarse
    adelanta=dict(cadera=(5, 9, 0.30), pecho=(9, 24, 0.65), cabeza=(15, 42, 1.25)),   # (cuadros antes, tope, parte del giro que viene)
    baja=0.065, entra=0.035,                         # la cadera baja y se corre hacia adentro
    frena=0.10,                                     # parte de la velocidad que se quita en lo más cerrado
    brazo_afuera=12, brazo_atrasa=0.7,              # el brazo de afuera se abre; los dos llegan tarde al giro del pecho
    cabeceo_velocidad=14, cabeceo_tiron=2.2, cabeceo_tope=11,   # tronco: erguido si va lento, adelante al acelerar, atrás al frenar
)
BRAZOS = [lado + h for lado in ("Left", "Right") for h in ("Shoulder", "UpperArm", "LowerArm", "Hand")]


def suave5(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (6 * t - 15) + 10)


def rumbo_de(giros, t):
    """El rumbo en radianes: cada tramo gira con velocidad que sube suave, se mantiene y baja."""
    fuera, medios = np.zeros(len(t)), np.arange(0.5, 1000.0)
    for desde, grados, dura, *entrada in giros:
        e = entrada[0] if entrada else dura / 2
        v = suave5((medios - desde) / e) * suave5((desde + dura - medios) / e)
        acumulado = np.concatenate([[0.0], np.cumsum(v)]) / v.sum()
        fuera += math.radians(grados) * np.interp(t, np.arange(len(acumulado)), acumulado)
    return fuera


def velocidad_de(claves, t):
    fuera = np.ones(len(t))
    for (a, va), (b, vb) in zip(claves, claves[1:]):
        dentro = (t >= a) & (t <= b)
        fuera[dentro] = va + (vb - va) * suave5((t[dentro] - a) / (b - a))
    return fuera


def tarde(x, atraso, ancho=4.0):
    """`x` con retraso y redondeado: lo que hace una masa que sigue."""
    j = np.arange(-int(3 * ancho), int(3 * ancho) + 1)
    g = np.exp(-0.5 * (j / ancho) ** 2)
    i = np.arange(len(x))
    return np.stack([x[np.clip(i - atraso + d, 0, len(x) - 1)] for d in j], 1) @ (g / g.sum())


class Origen:
    """El trote como giros y lugares propios de cada hueso, para leerlo entre cuadros."""

    def __init__(self, marcha, numeros, matrices):
        self.marcha, self.matrices = marcha, matrices
        self.n, self.v = marcha.n, marcha.v
        self.huesos = sorted(marcha.G, key=lambda h: self._hondo(h))
        self.L = {}
        for h in self.huesos:
            p = marcha.padres.get(h)
            m = np.linalg.inv(marcha.G[p]) @ marcha.G[h] if p in marcha.G else marcha.G[h]
            self.L[h] = numeros([Matrix(x.tolist()) for x in m])
        self.medio = {h: self._media(self.L[h][:self.n, 3:]) for h in BRAZOS if h in self.L}
        self.cadera_z = marcha.G["Hips"][:self.n, 2, 3].mean()
        self.centro_y = marcha.G["Hips"][:self.n, 1, 3].mean()
        pisa, suelta = marcha.apoyos["Left"]
        pisa -= ANTES_DEL_APOYO
        self.apoyos = {"Left": (pisa, suelta), "Right": (pisa + PASO, suelta + PASO)}

    def _hondo(self, h):
        n = 0
        while h in self.marcha.G:
            h, n = self.marcha.padres.get(h), n + 1
        return n

    def _media(self, q):
        q = q * np.where(q @ q[0] < 0, -1.0, 1.0)[:, None]
        m = q.sum(0)
        return m / np.linalg.norm(m)

    def pose(self, fase, zancada):
        """{hueso: matriz desde `Root`} en la fase dada, dos veces: con la zancada, el rebote y el braceo de esa velocidad, y sin
        cambiar. La rodilla se orienta con la segunda: el muslo, la canilla y el pie tienen que ser de la misma pose."""
        k = fase % self.n
        i = min(int(k), self.n - 1)
        w = k - i
        X = {}
        for h in self.huesos:
            a, b = self.L[h][i], self.L[h][i + 1]
            x = a + (b - a) * w
            if h in self.medio:
                m = self.medio[h]
                m = m if m @ x[3:] >= 0 else -m
                x = np.concatenate([x[:3], m + (x[3:] - m) * zancada ** 1.4])
            M = self.matrices(x[None])[0]
            p = self.marcha.padres.get(h)
            X[h] = X[p] @ M if p in X else M
        crudo = {h: m.copy() for h, m in X.items()}
        dz = (X["Hips"][2, 3] - self.cadera_z) * (0.5 * zancada - 0.5)
        for h in X:
            if not h.endswith(("Foot", "Toes")):
                X[h][2, 3] += dz
        for lado in ("Left", "Right"):
            punta = X[lado + "Toes"][:3, 3].copy()
            y = self.centro_y + zancada * (punta[1] - self.centro_y)
            z = SUELO + (punta[2] - SUELO) * (zancada ** 0.8 if punta[2] > SUELO else 1.0)
            d = np.array([0.0, y - punta[1], z - punta[2]])
            for h in ("Foot", "Toes"):
                X[lado + h][:3, 3] += d
        return X, crudo


class Toma:
    """Lo que `doblar.pierna` le pide a una marcha: el cuadro de origen en cada cuadro de la toma."""

    def __init__(self, largos, poses):
        self.largos, self.poses = largos, poses

    def cuadro(self, hueso, k):
        return self.poses[k][hueso]


def plan(origen, ficha, signo, fase0):
    """Lo que es función del tiempo: rumbo, velocidad, cadencia, fase y camino, con margen antes y después."""
    margen = 3 * origen.n
    total = ficha["cuadros"]
    medio = np.arange(total) + 0.5

    def ritmo(N):
        t = np.arange(N) + 0.5
        w = np.gradient(rumbo_de(ficha["giros"], t)) * 60
        c = np.tanh(3.75 * np.abs(w) / CUERPO["fuerza"])
        return velocidad_de(ficha.get("velocidad", []), t) * (1 - CUERPO["frena"] * tarde(c, 0, 8))

    r = ritmo(total)
    f = r ** CADENCIA
    while abs((fase0 + f.sum()) / PASO - round((fase0 + f.sum()) / PASO)) * PASO > 0.5:      # la toma termina en una pisada
        total += 1
        r = ritmo(total)
        f = r ** CADENCIA
    medio = np.arange(total) + 0.5
    falta = round((fase0 + f.sum()) / PASO) * PASO - fase0 - f.sum()
    peso = np.sin(math.pi * medio / total) ** 2
    f = f + falta * peso / peso.sum()

    t = np.arange(-margen, total + margen + 1)
    i0 = margen
    dentro = slice(i0, i0 + total)
    rr, ff = np.ones(len(t) - 1), np.ones(len(t) - 1)
    rr[dentro], ff[dentro] = r, f
    psi = signo * rumbo_de(ficha["giros"], t.astype(float))
    fase = np.concatenate([[0.0], np.cumsum(ff)])
    fase += fase0 - fase[i0]
    a = (psi[1:] + psi[:-1]) / 2
    x = np.concatenate([[0.0], np.cumsum(np.sin(a) * origen.v * rr)])
    y = np.concatenate([[0.0], np.cumsum(-np.cos(a) * origen.v * rr)])
    r_en = np.concatenate([rr[:1], (rr[1:] + rr[:-1]) / 2, rr[-1:]])
    f_en = np.concatenate([ff[:1], (ff[1:] + ff[:-1]) / 2, ff[-1:]])
    return dict(t=t, i0=i0, total=total, psi=psi, fase=fase, x=x - x[i0], y=y - y[i0], r=r_en, zancada=r_en / f_en)


def pies(origen, P, lado, poses):
    """Cuánto hay que mover cada pie respecto del origen: (giro, x, y) por cuadro de la toma. El que apoya queda clavado en el suelo;
    el que vuela va de una corrección a la siguiente, sin saltos de velocidad."""
    pisa, suelta = origen.apoyos[lado]
    n, i0, total = origen.n, P["i0"], P["total"]
    t, fase = P["t"], P["fase"]
    plantas = {}

    def planta(j):
        if j not in plantas:
            fm = j * n + (pisa + suelta) / 2
            tm = float(np.interp(fm, fase, t))
            x, y, a, z = (float(np.interp(tm, t, P[c])) for c in ("x", "y", "psi", "zancada"))
            # el lugar del apoyo entero, no el de un cuadro: el trote de origen resbala unos milímetros y así se reparten
            v = [origen.pose(j * n + q, z)[0][lado + "Toes"][:, 3] - (0, origen.v * z * (j * n + q - fm), 0, 0)
                 for q in range(pisa, suelta + 1, 2)]
            p = np.mean(v, 0)
            p[2] = origen.pose(fm, z)[0][lado + "Toes"][2, 3]
            plantas[j] = (doblar.plano(x, y, a) @ p, a)
        return plantas[j]

    def clavado(k, j):
        W, a = planta(j)
        i = k + i0
        aqui = np.linalg.inv(doblar.plano(P["x"][i], P["y"][i], P["psi"][i])) @ W
        p = (poses[k] if k in poses else origen.pose(fase[i], P["zancada"][i])[0])[lado + "Toes"][:3, 3]
        return np.array([a - P["psi"][i], *(aqui[:2] - p[:2])])

    def apoya(j):
        """El primer y el último cuadro de la toma en que ese paso está en el suelo."""
        k = t[(fase >= j * n + pisa) & (fase <= j * n + suelta)]
        return int(k[0]), int(k[-1])

    fuera = []
    for k in range(total + 1):
        f = fase[k + i0]
        j = math.floor((f - pisa) / n)
        if f - j * n <= suelta:
            fuera.append(clavado(k, j))
            continue
        a, b = apoya(j)[1], apoya(j + 1)[0]
        if a < 0:
            a, va, da = 0, np.zeros(3), np.zeros(3)
        else:
            va, da = clavado(a, j), clavado(a, j) - clavado(a - 1, j)
        if b > total:
            b, vb, db = total, np.zeros(3), np.zeros(3)
        else:
            vb, db = clavado(b, j + 1), clavado(b + 1, j + 1) - clavado(b, j + 1)
        L = max(b - a, 1)
        s = (k - a) / L
        # De lado y de giro vuelve pronto bajo la cadera, y la velocidad con que sale o llega sólo dura unos cuadros: heredada en todo el
        # vuelo, en una curva cerrada lanza el pie hacia adentro y las piernas se abren o se cruzan. A lo largo es una curva entera.
        lado_ = va + (vb - va) * suave5(s / VUELVE)
        H = min(INERCIA, L)
        u, w = min((k - a) / H, 1.0), max((k - (b - H)) / H, 0.0)
        lado_ = lado_ + H * (da * u * (1 - u) ** 2 + db * w * w * (w - 1))
        largo = (va * (2 * s ** 3 - 3 * s * s + 1) + da * L * (s ** 3 - 2 * s * s + s) + vb * (3 * s * s - 2 * s ** 3)
                 + db * L * (s ** 3 - s * s))
        fuera.append(np.array([lado_[0], lado_[1], largo[2]]))
    return fuera


def respuesta(origen, P):
    """Por cuadro, lo que el cuerpo hace por encima del trote."""
    i = np.arange(P["i0"], P["i0"] + P["total"] + 1)
    v = origen.v * 60
    w = np.gradient(P["psi"]) * 60
    c = np.tanh(v * P["r"] * w / CUERPO["fuerza"])
    R = dict(cadera=tarde(c, 2), pecho=tarde(c, 6, 5), cabeza=tarde(c, 4, 5), brazos=tarde(c, 10, 5))
    for parte, (antes, tope, ganancia) in CUERPO["adelanta"].items():
        viene = np.degrees(P["psi"][np.minimum(np.arange(len(w)) + antes, len(w) - 1)] - P["psi"])
        R["yaw_" + parte] = tarde(tope * np.tanh(ganancia * viene / tope), 0, 3)
    R["yaw_brazos"] = -CUERPO["brazo_atrasa"] * (np.degrees(P["psi"] - tarde(P["psi"], 8, 3)) + R["yaw_pecho"] - tarde(R["yaw_pecho"], 8, 3))
    tiron = np.gradient(P["r"]) * v * 60
    cabeceo = CUERPO["cabeceo_velocidad"] * (P["r"] - 1) + CUERPO["cabeceo_tiron"] * tiron
    R["cabeceo"] = tarde(CUERPO["cabeceo_tope"] * np.tanh(cabeceo / CUERPO["cabeceo_tope"]), 5, 5)
    return {k: x[i] for k, x in R.items()}


def giro_de(yaw, ladea, cabeceo=0.0):
    return (doblar.giro(doblar.ARRIBA, math.radians(yaw)) @ doblar.giro(np.array([0.0, 1.0, 0.0]), math.radians(ladea))
            @ doblar.giro(np.array([1.0, 0.0, 0.0]), math.radians(cabeceo)))


def mover(X, hijos, hueso, R, corre=(0.0, 0.0, 0.0)):
    """Gira lo que cuelga de `hueso` sobre su articulación."""
    q = X[hueso][:3, 3]
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, q - R @ q + corre
    for h in hijos[hueso]:
        X[h] = T @ X[h]


def tomar(origen, ficha, signo, fase0):
    """({hueso: matrices desde Root}, matrices de Root) de una toma."""
    P = plan(origen, ficha, signo, fase0)
    total, i0 = P["total"], P["i0"]
    R = respuesta(origen, P)
    dos = [origen.pose(P["fase"][k + i0], P["zancada"][k + i0]) for k in range(total + 1)]
    poses = dict(enumerate(x for x, _ in dos))
    correccion = {lado: pies(origen, P, lado, poses) for lado in ("Left", "Right")}
    toma = Toma(origen.marcha.largos, [crudo for _, crudo in dos])
    padres = origen.marcha.padres
    nombres = ["Hips", "Chest", "Neck", "Head", "LeftUpperArm", "RightUpperArm"]
    hijos = {h: [x for x in origen.huesos if doblar.cuelga(padres, x, h)] for h in nombres}
    todo, baja = [], []
    for k in range(total + 1):
        X = {h: m.copy() for h, m in poses[k].items()}
        ladea, c = CUERPO["ladea"], R["cadera"][k]
        cadera, pecho, cabeza = (R["yaw_" + p][k] for p in ("cadera", "pecho", "cabeza"))
        mover(X, hijos, "Hips", giro_de(cadera, ladea["cadera"] * c), (CUERPO["entra"] * c, 0.0, -CUERPO["baja"] * abs(c)))
        mover(X, hijos, "Chest", giro_de(pecho - cadera, ladea["pecho"] * R["pecho"][k], R["cabeceo"][k]))
        for h in ("Neck", "Head"):
            mover(X, hijos, h, giro_de((cabeza - pecho) / 2, ladea["cabeza"] * R["cabeza"][k] / 2, -R["cabeceo"][k] / 3))
        b = R["brazos"][k]
        # el de afuera de la curva se abre: con el giro a la izquierda es el derecho
        for lado, abre in (("Right", CUERPO["brazo_afuera"] * max(b, 0.0)), ("Left", CUERPO["brazo_afuera"] * min(b, 0.0))):
            mover(X, hijos, lado + "UpperArm", giro_de(R["yaw_brazos"][k], abre))
        corto = 0.0
        for lado in ("Left", "Right"):
            a, dx, dy = correccion[lado][k]
            punta = poses[k][lado + "Toes"][:3, 3]
            m = np.eye(4)
            m[:3, :3] = doblar.giro(doblar.ARRIBA, a)
            m[:3, 3] = punta + (dx, dy, 0) - m[:3, :3] @ punta
            for h in ("Foot", "Toes"):
                X[lado + h] = m @ poses[k][lado + h]
            v = X[lado + "UpperLeg"][:3, 3] - X[lado + "Foot"][:3, 3]
            alto = math.sqrt(max((doblar.ALCANCE * sum(toma.largos) - 0.001) ** 2 - v[0] ** 2 - v[1] ** 2, 1e-4))
            corto = max(corto, v[2] - alto)
        todo.append(X)
        baja.append(corto)
    baja = doblar.suave(baja, False)
    for k, X in enumerate(todo):
        for h in hijos["Hips"]:
            if not h.endswith(("Foot", "Toes")):
                X[h][2, 3] -= baja[k]
        yaw = math.radians(R["yaw_cadera"][k])
        for lado in ("Left", "Right"):
            doblar.pierna(toma, X, lado, k, correccion[lado][k][0], yaw / math.radians(doblar.ESTILO["cadera"]["adelanta"]))
    raiz = [doblar.plano(P["x"][k + i0], P["y"][k + i0], P["psi"][k + i0]) for k in range(total + 1)]
    return {h: [X[h] for X in todo] for h in origen.huesos}, raiz


def casos():
    """{nombre: (ficha, signo del giro, fase en que empieza)}. La derecha es el espejo: giro contrario y el otro pie."""
    fuera = {}
    for plantilla, ficha in TOMAS.items():
        lados = [("left", "right", 1, 0)] if ficha.get("sin_lado") else [("left", "right", 1, 0), ("right", "left", -1, PASO)]
        for a, b, signo, fase in lados:
            nombre = plantilla.format(a=a, b=b)
            fuera[nombre] = (ficha, signo, fase)
            if ficha.get("otro_pie"):
                fuera[nombre + "-r"] = (ficha, signo, (fase + PASO) % (2 * PASO))
    return fuera


def hacer(ob, cuales=None):
    if not hasattr(bpy.types.Action, "golpe_poses"):
        trote.corregir_animaciones.register()
    trote.M.usar(ob)
    marcha = trote.marcha(ob, trote.correccion("jog-loop")[0])
    origen = Origen(marcha, trote.curvas.numeros, trote.curvas.matrices)
    return {nombre: tomar(origen, *caso) for nombre, caso in casos().items() if cuales is None or nombre in cuales}


def escribir(ob, tomas):
    """Las acciones, con la misma cuenta que usa `trote.completar` para los clips que salen del trote."""
    for nombre in tomas:
        if nombre in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[nombre])
    trote.del_trote = lambda: {nombre: (lambda m, dos=dos: dos) for nombre, dos in tomas.items()}
    trote.completar(ob)


def exportar(ob, nombres, ruta):
    trote.M.activar(ob, False)
    for pb in ob.pose.bones:
        pb.matrix_basis.identity()
    datos = ob.animation_data
    datos.action = None
    for pista in list(datos.nla_tracks):
        datos.nla_tracks.remove(pista)
    for nombre in nombres:
        a = bpy.data.actions[nombre]
        pista = datos.nla_tracks.new()
        pista.name = nombre
        pista.strips.new(nombre, 0, a).action_slot = a.slots[0]
    ob.data.bones["Root"].use_deform = True
    bpy.context.view_layer.objects.active = ob
    ob.hide_set(False)
    bpy.data.objects["Goblin"].hide_select = False
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob or o.name == "Goblin")
    bpy.context.scene.render.fps = 60
    bpy.ops.export_scene.gltf(filepath=ruta, export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
                              export_skins=True, export_yup=True, export_def_bones=True)


if __name__ == "__main__" and "--" in sys.argv:
    carpeta = sys.argv[sys.argv.index("--") + 1]
    os.makedirs(carpeta, exist_ok=True)
    goblin = bpy.data.objects["GoblinRig"]
    hechas = hacer(goblin)
    escribir(goblin, hechas)
    exportar(goblin, list(hechas), os.path.join(carpeta, "tomas.glb"))
    for nombre, (_, raiz) in hechas.items():
        print("TOMA %-34s %.2f s  termina en (%+.2f, %+.2f) m" % (nombre, (len(raiz) - 1) / 60, raiz[-1][0, 3], raiz[-1][1, 3]))
