"""Mete las articulaciones en su rango y lima los golpes: dos reglas generales sobre clips ya hechos, sin nada por clip.

`trote.py -- exportar` lo aplica después de `plantar.py`, sólo a los clips derivados: el `.blend` no cambia. Mide con la misma cuenta que `revisar_cuerpo.py`
y los topes de `cuerpo.toml`.

Rango. Un tobillo que pasa su flexión con el pie apoyado levanta el talón girando sobre la base de los dedos, que quedan en el
suelo, y la pierna se resuelve otra vez; en el aire gira el pie solo. Una cadera o una rodilla que se pasan se abren sólo con el
pie en el aire; al abrir la rodilla la pierna se va atrás desde la cadera y el pie no baja. La corrección entra y sale en unos cuadros.

Golpes. Donde `suavidad.py` acusa un canal, el hueso que lo mueve se acerca a sus vecinos, un poco cada vuelta, hasta que deja de
acusarlo o llega a su tope. Después la punta de cada pie que apoyaba vuelve a donde estaba.

Qué clips pasan por aquí lo decide `trote.py`. Los extremos de un clip que no es ciclo quedan: empalman con otros.
"""
import bpy
import numpy as np
from mathutils import Matrix, Quaternion

import cuerpo as C
import plantar
import revisar_cuerpo as R
import suavidad
from corregir_animaciones.motor import curvas, poses

TOPE_RANGO = 20.0        # grados que se corrige, como mucho, una articulación de un clip derivado
TOPE_LIMA = 10.0         # grados que un hueso de un clip derivado se aparta de lo que traía al limarlo
VUELTAS = 12             # de limado, como mucho
PASADAS = 5              # de la corrección de rango, como mucho: cada una pide lo que todavía sobra
SOBRA = 0.3              # grados fuera de rango que ya no vale la pena corregir
ATRAS = 30.0             # grados que la pierna puede irse atrás desde la cadera
CAMBIA, CORRE = 0.05, 1e-4    # grados y metros desde los que un hueso cuenta como cambiado al escribir
CORRE_PIE = 0.030        # metros que una rodilla abierta puede correr el pie
APOYA = 0.020            # metros de la punta sobre su altura de reposo
VENTANA = {-2: 0.25, -1: 0.6, 0: 1.0, 1: 0.6, 2: 0.25}
A_LIMAR = ("pico", "temblor", "frenazo", "aceleracion", "tiron")
HUESOS_DE = {"cadera": ["UpperLeg"], "rodilla": ["LowerLeg"], "tobillo": ["Foot"], "columna": ["Spine", "Chest"],
             "cuello": ["Neck", "Head"], "codo": ["LowerArm"], "antebrazo": ["LowerArm", "Hand"], "muneca": ["Hand"],
             "hombro": ["UpperArm"], "brazo": ["UpperArm"]}
SIN_LADO = ("Spine", "Chest", "Neck", "Head")
BASE = np.array([[1.0, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]])     # de Blender (Z arriba) a glTF


def giro_x(radianes):
    c, s = np.cos(radianes), np.sin(radianes)
    return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])


def sobre(eje, radianes):
    x, y, z = eje
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(radianes) * K + (1 - np.cos(radianes)) * K @ K


class Esqueleto:
    """Lo que `revisar_cuerpo.Cuerpo` pide, sacado del esqueleto de Blender."""

    def __init__(self, ob):
        huesos = ob.data.bones
        self.reposo = {h: BASE @ np.array(huesos[h].matrix_local) for h in C.HUESOS}
        self.reposo_local = {h.name: np.array(h.matrix_local) for h in huesos}
        self.padre = {h.name: h.parent.name if h.parent else None for h in huesos}
        self.nombres = [h.name for h in huesos if h.name in C.HUESOS or h.name == "Root"]      # ya vienen de padre a hijo
        self.hijos = {n: [m for m in self.nombres if self.cuelga(m, n)] for n in self.nombres}
        self.cuerpo = R.Cuerpo(self)

    def cuelga(self, hueso, de):
        while hueso and hueso != de:
            hueso = self.padre[hueso]
        return hueso == de


class Clip:
    def __init__(self, ob, esqueleto, nombre):
        self.e, self.nombre, self.ciclo = esqueleto, nombre, suavidad.es_ciclo(nombre)
        accion = bpy.data.actions[nombre]
        datos = ob.animation_data
        datos.action, datos.action_slot = accion, accion.slots[0]
        G = poses.muestrear(ob, esqueleto.nombres, range(curvas.largo(accion) + 1))
        self.G = {h: np.array([np.array(m) for m in v]) for h, v in G.items()}
        self.antes = {h: v.copy() for h, v in self.G.items()}
        self.largo = len(self.G["Root"])
        self.n = self.largo - 1 if self.ciclo else self.largo
        self.suelo = {lado: esqueleto.reposo_local[lado + "Toes"][2, 3] + APOYA for lado in plantar.PIES}
        self.apoyado = {lado: self.antes[lado + "Toes"][:, 2, 3] < self.suelo[lado] for lado in plantar.PIES}

    def medir(self):
        pose = {h: (BASE[:3, :3] @ unidad_de(self.G[h]), self.G[h][:, :3, 3] @ BASE[:3, :3].T) for h in C.HUESOS}
        return pose, self.e.cuerpo.medir(pose)

    def girar(self, hueso, k, giro, centro):
        """`hueso` y todo lo que cuelga de él, girados `giro` alrededor de `centro`, en el cuadro `k`."""
        for h in self.e.hijos[hueso]:
            m = self.G[h][k]
            m[:3, :3] = giro @ m[:3, :3]
            m[:3, 3] = centro + giro @ (m[:3, 3] - centro)

    def repartir(self, x, radio=3):
        """`x` extendido a sus vecinos, sin bajar de `x`: entra y sale en unos cuadros."""
        n = self.n
        indice = (lambda i: i % n) if self.ciclo else (lambda i: min(max(i, 0), n - 1))
        alto = np.array([max(x[indice(i + j)] for j in range(-radio, radio + 1)) for i in range(n)])
        for _ in range(2):
            alto = np.array([np.mean([alto[indice(i + j)] for j in range(-1, 2)]) for i in range(n)])
        alto = np.maximum(alto, x)
        if not self.ciclo:
            alto *= np.minimum(1.0, np.minimum(np.arange(n), np.arange(n)[::-1]) / 2.0)
        return alto

    def cerrar(self):
        if not self.ciclo:
            return
        padre = self.e.padre
        for h in self.e.nombres:
            if padre[h]:
                self.G[h][-1] = self.G[padre[h]][-1] @ np.linalg.inv(self.G[padre[h]][0]) @ self.G[h][0]


def unidad_de(m):
    return m[:, :3, :3] / np.linalg.norm(m[:, :3, :3], axis=1, keepdims=True)


def eje(clip, hueso, k):
    """El eje de costado de un hueso: el X del mundo en reposo, llevado por la pose."""
    giro = unidad_de(clip.G[hueso])[k] @ unidad_de(clip.e.reposo_local[hueso][None])[0].T
    return giro[:, 0] / np.linalg.norm(giro[:, 0])


def sostener(clip, lado, k, alto):
    """Lleva la pierna atrás desde la cadera hasta que el tobillo vuelve a la altura `alto`: abrir la rodilla no baja el pie."""
    cadera = clip.G[lado + "UpperLeg"][k][:3, 3].copy()
    x = eje(clip, lado + "UpperLeg", k)
    brazo = clip.G[lado + "Foot"][k][:3, 3] - cadera
    falta = lambda a: alto - (cadera + sobre(x, a) @ brazo)[2]
    tope = np.radians(ATRAS)
    if falta(0.0) <= 1e-4:
        return
    menos, mas = 0.0, tope
    for _ in range(20):
        medio = (menos + mas) / 2
        menos, mas = (medio, mas) if falta(medio) > 0 else (menos, medio)
    clip.girar(lado + "UpperLeg", k, sobre(x, mas), cadera)


def abrir(clip, articulacion, lado, theta):
    """Cadera y rodilla: sólo con el pie en el aire."""
    hueso = lado + {"cadera": "UpperLeg", "rodilla": "LowerLeg"}[articulacion]
    signo = 1.0 if articulacion == "cadera" else -1.0
    for k in range(clip.n):
        if theta[k] > 0:
            alto = clip.G[lado + "Foot"][k][2, 3]
            clip.girar(hueso, k, sobre(eje(clip, hueso, k), signo * np.radians(theta[k])), clip.G[hueso][k][:3, 3].copy())
            if articulacion == "rodilla":
                sostener(clip, lado, k, alto)


def tobillo(clip, lado, theta, peso):
    """Baja la punta o, apoyado (`peso` 1), sube el talón sobre la base de los dedos, que quedan como estaban."""
    pie, dedos = lado + "Foot", lado + "Toes"
    for k in range(clip.n):
        if theta[k] <= 0:
            continue
        w, angulo = peso[k], np.radians(theta[k])
        x = eje(clip, pie, k)
        tobillo_, punta, suyos = clip.G[pie][k][:3, 3].copy(), clip.G[dedos][k][:3, 3].copy(), clip.G[dedos][k].copy()
        centro = tobillo_ * (1 - w) + punta * w
        giro = sobre(x, angulo)
        meta = centro + giro @ (tobillo_ - centro)
        pierna = plantar.pierna(clip, lado, k, meta - tobillo_, 0.0)
        pie_nuevo = clip.G[pie][k].copy()
        pie_nuevo[:3, :3] = giro @ pie_nuevo[:3, :3]
        pie_nuevo[:3, 3] = pierna["Foot"][:3, 3]
        clip.G[lado + "UpperLeg"][k] = pierna["UpperLeg"]
        clip.G[lado + "LowerLeg"][k] = pierna["LowerLeg"]
        clip.G[pie][k] = pie_nuevo
        suyos[:3, 3] = pie_nuevo[:3, 3] + giro @ (punta - tobillo_)
        suyos[:3, :3] = sobre(x, angulo * (1 - w)) @ suyos[:3, :3]
        clip.G[dedos][k] = suyos


def meter_en_rango(clip, aplanado):
    hecho = {}
    for articulacion in ("cadera", "rodilla", "tobillo"):
        if articulacion == "tobillo" and aplanado:      # el clip guarda el pie sin la pendiente: el juego se la pone
            continue
        maximo = C.RANGOS[articulacion, "flexion"][1]
        for lado in plantar.PIES:
            pide = np.zeros(clip.n)
            base = {h: clip.G[h].copy() for h in clip.e.nombres}
            peso = np.clip(clip.repartir(clip.apoyado[lado][:clip.n].astype(float), 1), 0, 1)
            for _ in range(PASADAS):
                medida = clip.medir()[1][articulacion, "flexion", lado][:clip.n]
                sobra = np.maximum(medida - maximo, 0.0)
                if articulacion != "tobillo":
                    sobra[clip.apoyado[lado][:clip.n]] = 0.0
                if sobra.max() < SOBRA:
                    break
                pide = np.minimum(pide + clip.repartir(sobra), TOPE_RANGO)
                theta = pide if articulacion == "tobillo" else pide * (1 - peso)
                for h in clip.e.nombres:
                    clip.G[h] = base[h].copy()
                if articulacion == "tobillo":
                    tobillo(clip, lado, theta, peso)
                else:
                    abrir(clip, articulacion, lado, theta)
            # abrir la rodilla corre el pie: el juego saca sus pisadas de ese recorrido y con más de esto cambia qué pie apoya
            dedos = lado + "Toes"
            if articulacion == "rodilla" and np.linalg.norm(clip.G[dedos][:, :3, 3] - base[dedos][:, :3, 3], axis=1).max() > CORRE_PIE:
                for h in clip.e.nombres:
                    clip.G[h] = base[h].copy()
                continue
            if pide.max() > 0:
                hecho[articulacion + " " + lado] = round(float(pide.max()), 1)
    return hecho


def local(clip, G, hueso):
    return np.linalg.inv(unidad_de(G[clip.e.padre[hueso]])) @ unidad_de(G[hueso])


def cuaternion(m):
    return np.array(Matrix(m.tolist()).to_quaternion())


def angulo_entre(a, b):
    return np.degrees(2 * np.arccos(np.clip(abs(float(a @ b)), 0.0, 1.0)))


def relajar(clip, hueso, pesos, originales):
    """Acerca el giro local de `hueso` en cada cuadro de `pesos` al medio de sus vecinos, sin pasar `TOPE_LIMA` del original."""
    padre, n = clip.e.padre[hueso], clip.n
    q = [cuaternion(m) for m in local(clip, clip.G, hueso)]
    nuevos = {}
    for k, w in pesos.items():
        vecinos = [q[(k - 1) % n], q[(k + 1) % n]]
        medio = sum(v if v @ q[k] >= 0 else -v for v in vecinos)
        medio /= np.linalg.norm(medio)
        t = 0.5 * w
        while t > 0.02:
            r = q[k] * (1 - t) + medio * t
            r /= np.linalg.norm(r)
            if angulo_entre(r, originales[k]) <= TOPE_LIMA:
                nuevos[k] = r
                break
            t *= 0.5
    for k, r in nuevos.items():
        Gp = unidad_de(clip.G[padre])[k]
        giro = Gp @ np.array(Quaternion(r).to_matrix()) @ np.array(Quaternion(q[k]).to_matrix()).T @ Gp.T
        clip.girar(hueso, k, giro, clip.G[hueso][k][:3, 3].copy())


def limar(clip, desde):
    """Relaja los huesos que `suavidad.py` acusa, sin apartarlos demasiado de como están en `desde`. Devuelve cuáles tocó."""
    n, originales, tocados = clip.n, {}, set()
    for _ in range(VUELTAS):
        pose, medidas = clip.medir()
        pedidos = {}
        for f in suavidad.faltas_de_suavidad(clip.e.cuerpo, pose, medidas, clip.nombre):
            if f["que"] not in A_LIMAR:
                continue
            for corto in HUESOS_DE.get(f["canal"].split()[0], []):
                hueso = corto if corto in SIN_LADO else f["lado"] + corto
                for d, w in VENTANA.items():
                    k = f["cuadro"] + d
                    if clip.ciclo:
                        k %= n
                    elif not 1 <= k <= n - 2:
                        continue
                    pedidos.setdefault(hueso, {})[k] = max(w, pedidos.get(hueso, {}).get(k, 0.0))
        if not pedidos:
            break
        for hueso, pesos in pedidos.items():
            if hueso not in originales:
                originales[hueso] = [cuaternion(m) for m in local(clip, desde, hueso)]
            relajar(clip, hueso, pesos, originales[hueso])
            tocados.add(hueso)
    return tocados


def gravedad(clip):
    """Cuánto se pasa el clip de lo normal: lo peor y la suma."""
    pose, medidas = clip.medir()
    sobra = [f["veces"] - 1 for f in suavidad.faltas_de_suavidad(clip.e.cuerpo, pose, medidas, clip.nombre)]
    return max(sobra, default=0.0) * 10 + sum(sobra)


def reponer_puntas(clip, referencia):
    """La punta de un pie que apoyaba vuelve a donde estaba en `referencia`."""
    for lado in plantar.PIES:
        dedos = lado + "Toes"
        cerca = clip.repartir(clip.apoyado[lado][:clip.n].astype(float), 2)
        for k in range(clip.n):
            mueve = (referencia[dedos][k][:3, 3] - clip.G[dedos][k][:3, 3]) * min(cerca[k], 1.0)
            if np.linalg.norm(mueve) < 1e-5:
                continue
            for h, m in plantar.pierna(clip, lado, k, mueve, 0.0).items():
                clip.G[lado + h][k] = m


def escribir(ob, clip):
    """Cambia en la acción las curvas de los huesos cuyo giro o lugar local cambió. Devuelve cuánto, en grados, el que más."""
    e, huesos = clip.e, ob.data.bones
    valores, mayor = {}, 0.0
    for h in e.nombres:
        padre = huesos[h].parent
        if not padre:
            continue
        relativo = padre.matrix_local.inverted() @ huesos[h].matrix_local
        locales = [[(Matrix(G[padre.name][k].tolist()) @ relativo).inverted() @ Matrix(G[h][k].tolist()) for k in range(clip.largo)]
                   for G in (clip.antes, clip.G)]
        cambio = max(angulo_entre(np.array(a.to_quaternion()), np.array(b.to_quaternion())) for a, b in zip(*locales))
        corre = max((a.translation - b.translation).length for a, b in zip(*locales))
        if cambio > CAMBIA or corre > CORRE:
            valores[h] = curvas.numeros(locales[1])
            mayor = max(mayor, cambio)
    if not valores:
        return 0.0
    accion = bpy.data.actions[clip.nombre]
    for fc in [fc for fc in curvas.curvas(accion) if fc.data_path.split('"')[1] in valores
               and fc.data_path.rsplit(".", 1)[-1] in ("location", "rotation_quaternion")]:
        curvas.curvas(accion).remove(fc)
    curvas.densa(accion, valores)
    return mayor


def corregir(clip, aplanado):
    rango = meter_en_rango(clip, aplanado)
    if rango:
        clip.cerrar()
    en_rango = {h: v.copy() for h, v in clip.G.items()}
    grave, tocados = gravedad(clip), set()
    for _ in range(2):
        hechos = limar(clip, en_rango)
        if hechos:
            reponer_puntas(clip, en_rango)
            tocados |= hechos
    if tocados:
        clip.cerrar()
        if gravedad(clip) >= grave:          # reponer el pie le pasó el golpe a otra articulación: el clip queda sin limar
            clip.G, tocados = en_rango, set()
    return rango, tocados


def ajustar(ob, nombres, aplanado):
    """`aplanado(nombre)`: los que guardan el pie sin la pendiente."""
    datos = ob.animation_data
    silencio = [pista.mute for pista in datos.nla_tracks]
    for pista in datos.nla_tracks:
        pista.mute = True
    esqueleto = Esqueleto(ob)
    for nombre in nombres:
        for pb in ob.pose.bones:
            pb.matrix_basis.identity()
        clip = Clip(ob, esqueleto, nombre)
        rango, tocados = corregir(clip, aplanado(nombre))
        mayor = escribir(ob, clip)
        if mayor:
            print("AJUSTADO %-28s %4.1f°  rango %s  limados %d huesos" % (nombre, mayor, rango or "-", len(tocados)))
    datos.action = None
    for pb in ob.pose.bones:
        pb.matrix_basis.identity()
    for pista, mute in zip(datos.nla_tracks, silencio):
        pista.mute = mute
