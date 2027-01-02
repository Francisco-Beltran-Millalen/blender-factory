"""Los giros del trote que empiezan cuando pisa el pie de adentro (`-r`). Frena y gira siempre el de afuera: si está en el aire, primero se pone.
Salen del giro corregido a mano.

Los de un paso (45 y 90) son un pasito apurado, en que el de adentro se suelta antes y el de afuera zapatea, y desde ahí la corrección entera.
Ese pie pisa más abierto y más adelante que en el trote, la cadera baja de una sola vez hasta lo más hondo de la corrección, sin rebotar con el
trote apurado, y el tronco se inclina hacia el giro: así se ve que frena.

Los grandes (135 y 180) son la propia corrección desde que se puede. Ésa empieza pisando el de afuera, frena con un paso del de adentro y otro del de
afuera, pivota sobre el de afuera y sale con el de adentro. Medio paso más tarde el de adentro ya viene por donde va en el trote cuando pisa: se
entra ahí directo desde el trote y el resto es la corrección. Sobra el primer medio paso, así que duran menos. Para no arrastrar ese pie, la
corrección se corre hacia donde el trote lo deja: lo que falta se reparte entre el camino, que frena antes, y el pie, que alarga la pisada.

Todo se mide en los clips: desde qué cuadro de la corrección se toma, cuánto dura el empalme y cuándo pisa cada pie.

    blender -b <goblin_trote.blend> --python generador/giros_otro_pie.py -- <carpeta>     # prueba: <carpeta>/giros_otro_pie.glb

No guarda el `.blend`.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(1, os.path.join(AQUI, "..", "corrector"))
import corregir_animaciones  # noqa: E402
import doblar  # noqa: E402
import trote  # noqa: E402
from corregir_animaciones.motor import convertir, curvas, poses  # noqa: E402
from corregir_animaciones.motor import manijas as M  # noqa: E402

PASO = (45, 90)                        # alcanza un paso
GRADOS = (135, 180)                    # hay que frenar
ORIGEN = "jog-turn-right-%d"           # la corrección de la que sale; la izquierda es espejo
NOMBRE = "jog-turn-%s-%d-r"
ADENTRO, AFUERA = "Right", "Left"      # girando a la derecha
SUELO = 0.015                          # metros sobre lo más bajo del trote: hasta ahí el pie está abajo
QUIETO = 0.05                          # metros por cuadro: más lento que esto, ya pisó
ALCANCE = 0.99                         # parte de la pierna que se usa; más allá baja la cadera
ASIENTA = 2                            # cuadros que tarda en quedar quieto un pie que acaba de llegar al suelo
# giros grandes
ESTIRA = 0.5                           # parte que alarga la pisada el pie de adentro; el resto lo absorbe el camino frenando antes
# giros de un paso
PASITO = 12                            # cuadros del paso que pone el pie de afuera: en el trote son 16. Más corto pide a la cadera más de lo que puede (`juez_clip.py`)
ZAPATEA = (0.05, -0.07)                # metros que el pie de afuera pisa más abierto y más adelante que en el trote: así frena
FRENA = 5                              # cuadros que el cuerpo se queda cargado sobre ese pie
SUELTA = 16                            # cuadros que tarda en volver de esa carga: más rápido, el tronco da un tirón de lado
CEDE = 0.005                           # metros que puede bajar la cadera para que la pierna alcance a ese pie
INCLINA = (("Hips", 2.5, 2), ("Chest", 3.5, 4), ("Head", -2.5, 8))  # grados que se ladea y que gira cada parte hacia adentro, antes que el camino
VUELVE = 0.7                           # parte de la corrección en que el pie de adentro alcanza el lugar que ella le da
AFIRMA = 0.975                         # parte de la pierna que se usa en el paso
ARCO = 0.025                           # metros que se levanta de más el pie que está por clavarse
HUNDE = 0.008                          # metros que la planta puede entrar en el suelo


def plano(m):
    """Lugar en el suelo y rumbo de un `Root` sin su reposo."""
    return np.array([m[0, 3], m[1, 3]]), math.atan2(m[1, 0], m[0, 0])


def mezcla(a, b, w):
    """Entre dos matrices: lugar y tamaño en recta, giro por el camino corto."""
    pa, qa, sa = Matrix(a).decompose()
    pb, qb, sb = Matrix(b).decompose()
    return np.array(Matrix.LocRotScale(pa.lerp(pb, w), qa.slerp(qb, w), sa.lerp(sb, w)))


def corrido(m, v):
    fuera = m.copy()
    fuera[:2, 3] += v
    return fuera


class Clips:
    """El trote y una corrección, en el espacio del mundo."""

    def __init__(self, ob, T):
        self.ob, self.T = ob, T
        self.reposo = {b.name: np.array(b.matrix_local) for b in ob.data.bones}
        self.trote = T.marcha(ob, T.correccion("jog-loop")[0])
        self.padres = self.trote.padres
        self.orden = sorted(self.padres, key=lambda h: len(ob.data.bones[h].parent_recursive))
        self.media = self.trote.n // 2
        self.paso = np.array([0.0, -self.trote.v])
        self.piso = self.trote.G[ADENTRO + "Toes"][:, 2, 3].min()
        self.plantas = plantas(ob, self.reposo)

    def del_trote(self, h, j):
        """El trote desde `Root`, `j` cuadros después de que pisa el pie de adentro."""
        return self.trote.cuadro(h, self.media + j)

    def del_trote_mundo(self, h, j):
        return corrido(self.del_trote(h, j), self.paso * j)

    def corregido(self, nombre):
        accion, espejo = self.T.correccion(nombre)
        poses.mostrar(self.ob, accion)
        n = curvas.largo(accion) + 1
        G = poses.muestrear(self.ob, [*self.padres, M.RUMBO], range(n))
        G["Root"] = G.pop(M.RUMBO)
        if espejo:
            G = convertir.reflejar(self.ob, G)
        return {h: np.array([np.array(m) for m in v]) for h, v in G.items()}


def plantas(ob, reposo):
    """Los vértices de cada pie y de sus dedos, vistos desde su hueso: con ellos se mide contra el suelo. La malla puede ser media con espejo."""
    malla = next(o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == ob for m in o.modifiers))
    a_hueso = ob.matrix_world.inverted() @ malla.matrix_world
    grupos = {g.name: [v.co for v in malla.data.vertices if any(x.group == g.index and x.weight > 0.5 for x in v.groups)]
              for g in malla.vertex_groups if g.name.endswith(("Foot", "Toes"))}
    fuera = {}
    for lado, otro in ((ADENTRO, AFUERA), (AFUERA, ADENTRO)):
        for h in ("Foot", "Toes"):
            suyos = grupos.get(lado + h) or [Vector((-v.x, v.y, v.z)) for v in grupos[otro + h]]
            fuera[lado + h] = np.array([[*(a_hueso @ v), 1.0] for v in suyos]) @ np.linalg.inv(reposo[lado + h]).T
    return fuera


def sobre_el_suelo(clips, lado, M_pie, dedos):
    """El mismo pie, levantado si algo de él queda bajo el suelo."""
    bajo = np.concatenate([clips.plantas[lado + "Foot"] @ M_pie.T, clips.plantas[lado + "Toes"] @ (M_pie @ dedos).T])[:, 2].min()
    m = M_pie.copy()
    m[2, 3] += max(0.0, -HUNDE - bajo)
    return m


def pisa(clips, G, lado, desde):
    """El primer cuadro desde `desde` en que ese pie llega al suelo después de estar en el aire."""
    z, p = G[lado + "Toes"][:, 2, 3], G[lado + "Toes"][:, :3, 3]
    abajo = z < clips.piso + SUELO
    aire = False
    for k in range(desde, len(z)):
        aire = aire or not abajo[k]
        if aire and abajo[k] and np.linalg.norm(p[k] - p[k - 1]) < QUIETO:
            return k
    raise ValueError("el pie %s no vuelve a pisar" % lado)


def entrada(clips, G, C):
    """El cuadro de la corrección en que el pie de adentro va por donde va en el trote cuando está por pisar."""
    dedos = ADENTRO + "Toes"
    meta = clips.del_trote(dedos, 0)[:3, 3]
    lejos = [np.linalg.norm((np.linalg.inv(C[k]) @ G[dedos][k])[:3, 3] - meta) for k in range(pisa(clips, G, ADENTRO, 1) + 1)]
    return int(np.argmin(lejos))


def pierna(X, D, lado, q):
    """Lleva el tobillo de `X` hasta `q`, con la rodilla hacia donde la tenía y sin cambiar los largos."""
    muslo, canilla, pie = (lado + h for h in ("UpperLeg", "LowerLeg", "Foot"))
    p, k, a = (Vector(X[h][:3, 3]) for h in (muslo, canilla, pie))
    l1, l2 = (k - p).length, (a - k).length
    v = Vector(q) - p
    d = min(v.length, 0.9995 * (l1 + l2))
    n = v.normalized()
    linea = (a - p).normalized()
    dobla = (k - p) - linea * (k - p).dot(linea)
    w = doblar.sstep((dobla.length - 0.01) / 0.04)          # casi recta, la rodilla apunta como el pie
    delante = Vector(D[:3, 1])
    delante.z = 0
    frente = (dobla.normalized() * w if w else Vector()) + delante.normalized() * (1 - w)
    plano_de = lambda eje, f: Matrix((eje, (f - eje * f.dot(eje)).normalized(), eje.cross(f - eje * f.dot(eje)).normalized())).transposed()
    gira = plano_de(n, frente) @ plano_de(linea, frente).transposed()
    nuevo = (frente - n * frente.dot(n)).normalized()
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    rodilla = p + n * x + nuevo * math.sqrt(max(l1 * l1 - x * x, 0.0))
    for h, de, hasta, antes in ((muslo, p, rodilla, k - p), (canilla, rodilla, p + n * d, a - k)):
        R = Matrix(X[h][:3, :3])
        R = (gira @ antes).rotation_difference(hasta - de).to_matrix() @ gira @ R
        X[h] = X[h].copy()
        X[h][:3, :3], X[h][:3, 3] = np.array(R), np.array(de)
    return p + n * d


def estado_del_pie(M_pie, M_dedos):
    """El giro del pie, dónde quedan sus dedos y el vector del tobillo a ellos visto desde el pie."""
    R = M_pie[:3, :3]
    return M_pie, M_dedos[:3, 3].copy(), np.linalg.solve(R, M_dedos[:3, 3] - M_pie[:3, 3])


def poner(M_pie, dedos, hasta_dedos):
    """El pie con ese giro y los dedos en `dedos`: su matriz, con el tobillo donde corresponde."""
    m = M_pie.copy()
    m[:3, 3] = dedos - m[:3, :3] @ hasta_dedos
    return m


def pie_de_adentro(clips, G, corre, k0, firme, total):
    """El pie de adentro llega como en el trote y alarga la pisada hasta donde lo planta la corrección, cayendo y frenando; desde ahí se queda
    quieto mientras toma el giro de ella. Devuelve su matriz en cada cuadro y el cuadro desde el que es la corrección."""
    pie, dedos = ADENTRO + "Foot", ADENTRO + "Toes"
    fuente = [estado_del_pie(corrido(G[pie][k0 + j], corre), corrido(G[dedos][k0 + j], corre)) for j in range(total)]
    trote = lambda j: estado_del_pie(clips.del_trote_mundo(pie, j), clips.del_trote_mundo(dedos, j))
    pisado = pisa(clips, G, ADENTRO, k0) - k0
    llega = firme + ASIENTA
    apoya = max(pisado + ASIENTA, llega)
    plantado = fuente[pisado + ASIENTA][1]
    estira = np.array([*(plantado - trote(firme)[1])[:2], 0.0])
    fuera = []
    for j in range(total):
        M_pie, d, hasta = fuente[j]
        if j < apoya:
            w = doblar.sstep((j - firme) / max(apoya - firme, 1))
            M_trote, d, hasta_trote = trote(min(j, firme))
            s = min(j / llega, 1.0)
            d = d + estira * (s * (2 - s))
            d[2] = d[2] * (1 - w) + plantado[2] * w + ARCO * math.sin(math.pi * s) ** 2
            M_pie = mezcla(M_trote, fuente[apoya][0], w)
            hasta = hasta_trote * (1 - w) + fuente[apoya][2] * w
        fuera.append(poner(M_pie, d, hasta))
    return fuera, apoya


def trote_firme(clips):
    """El primer cuadro, desde que pisa, en que el pie de adentro del trote ya no se mueve."""
    dedos = lambda j: clips.del_trote_mundo(ADENTRO + "Toes", j)[:3, 3]
    return next(j for j in range(1, clips.media) if np.linalg.norm(dedos(j + 1) - dedos(j)) < QUIETO / 5)


def pie_de_afuera(clips, G, corre, k0, junta, total):
    """El pie de afuera viene en el aire: va del trote a la pisada de la corrección en un solo vuelo."""
    h = AFUERA + "Foot"
    fuente = [corrido(G[h][k0 + j], corre) for j in range(total)]
    de0, de1 = clips.del_trote_mundo(h, 0)[:3, 3], clips.del_trote_mundo(h, 1)[:3, 3]
    a0, a1 = fuente[junta - 1][:3, 3], fuente[junta][:3, 3]
    for j in range(junta):
        s = j / junta
        q = (de0 * (2 * s ** 3 - 3 * s * s + 1) + (de1 - de0) * junta * (s ** 3 - 2 * s * s + s) + a1 * (3 * s * s - 2 * s ** 3)
             + (a1 - a0) * junta * (s ** 3 - s * s))
        m = mezcla(clips.del_trote_mundo(h, j), fuente[j], doblar.sstep(s))
        q[2] = m[2, 3]                                 # la altura, la de las dos marchas: conserva el arco del vuelo
        m[:3, 3] = q
        fuente[j] = m
    return fuente


def giro(clips, grados):
    """El giro a la derecha sobre el pie de adentro, hueso por hueso en el mundo: {hueso: [matriz por cuadro]}, con `Root`."""
    G = clips.corregido(ORIGEN % grados)
    padres, raiz = clips.padres, clips.reposo["Root"]
    C = [m @ np.linalg.inv(raiz) for m in G["Root"]]
    k0 = entrada(clips, G, C)
    junta = pisa(clips, G, AFUERA, k0) - k0            # ahí termina el empalme: desde ahí es la corrección, corrida
    total = len(C) - k0
    lugar, rumbo = zip(*(plano(m) for m in C))
    peso = lambda j: doblar.sstep(j / junta)

    firme = trote_firme(clips)
    planta = pisa(clips, G, ADENTRO, k0) + ASIENTA
    # la corrección se corre para que plante el pie de adentro cerca de donde lo deja el trote: lo que falte se reparte entre el camino, que
    # frena antes, y el pie, que alarga la pisada
    juntos = clips.del_trote_mundo(ADENTRO + "Toes", firme)[:2, 3] - G[ADENTRO + "Toes"][planta][:2, 3]
    seguido = sum(clips.paso * (1 - peso(j + 0.5)) + (lugar[k0 + j + 1] - lugar[k0 + j]) * peso(j + 0.5) for j in range(junta))
    corre = juntos + (seguido - lugar[k0 + junta] - juntos) * ESTIRA
    llega, sale = lugar[k0 + junta] + corre, lugar[k0 + junta + 1] - lugar[k0 + junta]

    def donde(j):
        """El camino del trote a la corrección, sin salto de velocidad en ninguna de las dos puntas."""
        if j >= junta:
            return lugar[k0 + j] + corre
        s = j / junta
        return (clips.paso * junta * (s ** 3 - 2 * s * s + s) + llega * (3 * s * s - 2 * s ** 3) + sale * junta * (s ** 3 - s * s))

    adentro, apoya = pie_de_adentro(clips, G, corre, k0, firme, total)
    metas = {ADENTRO: adentro, AFUERA: pie_de_afuera(clips, G, corre, k0, junta, total)}
    rumbos = [doblar.plano(*donde(j), rumbo[k0 + j] * peso(j)) for j in range(junta)]
    rodear(clips, rumbos, metas[AFUERA][:junta], adentro)

    cuadros = []
    for j in range(total):
        if j < junta:                                  # el cuerpo pasa del trote a la corrección
            local = {}
            for h in clips.orden:
                padre = padres[h]
                a = np.linalg.inv(raiz if padre == "Root" else clips.del_trote(padre, j)) @ clips.del_trote(h, j)
                local[h] = mezcla(a, np.linalg.inv(G[padre][k0 + j]) @ G[h][k0 + j], peso(j))
            X = {"Root": doblar.plano(*donde(j), rumbo[k0 + j] * peso(j)) @ raiz}
            for h in clips.orden:
                X[h] = X[padres[h]] @ local[h]
        else:
            X = {h: corrido(G[h][k0 + j], corre) for h in ("Root", *clips.orden)}
            local = {h: np.linalg.inv(X[padres[h]]) @ X[h] for h in clips.orden}
        for lado, meta in metas.items():               # el pie no atraviesa el suelo
            meta[j] = sobre_el_suelo(clips, lado, meta[j], local[lado + "Toes"])
        cuadros.append((X, local))
    faltan = plantar(clips, cuadros, metas, ALCANCE)
    print("OTRO PIE %d: desde el cuadro %d de la corrección, empalme de %d, el pie de adentro pisa en el %d, %d cuadros, baja %.0f mm" % (
        grados, k0, junta, apoya, total, max(faltan) * 1000))
    return {h: np.array([X[h] for X, _ in cuadros]) for h in ("Root", *clips.orden)}


def cortas(cuadros, metas, alcance):
    """Cuánto le falta a la pierna más corta para llegar a su pie, en cada cuadro."""
    faltan = []
    for j, (X, _) in enumerate(cuadros):
        corto = 0.0
        for lado, meta in metas.items():
            p, k, a = (X[lado + h][:3, 3] for h in ("UpperLeg", "LowerLeg", "Foot"))
            largo = alcance * (np.linalg.norm(k - p) + np.linalg.norm(a - k))
            v = p - meta[j][:3, 3]
            corto = max(corto, v[2] - math.sqrt(max(largo ** 2 - v[0] ** 2 - v[1] ** 2, 1e-4)))
        faltan.append(corto)
    return faltan


def plantar(clips, cuadros, metas, alcance):
    """Baja la cadera lo que falte para llegar a los dos pies y resuelve cada pierna hasta el suyo. `cuadros`: [(mundo, propio)] por cuadro."""
    padres = clips.padres
    faltan = doblar.suave(cortas(cuadros, metas, alcance), False, 3)
    for j, ((X, local), falta) in enumerate(zip(cuadros, faltan)):
        for h in clips.orden:
            if doblar.cuelga(padres, h, "Hips"):
                X[h] = X[h].copy()
                X[h][2, 3] -= falta
        for lado, meta in metas.items():
            resueltos = [lado + h for h in ("UpperLeg", "LowerLeg", "Foot")]
            if np.linalg.norm(meta[j] - X[resueltos[2]]) < 1e-5:
                continue                               # ya está
            q = pierna(X, meta[j], lado, meta[j][:3, 3])
            X[resueltos[2]] = meta[j].copy()
            X[resueltos[2]][:3, 3] = q
            for h in clips.orden:                      # lo que cuelga de la pierna la sigue
                if h not in resueltos and doblar.cuelga(padres, h, lado + "UpperLeg"):
                    X[h] = X[padres[h]] @ local[h]
    return faltan


def rodear(clips, C, libre, fijo, r=1):
    """Corre el pie libre hacia su lado lo que haga falta para que, al pasar, no quede más cerca del otro que los pies entre sí estando de pie."""
    cerca = abs(clips.reposo[ADENTRO + "Foot"][0, 3] - clips.reposo[AFUERA + "Foot"][0, 3])
    falta = []
    for k, (a, b) in enumerate(zip(libre, fijo)):
        v = C[k][:3, :3].T @ (a[:3, 3] - b[:3, 3])          # visto desde `Root`: +X es el lado del pie libre
        falta.append(max(0.0, math.sqrt(max(cerca ** 2 - v[1] ** 2 - v[2] ** 2, 0.0)) - v[0]))
    for k, corre in enumerate(doblar.suave(falta, False, r)):
        libre[k][:3, 3] += C[k][:3, :3] @ (corre, 0.0, 0.0)


def bajada(alturas):
    """Cuánto subir o bajar la cadera en cada cuadro para que, en vez de rebotar con el pasito, vaya en una sola curva desde el primero hasta el
    más hondo de la corrección: sale con la velocidad que traía y llega quieta. `alturas`: las de la cadera, en metros."""
    hondo = PASITO + int(np.argmin(alturas[PASITO:]))
    sale = (alturas[1] - alturas[0]) * hondo
    fuera = np.zeros(len(alturas))
    for j in range(hondo):
        s = j / hondo
        curva = alturas[0] * (2 * s ** 3 - 3 * s * s + 1) + sale * (s ** 3 - 2 * s * s + s) + alturas[hondo] * (3 * s * s - 2 * s ** 3)
        fuera[j] = curva - alturas[j]
    return fuera


def paso_doble(clips, grados):
    """El giro corregido, con el pasito que pone el pie de afuera: {hueso: [matriz por cuadro]} en el mundo, con `Root`.

    Medio ciclo del trote en `PASITO` cuadros, con el cuerpo avanzando como siempre: el de adentro se suelta antes y el de afuera zapatea. Ahí
    empieza la corrección, entera. El pie de adentro quedó más cerca de lo que ella supone: esa diferencia se va mientras vuela.
    Encima van la bajada de la cadera (`bajada`), la inclinación del tronco (`INCLINA`) y el zapateo: el pie de afuera pisa `ZAPATEA` más allá,
    o lo que la pierna alcance sin bajar la cadera más de `CEDE`."""
    G = clips.corregido(ORIGEN % grados)
    padres, raiz = clips.padres, clips.reposo["Root"]
    base = np.linalg.inv(raiz)
    corre = clips.paso * PASITO - plano(G["Root"][0] @ base)[0]
    total = PASITO + len(G["Root"])
    dedos = ADENTRO + "Toes"

    def fase(j):
        """Cuadros del trote que van: entra y sale a su paso, y en el medio corre."""
        u = j / PASITO
        return clips.media * (3 * u * u - 2 * u ** 3) + PASITO * (u - 3 * u * u + 2 * u ** 3)

    def del_trote(h, t):
        a = int(math.floor(t))
        return mezcla(clips.del_trote(h, a), clips.del_trote(h, a + 1), t - a)

    cuadros = []
    for j in range(total):
        if j < PASITO:
            X = {h: corrido(del_trote(h, fase(j)), clips.paso * j) for h in clips.orden}
            X["Root"] = corrido(np.eye(4), clips.paso * j) @ raiz
        else:
            X = {h: corrido(G[h][j - PASITO], corre) for h in ("Root", *clips.orden)}
        cuadros.append((X, {h: np.linalg.inv(X[padres[h]]) @ X[h] for h in clips.orden}))

    clava = next(j for j in range(1, PASITO) if fase(j) >= trote_firme(clips))
    suelta = next(j for j in range(clava + 1, PASITO) if clips.del_trote(dedos, math.ceil(fase(j)))[2, 3] > clips.piso + SUELO)
    vuelve = PASITO + (len(G["Root"]) - 1) * VUELVE
    pisado = [X[dedos][:2, 3].copy() for X, _ in cuadros]
    clavo = pisado[clava]
    metas = {lado: [X[lado + "Foot"].copy() for X, _ in cuadros] for lado in (ADENTRO, AFUERA)}
    dedos_afuera = [X[AFUERA + "Toes"][2, 3] for X, _ in cuadros]
    baja = bajada(np.array([X["Hips"][2, 3] for X, _ in cuadros]))
    sale = next(j for j in range(PASITO + FRENA, total) if dedos_afuera[j] > clips.piso + SUELO)
    for j, (X, local) in enumerate(cuadros):
        firme = doblar.suave5((j - 1) / PASITO) * (1 - doblar.suave5((j - PASITO - FRENA) / SUELTA))
        adelante = doblar.giro(doblar.ARRIBA, plano(X["Root"] @ base)[1]) @ doblar.FRENTE
        for h, ladea, gira in INCLINA:
            doblar.mover(X, padres, h, doblar.giro(doblar.ARRIBA, -math.radians(gira) * firme) @ doblar.giro(adelante, -math.radians(ladea) * firme),
                         (0.0, 0.0, baja[j] if h == "Hips" else 0.0))
        local.update({h: np.linalg.inv(X[padres[h]]) @ X[h] for h in clips.orden})
    for j in range(clava, total):
        queda = 1 - doblar.suave5((j - suelta) / (vuelve - suelta))            # apoyado no se mueve; en el aire se acerca a su lugar
        metas[ADENTRO][j][:2, 3] += (clavo - pisado[min(j, suelta)]) * queda
    for j in range(PASITO):
        for lado, meta in metas.items():
            meta[j] = sobre_el_suelo(clips, lado, meta[j], cuadros[j][1][lado + "Toes"])
    # se abre lo que se pidió o, si al alejarse el cuerpo la pierna no alcanza, lo que alcance sin hundir la cadera
    abre = [doblar.suave5(j / PASITO) * (1 - doblar.suave5((j - sale) / (total - 1 - sale))) for j in range(total)]
    plantado = [m.copy() for m in metas[AFUERA]]
    for parte in np.linspace(1, 0, 21):
        for m, antes, w in zip(metas[AFUERA], plantado, abre):
            m[:2, 3] = antes[:2, 3] + np.array(ZAPATEA) * w * parte
        if max(cortas(cuadros, metas, AFIRMA)) < CEDE:
            break
    faltan = plantar(clips, cuadros, metas, AFIRMA)
    print("PASO DOBLE %d: %d cuadros, el de adentro se suelta en el %d, el de afuera zapatea en el %d abierto %.0f cm, baja %.0f mm" % (
        grados, total, suelta, PASITO, ZAPATEA[0] * parte * 100, max(faltan) * 1000))
    return {h: np.array([X[h] for X, _ in cuadros]) for h in ("Root", *clips.orden)}


def hacer(ob):
    """{nombre: (vista, raiz)}, como `doblar.arco` y `doblar.paso`, para `trote.aparte`."""
    if not hasattr(bpy.types.Action, "golpe_poses"):
        corregir_animaciones.register()
    M.usar(ob)
    T = trote
    clips = Clips(ob, T)
    fuera = {}
    for g in (*PASO, *GRADOS):
        G = paso_doble(clips, g) if g in PASO else giro(clips, g)
        espejo = convertir.reflejar(ob, {h: [Matrix(m) for m in v] for h, v in G.items()})
        for lado, H in (("right", G), ("left", {h: np.array([np.array(m) for m in v]) for h, v in espejo.items()})):
            C = [m @ np.linalg.inv(clips.reposo["Root"]) for m in H["Root"]]
            vista = {h: [np.linalg.inv(c) @ m for c, m in zip(C, v)] for h, v in H.items() if h != "Root"}
            fuera[NOMBRE % (lado, g)] = (vista, C)
    M.activar(ob, False)                               # se mostraron las correcciones: el cuerpo queda suelto
    return fuera


def probar(carpeta):
    """Los mete en el `.blend` abierto, sin guardarlo, y exporta sólo éstos."""
    ob = bpy.data.objects["GoblinRig"]
    hechos = hacer(ob)
    T = trote
    for nombre in hechos:
        if nombre in bpy.data.actions:
            bpy.data.actions.remove(bpy.data.actions[nombre])
    T.del_trote = lambda: {n: (lambda m, v=v: v) for n, v in hechos.items()}
    T.completar(ob)
    M.activar(ob, False)
    datos = ob.animation_data
    datos.action = None
    for pista in list(datos.nla_tracks):
        datos.nla_tracks.remove(pista)
    for pb in ob.pose.bones:
        pb.matrix_basis.identity()
    for nombre in hechos:
        a = bpy.data.actions[nombre]
        pista = datos.nla_tracks.new()
        pista.name = nombre
        pista.strips.new(nombre, 0, a).action_slot = a.slots[0]
    ob.data.bones["Root"].use_deform = True
    ob.hide_set(False)
    bpy.context.view_layer.objects.active = ob
    bpy.data.objects["Goblin"].hide_select = False
    for o in bpy.context.view_layer.objects:
        o.select_set(o is ob or o.name == "Goblin")
    os.makedirs(carpeta, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(carpeta, "giros_otro_pie.glb"), export_format="GLB", use_selection=True,
                              export_animations=True, export_animation_mode="NLA_TRACKS", export_force_sampling=True,
                              export_optimize_animation_size=False, export_skins=True, export_yup=True, export_def_bones=True)


if __name__ == "__main__" and "--" in sys.argv:
    probar(sys.argv[sys.argv.index("--") + 1])
