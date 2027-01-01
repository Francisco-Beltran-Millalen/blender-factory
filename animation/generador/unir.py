"""Clips seguidos en una sola acción, para juzgar en Blender la unión entre ellos sin abrir el juego.

    blender -b <copia de goblin_trote.blend> --python generador/unir.py

Cada fila de `PRUEBAS` es una lista de tramos (clip, cuadros). Cada clip va como lo recibe el juego, con su corrección elegida. Los ciclos siguen
por la fase en que iban; los demás van enteros y empiezan en su propia pisada, así que el tramo anterior tiene que llegar a ella.

Al cambiar de clip, el anterior sigue andando mientras el nuevo toma el cuerpo: `CAMBIO` cuadros. También se mezcla lo que avanza y gira `Root`. Al final `plantar.py` deja quietos los pies que apoyan.

Al salir de un giro el tronco no se endereza de golpe: lo que se ladea por encima del trote se va de a poco (`SUELTA`). Los clips no cambian.

La acción queda en la sección *Pruebas* del corrector, con la lista de sus clips. No es un clip del juego: `trote.py` no la exporta.
"""
import json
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
import plantar  # noqa: E402
import trote  # noqa: E402
from corregir_animaciones.motor import convertir, curvas, poses  # noqa: E402
from corregir_animaciones.motor import manijas as M  # noqa: E402

TROTE, ABIERTA, CERRADA = "jog-loop", "jog-arc-left-wide-loop", "jog-arc-left-tight-loop"
# tramos: (clip, cuadros) o (ciclo, cuadros, grados por paso): el mismo ciclo, girando de a poco. Un ciclo se alarga hasta la pisada en que entra
# el clip que sigue.
PRUEBAS = {
    "prueba-jog-completa": [("jog-start", None), (TROTE, 32), (TROTE, 48, 22), ("jog-turn-left-45", None), (TROTE, 32), (TROTE, 32, 15),
                            ("jog-turn-left-45-r", None), (TROTE, 32), ("jog-turn-right-90", None), (TROTE, 32),
                            ("jog-turn-right-135", None), (TROTE, 32), ("jog-stop", None)],
    "prueba-jog-arranques": [tramo for giro in ("", "-turn-left-45", "-turn-left-45-r", "-turn-left-90", "-turn-left-90-r", "-turn-left-135", "-turn-left-180")
                             for tramo in (("jog-start" + giro, None), (TROTE, 32), ("jog-stop", None))],
    "prueba-jog-arc-turn-left-45-suelta": [(TROTE, 32), (ABIERTA, 32), (CERRADA, 16), ("jog-turn-left-45", None), (TROTE, 32),
                                           (ABIERTA, 32), ("jog-turn-left-45-r", None), (TROTE, 32)],
}
# Girar de a poco: el ciclo no cambia, sólo se carga hacia adentro. Como `doblar.ESTILO`, para `CARGA` grados por paso.
CARGADO = dict(cadera=dict(ladea=4, adelanta=3, cabecea=0), pecho=dict(ladea=7, adelanta=5, cabecea=0), cabeza=dict(ladea=-7, adelanta=0, cabecea=0),
               baja=0.0, entra=0.03, alcance=0.987, paso=dict(baja=0.0, ladea=0.0), pie=dict(dentro=0.0, fuera=0.02), base=(0.105, 0.31),
               gira_pie=0.4, brazo=dict(abre=0, cierra=0, vaiven=0.0, codo=0))
CARGA = 30.0
MIRA = 16                                              # grados que la cabeza mira hacia adentro
ENTRA = dict(mira=8, rumbo=16, cuerpo=24)              # cuadros: primero la cabeza, después el camino, al final el peso
CAMBIO = 12                                            # cuadros: lo que dura la mezcla del juego
EMPALME = 5                                            # lo mismo al terminar un clip que no es ciclo: ya llega en la pose, sólo falta su velocidad
FRENA = 2.0                                            # cuadros que sigue de largo un clip terminado
SUELTA = 4.0                                           # cuadros: el ladeo que sobra parte quieto y en tres veces esto casi no queda
LADEA = {"Chest": 1.0, "Head": -0.4}                   # lo que toma cada parte; la cabeza se vuelve a nivelar


class Clip:
    """Un clip del juego: cada hueso visto desde su padre (o desde `Root`) y lo que `Root` avanza y gira en cada cuadro."""

    def __init__(self, ob, nombre):
        self.ciclo = poses.es_ciclo(nombre)
        huesos = ob.data.bones
        elegida, espejo = trote.correccion(nombre)
        if elegida:
            propios = {h: curvas.matrices(v) for h, v in convertir.al_juego(ob, elegida, espejo).items()}
            self.G = self._mundo(huesos, propios)
        else:
            poses.mostrar(ob, bpy.data.actions[nombre])
            n = curvas.largo(bpy.data.actions[nombre]) + 1
            self.G = {h: np.array([np.array(m) for m in v]) for h, v in poses.muestrear(ob, M.del_juego(ob), range(n)).items()}
        raiz = self.G.pop("Root") @ np.linalg.inv(np.array(huesos["Root"].matrix_local))
        self.n = len(raiz) - 1
        vista = {h: np.linalg.inv(raiz) @ m for h, m in self.G.items()}
        self.L = {h: np.linalg.inv(vista[huesos[h].parent.name]) @ m if huesos[h].parent.name in vista else m for h, m in vista.items()}
        pasos = np.linalg.inv(raiz[:-1]) @ raiz[1:]
        self.pasos = np.stack([pasos[:, 0, 3], pasos[:, 1, 3], np.arctan2(pasos[:, 1, 0], pasos[:, 0, 0])], 1)

    @staticmethod
    def _mundo(huesos, propios):
        G = {}
        for h in sorted(propios, key=lambda h: len(huesos[h].parent_recursive)):
            padre, reposo = huesos[h].parent, huesos[h].matrix_local
            relativo = np.array(padre.matrix_local.inverted() @ reposo if padre else reposo)
            G[h] = (G[padre.name] @ relativo if padre else relativo) @ np.array([np.array(m) for m in propios[h]])
        return G

    def pose(self, h, k):
        """El hueso en el cuadro `k`. Pasado el final, sigue con la velocidad que traía y frena."""
        L = self.L[h]
        if self.ciclo or k <= self.n:
            return L[k % self.n if self.ciclo else k]
        sigue = FRENA * (1 - np.exp((self.n - k) / FRENA))
        antes, fin = Matrix(L[-2]), Matrix(L[-1])
        eje, a = (fin.to_quaternion() @ antes.to_quaternion().inverted()).to_axis_angle()
        fuera = Matrix.Rotation(a * sigue, 4, eje) @ fin.to_quaternion().to_matrix().to_4x4()
        fuera.translation = fin.translation + (fin.translation - antes.translation) * sigue
        return np.array(fuera)

    def paso(self, k):
        return self.pasos[k % self.n if self.ciclo else min(k, self.n - 1)]


class Girando:
    """Un ciclo que va derecho y empieza a girar `grados` por paso. Las piernas siguen el camino; el resto es el mismo ciclo, cargado."""
    ciclo = False

    def __init__(self, ob, marcha, k0, dura, grados):
        total = dura + marcha.n                        # sigue girando mientras el clip que viene toma el cuerpo
        por_cuadro, parte = math.radians(grados) * 2 / marcha.n, grados / CARGA
        sube = lambda k, en: doblar.suave5((k - k0) / en)
        acumula = np.concatenate([[0.0], np.cumsum([sube(k0 + (i + 0.5) / 8, ENTRA["rumbo"]) / 8 for i in range(8 * (total + 3 * marcha.n))])])
        rumbo = lambda k: por_cuadro * float(np.interp((k - k0) * 8, np.arange(len(acumula)), acumula))
        antes, doblar.ESTILO = doblar.ESTILO, CARGADO
        try:
            vista, C = doblar.doblar(marcha, k0, k0 + total, rumbo, lambda k: parte * sube(k, ENTRA["cuerpo"]), False)
        finally:
            doblar.ESTILO = antes
        for i in range(total + 1):
            X = {h: m[i] for h, m in vista.items()}
            doblar.mover(X, marcha.padres, "Head", doblar.giro(doblar.ARRIBA, math.radians(MIRA) * parte * sube(k0 + i, ENTRA["mira"])))
            for h, m in X.items():
                vista[h][i] = m
        vista = {h: np.array(m) for h, m in vista.items()}
        self.n = total
        self.L = {h: np.linalg.inv(vista[marcha.padres[h]]) @ m if marcha.padres[h] in vista else m for h, m in vista.items()}
        pasos = np.linalg.inv(np.array(C[:-1])) @ np.array(C[1:])
        self.pasos = np.stack([pasos[:, 0, 3], pasos[:, 1, 3], np.arctan2(pasos[:, 1, 0], pasos[:, 0, 0])], 1)

    pose, paso = Clip.pose, Clip.paso


def mezcla(a, b, w):
    pa, qa, sa = Matrix(a).decompose()
    pb, qb, sb = Matrix(b).decompose()
    return np.array(Matrix.LocRotScale(pa.lerp(pb, w), qa.slerp(qb, w), sa.lerp(sb, w)))


def unir(ob, tramos):
    """({hueso: matrices desde Root}, matrices de Root, cuadro en que empieza cada tramo)."""
    clips = {n: Clip(ob, n) for n in dict.fromkeys(t[0] for t in tramos)}
    marcha, n = trote.marcha(ob, trote.correccion(TROTE)[0]), clips[TROTE].n
    filas, empieza, fases, fase = [], [], [], 0        # por cuadro: [(clip, cuadro propio, parte que entró, cuadros que tarda)], del más viejo al nuevo
    cambio = CAMBIO
    for i, (nombre, dura, *grados) in enumerate(tramos):
        clip, sigue = clips[nombre], clips[tramos[i + 1][0]] if i + 1 < len(tramos) else None
        k0, llega = fase % n if clip.ciclo else 0, None
        if clip.ciclo:
            if sigue and not sigue.ciclo:
                dura += (pisada(sigue, clips[TROTE], 0) - fase - dura) % n
            llega = fase + dura
            if grados:
                clip, k0 = Girando(ob, marcha, k0, dura, grados[0]), 0
        else:
            dura, llega = clip.n, pisada(clip, clips[TROTE], -1)
            while llega <= fase:
                llega += n
        empieza.append(len(filas))
        previas = filas[-1] if filas else []
        for j in range(dura):
            filas.append([(c, k + j + 1, w + (j + 1) / d, d) for c, k, w, d in previas] + [(clip, k0 + j, j / cambio if previas else 1.0, cambio)])
        cambio = EMPALME if not clips[nombre].ciclo or (sigue is clips[nombre] and not grados) else CAMBIO
        fases += list(np.linspace(fase, llega, dura, endpoint=False))
        fase = llega % n
    filas.append([(c, k + 1, w + 1 / d, d) for c, k, w, d in filas[-1]])
    fases.append(fase)
    huesos = ob.data.bones
    orden = sorted(clips[TROTE].L, key=lambda h: len(huesos[h].parent_recursive))
    vista, raiz, C = {h: [] for h in orden}, [], np.eye(4)
    for fila in filas:
        X = {}
        for h in orden:
            m = None
            for clip, k, e, _ in fila:
                w = doblar.suave5(e)
                m = clip.pose(h, k) if m is None or w >= 1 else mezcla(m, clip.pose(h, k), w) if w > 0 else m
            padre = huesos[h].parent.name
            X[h] = X[padre] @ m if padre in X else m
            vista[h].append(X[h])
        raiz.append(C)
        v = None
        for clip, k, e, _ in fila:
            w = doblar.suave5(e)
            v = clip.paso(k) if v is None else v + (clip.paso(k) - v) * w
        C = C @ doblar.plano(*v)
    vista = {h: np.array(m) for h, m in vista.items()}
    gira = np.zeros(len(filas))                        # un arranque, una frenada o un giro que frena manejan su propio peso: no se tocan
    for t, a, b in zip(tramos, empieza, [*empieza[1:], len(filas)]):
        gira[a:b] = clips[t[0]].ciclo or "turn" in t[0].split("-") and clips[t[0]].n < n
    soltar(ob, vista, clips[TROTE], fases, gira)
    return vista, raiz, empieza


def ladeo(ob, chest):
    """Radianes que el pecho se inclina hacia la izquierda, visto desde `Root`."""
    return np.arcsin((chest[:, :3, :3] @ np.array(ob.data.bones["Chest"].matrix_local)[:3, :3].T)[:, 0, 2])


def soltar(ob, vista, trote_, fases, gira):
    """Suma al tronco lo que le falta para que el ladeo del giro se vaya de a poco."""
    padres = {h: ob.data.bones[h].parent.name for h in vista}
    pecho = trote_.L["Chest"]
    h = padres["Chest"]
    while h in trote_.L:
        pecho, h = trote_.L[h] @ pecho, padres[h]
    propio = np.interp(np.array(fases) % trote_.n, np.arange(trote_.n + 1), ladeo(ob, pecho))
    sobra = (ladeo(ob, vista["Chest"]) - propio) * gira
    queda = np.zeros(len(sobra))
    for signo in (1, -1):
        q = v = 0.0
        for k, x in enumerate(np.maximum(signo * sobra, 0.0)):
            v += (x - q) / SUELTA ** 2 - 2 * v / SUELTA
            q += v
            if q <= x:
                q, v = x, 0.0
            queda[k] += signo * q
    falta = queda - sobra
    for k, a in enumerate(falta):
        X = {h: m[k] for h, m in vista.items()}
        for h, parte in LADEA.items():
            doblar.mover(X, padres, h, doblar.giro(doblar.FRENTE, a * parte))
        for h, m in X.items():
            vista[h][k] = m


def pisada(clip, trote_, cuadro):
    """La fase del trote cuya pose es la de ese cuadro (el primero o el último) de este clip: 0 o medio ciclo."""
    lejos = lambda k: sum(np.linalg.norm(clip.L[h][cuadro] - trote_.L[h][k]) for h in trote_.L)
    return min((0, trote_.n // 2), key=lejos)


def hacer(ob):
    if not hasattr(bpy.types.Action, "golpe_poses"):
        trote.corregir_animaciones.register()
    M.usar(ob)
    hechas = {}
    for nombre, tramos in PRUEBAS.items():
        vista, raiz, empieza = unir(ob, tramos)
        if nombre in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[nombre])
        M.activar(ob, False)
        trote.escribir(ob, {nombre: (vista, raiz)})
        plantar.plantar(ob, [nombre])
        hechas[nombre] = list(zip(empieza, (t[0] for t in tramos)))
        bpy.data.actions[nombre]["tramos"] = json.dumps(hechas[nombre])
        print("UNIDA %s: %s" % (nombre, ", ".join("%d %s" % x for x in hechas[nombre])))
    return hechas


if __name__ == "__main__":
    hacer(bpy.data.objects["GoblinRig"])
    bpy.ops.wm.save_mainfile(compress=True)
