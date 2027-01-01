"""Los giros grandes del trote sobre el otro pie (`-r`): empiezan cuando pisa el pie de adentro y giran hacia ese mismo lado.

No son un espejo del giro corregido a mano, pero salen de él. Ése empieza pisando el de afuera, frena con un paso del de adentro y otro del de
afuera, pivota sobre el de afuera y sale con el de adentro. Medio paso más tarde el de adentro ya viene pisando en el mismo sitio en que pisa el
trote: se entra ahí directo desde el trote y el resto es la corrección, igual. Sobra el primer medio paso, así que duran menos.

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

GRADOS = (135, 180)                    # los de menos se resuelven con un paso (`trote.GRADOS_OTRO_PIE`)
ORIGEN = "jog-turn-right-%d"           # la corrección de la que sale; la izquierda es espejo
NOMBRE = "jog-turn-%s-%d-r"
ADENTRO, AFUERA = "Right", "Left"      # girando a la derecha
SUELO = 0.015                          # metros sobre lo más bajo del trote: hasta ahí el pie está abajo
QUIETO = 0.05                          # metros por cuadro: más lento que esto, ya pisó
ALCANCE = 0.99                         # parte de la pierna que se usa; más allá baja la cadera
VUELVE = 0.6                           # parte del último vuelo en que el pie de adentro recupera el lugar de la corrección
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
    for h, de, hasta, antes, desde in ((muslo, p, rodilla, k - p, p), (canilla, rodilla, p + n * d, a - k, k)):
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


def pie_de_adentro(clips, G, corre, k0, total):
    """El pie de adentro pisa donde lo pone el trote, que es donde ya iba a pisar, y ahí se queda mientras la corrección lo tiene apoyado.
    Al levantarse se le va quitando la diferencia con el lugar de la corrección. Devuelve su matriz en cada cuadro."""
    pie, dedos = ADENTRO + "Foot", ADENTRO + "Toes"
    fuente = [estado_del_pie(corrido(G[pie][k0 + j], corre), corrido(G[dedos][k0 + j], corre)) for j in range(total)]
    trote = lambda j: estado_del_pie(clips.del_trote_mundo(pie, j), clips.del_trote_mundo(dedos, j))
    quieto = lambda j: (trote(j)[1][2] < clips.piso + SUELO and np.linalg.norm(trote(j)[1] - trote(j - 1)[1]) < QUIETO / 2)
    apoya = next(j for j in range(1, clips.media) if quieto(j))
    pisado = pisa(clips, G, ADENTRO, k0) - k0
    levanta = next(j for j in range(max(pisado, apoya) + 1, total) if np.linalg.norm(fuente[j][1] - fuente[j - 1][1]) > QUIETO / 2)
    difiere = trote(apoya)[1] - fuente[max(pisado, apoya)][1]
    difiere[2] = 0
    de0, de1, lugar = trote(0)[1], trote(1)[1], fuente[max(pisado, apoya)][1] + difiere
    fuera = []
    for j in range(total):
        M_pie, d, hasta = fuente[j]
        if j >= apoya:
            d = d + difiere * (1 - doblar.sstep((j - levanta) / (VUELVE * (total - 1 - levanta))))
        else:
            s = j / apoya
            d = (de0 * (2 * s ** 3 - 3 * s * s + 1) + (de1 - de0) * apoya * (s ** 3 - 2 * s * s + s) + lugar * (3 * s * s - 2 * s ** 3))
            M_pie = mezcla(trote(j)[0], M_pie, doblar.sstep(s))
            hasta = trote(j)[2] * (1 - doblar.sstep(s)) + fuente[j][2] * doblar.sstep(s)
        fuera.append(poner(M_pie, d, hasta))
    return fuera, levanta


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

    nuevo = [np.zeros(2)]
    for j in range(junta):
        w = peso(j + 0.5)
        nuevo.append(nuevo[-1] + clips.paso * (1 - w) + (lugar[k0 + j + 1] - lugar[k0 + j]) * w)
    corre = nuevo[junta] - lugar[k0 + junta]
    donde = lambda j: nuevo[j] if j < junta else lugar[k0 + j] + corre

    adentro, levanta = pie_de_adentro(clips, G, corre, k0, total)
    metas = {ADENTRO: adentro, AFUERA: pie_de_afuera(clips, G, corre, k0, junta, total)}

    cuadros, faltan = [], []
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
        corto = 0.0                                    # lo que hay que bajar la cadera para alcanzar los dos pies
        for lado, meta in metas.items():
            p, k, a = (X[lado + h][:3, 3] for h in ("UpperLeg", "LowerLeg", "Foot"))
            largo = max(ALCANCE * (np.linalg.norm(k - p) + np.linalg.norm(a - k)), np.linalg.norm(a - p))
            v = p - meta[j][:3, 3]
            corto = max(corto, v[2] - math.sqrt(max(largo ** 2 - v[0] ** 2 - v[1] ** 2, 1e-4)))
        cuadros.append((X, local))
        faltan.append(corto)
    faltan = doblar.suave(faltan, False, 3)

    for j, ((X, local), falta) in enumerate(zip(cuadros, faltan)):
        for h in clips.orden:
            if doblar.cuelga(padres, h, "Hips"):
                X[h] = X[h].copy()
                X[h][2, 3] -= falta
        for lado, meta in metas.items():
            resueltos = [lado + h for h in ("UpperLeg", "LowerLeg", "Foot")]
            if np.linalg.norm(meta[j] - X[resueltos[2]]) < 1e-5:
                continue                               # es la corrección tal cual
            q = pierna(X, meta[j], lado, meta[j][:3, 3])
            X[resueltos[2]] = meta[j].copy()
            X[resueltos[2]][:3, 3] = q
            for h in clips.orden:                      # lo que cuelga de la pierna la sigue
                if h not in resueltos and doblar.cuelga(padres, h, lado + "UpperLeg"):
                    X[h] = X[padres[h]] @ local[h]

    print("OTRO PIE %d: desde el cuadro %d de la corrección, empalme de %d, el pie de adentro se levanta en el %d, %d cuadros, baja %.0f mm" % (
        grados, k0, junta, levanta, total, max(faltan) * 1000))
    return {h: np.array([X[h] for X, _ in cuadros]) for h in ("Root", *clips.orden)}


def hacer(ob):
    """{nombre: (vista, raiz)}, como `doblar.arco` y `doblar.paso`, para `trote.completar`."""
    if not hasattr(bpy.types.Action, "golpe_poses"):
        corregir_animaciones.register()
    M.usar(ob)
    T = trote
    clips = Clips(ob, T)
    fuera = {}
    for g in GRADOS:
        G = giro(clips, g)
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
