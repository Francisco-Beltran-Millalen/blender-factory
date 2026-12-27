"""Mejora la malla del goblin sin mover ninguna articulación del cuerpo: cabeza, proporciones, nariz, colmillos y manos.

    blender -b ../animation/personajes/goblin/goblin_v14.blend --python goblin/discarded_v15.py -- goblin/discarded_v15.blend   (desde models/)

El archivo de origen no se modifica: guarda una versión nueva. Parte siempre de la v14 (usa sus números de vértice).

Qué hace, en este orden
- Nariz: ganchuda. Un caballete, la punta adelante y abajo, alas más anchas que el puente y un agujero por lado,
  hundido en la cara de abajo y corrido hacia afuera para que quede el tabique.
- Colmillos: salen del labio de abajo, se curvan hacia afuera y arriba y terminan en punta.
- Cabeza: más chica, escalada desde su articulación. Las orejas y sus huesos van con ella, en el esqueleto del juego y
  en los de control. Una escala pareja no cambia el giro de ningún hueso, así que los clips no se enteran.
- Cuerpo: cada parte se ensancha o se afina alrededor de su hueso, según sus pesos. Los pies no se tocan, porque los
  clips se apoyan en ellos.
- Manos: nuevas desde la muñeca. Cuatro dedos separados desde los nudillos y un pulgar que sale del costado de la
  palma, con un anillo de 6 vértices en cada articulación: así los encuentra `retarget/manos.py`.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

MALLA = "Goblin"
RIG = "GoblinRig"
ESQUELETOS = ("GoblinRig", "GoblinControl", "GoblinMetarig")
OREJAS = ("Ear", "extra")                 # así se llaman sus huesos en el del juego y en los de control
CABEZA = 0.86                             # escala de la cabeza, desde el hueso `Head`

# ancho (x) y fondo (y) del tronco respecto del original, por altura en metros; entre medio se interpola suave
TRONCO = ((0.60, 1.00, 1.00), (0.70, 0.98, 1.00), (0.80, 0.95, 0.97), (0.90, 1.04, 1.03), (1.00, 1.13, 1.07), (1.07, 1.12, 1.06),
          (1.13, 1.12, 1.10), (1.19, 1.08, 1.04), (1.25, 1.00, 1.00))
HOMBRO = ((0.10, 0.0), (0.17, 0.8))       # desde qué x se apaga el ensanche del tronco, y cuánto
# grosor alrededor del hueso: (fracción del largo, escala)
MIEMBROS = {
    "UpperArm": ((0.0, 1.13), (0.4, 1.16), (0.75, 1.10), (1.0, 1.08)),
    "LowerArm": ((0.0, 1.08), (0.30, 1.24), (0.70, 1.10), (1.0, 1.0)),
    "UpperLeg": ((0.0, 1.0), (0.35, 1.05), (1.0, 1.0)),
    "LowerLeg": ((0.0, 1.0), (0.28, 1.04), (0.65, 1.04), (0.8, 1.0), (1.0, 1.0)),
}

# nariz: vértice de la v14 -> sitio nuevo, antes de achicar la cabeza
NARIZ = {
    29: (0, -.1580, 1.3355), 28: (0, -.1750, 1.3270), 30: (0, -.1960, 1.3130), 31: (0, -.2110, 1.2900),
    32: (0, -.2180, 1.2570), 33: (0, -.2080, 1.2390), 34: (0, -.1690, 1.2520),
    363: (.0060, -.1500, 1.3360), 362: (.0070, -.1670, 1.3265), 364: (.0085, -.1905, 1.3125), 365: (.0125, -.2050, 1.2895),
    366: (.0165, -.2070, 1.2560), 367: (.0105, -.2020, 1.2415), 368: (.0150, -.1660, 1.2535),
    360: (.0110, -.1500, 1.3240), 359: (.0150, -.1700, 1.3090), 378: (.0215, -.1790, 1.2860),
    379: (.0185, -.1440, 1.3090), 382: (.0300, -.1520, 1.2870),
    399: (.0345, -.1790, 1.2600), 398: (.0395, -.1530, 1.2670), 433: (.0330, -.1460, 1.2570),
}
FOSA = (366, 367, 368, 399)               # la cara de abajo de la nariz, donde va el agujero
HUNDE = 0.009

# colmillo: centro, ancho y fondo de cada anillo, antes de achicar la cabeza
COLMILLO_VIEJO = range(549, 557)
ENCIA = (434, 436, 457, 456)              # el hueco del labio de donde sale
COLMILLO = (((.0430, -.1440, 1.2380), .0118), ((.0470, -.1540, 1.2440), .0112), ((.0535, -.1620, 1.2560), .0095),
            ((.0585, -.1625, 1.2700), .0062), ((.0600, -.1590, 1.2830), .0012))

ANILLO_MUNECA = (855, 155, 156, 151, 854, 152, 153, 154)     # delante, dorso (3), detrás, palma (3)
# la mano se mide desde el centro de la muñeca: (a lo largo, hacia el pulgar, hacia el dorso), en metros
TAMANO_MANO = 1.12
LARGO_MANO = Vector((0.25, -0.12, -0.96))
PALMA = (   # por anillo: 5 puntos del dorso y 5 de la palma, del pulgar al meñique, y los dos costados
    (((.022, .025, .013), (.022, .014, .020), (.022, .000, .022), (.022, -.014, .020), (.022, -.025, .013)),
     ((.022, .025, -.016), (.022, .013, -.021), (.022, .000, -.020), (.022, -.013, -.021), (.022, -.025, -.016)),
     (.020, .031, -.002), (.022, -.030, -.002)),
    (((.056, .036, .010), (.058, .019, .017), (.058, .000, .019), (.056, -.018, .017), (.052, -.034, .009)),
     ((.054, .034, -.017), (.056, .017, -.018), (.056, .000, -.014), (.054, -.017, -.018), (.050, -.033, -.017)),
     (.056, .041, -.004), (.051, -.039, -.004)),
    (((.088, .042, .007), (.094, .0205, .013), (.095, .000, .014), (.090, -.0195, .012), (.079, -.037, .006)),
     ((.086, .041, -.012), (.091, .0205, -.014), (.092, .000, -.014), (.087, -.0195, -.014), (.077, -.036, -.012)),
     (.087, .045, -.002), (.078, -.040, -.003)),
)
# dedo: largo, ancho en la segunda articulación, abanico en grados y cuánto dobla cada articulación en reposo
DEDOS = ((.083, .0200, 7.0, (12, 20, 14)), (.092, .0205, 1.5, (15, 23, 15)),
         (.085, .0195, -4.0, (18, 26, 16)), (.067, .0175, -11.0, (21, 28, 17)))
TRAMOS = (0.44, 0.30, 0.26)
AFINA = (1.0, 0.90, 0.56)                 # ancho en la segunda articulación, en la tercera y en la punta
PULGAR = (((.074, .062, -.019), .0120), ((.097, .077, -.025), .0108), ((.121, .085, -.032), .0064))
MANO_EN_MUNECA = 0.85                     # el primer anillo de la mano todavía sigue un poco al antebrazo


def suave(tabla, t):
    """Interpola una tabla (t, valores...) sin quiebres."""
    if t <= tabla[0][0]:
        return tabla[0][1:]
    for a, b in zip(tabla, tabla[1:]):
        if t <= b[0]:
            u = (t - a[0]) / (b[0] - a[0])
            u = u * u * (3 - 2 * u)
            return tuple(p + (q - p) * u for p, q in zip(a[1:], b[1:]))
    return tabla[-1][1:]


class Malla:
    """La malla en bmesh, con las formas correctivas siguiendo cada cambio."""

    def __init__(self, ob):
        self.ob = ob
        self.bm = bmesh.new()
        self.bm.from_mesh(ob.data)
        self.bm.verts.ensure_lookup_table()
        self.v = list(self.bm.verts)       # por número de la v14; no se renumera al borrar
        self.pesos = self.bm.verts.layers.deform.verify()
        self.uv = self.bm.loops.layers.uv.active
        self.formas = list(self.bm.verts.layers.shape.values())

    def mover(self, v, co):
        delta = Vector(co) - v.co
        for capa in self.formas:
            v[capa] = v[capa] + delta
        v.co = v.co + delta

    def nuevo(self, co, pesos):
        v = self.bm.verts.new(co)
        for capa in self.formas:
            v[capa] = v.co
        for grupo, peso in pesos.items():
            v[self.pesos][grupo] = peso
        return v

    def cara(self, vs, color):
        f = self.bm.faces.new(vs)
        f.smooth = False
        for l in f.loops:
            l[self.uv].uv = color
        return f

    def color(self, v):
        return v.link_faces[0].loops[0][self.uv].uv.copy()

    def borrar(self, vs):
        bmesh.ops.delete(self.bm, geom=vs, context="VERTS")

    def puente(self, a, b, color):
        n = len(a)
        return [self.cara([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]], color) for k in range(n)]


def nariz(m, negro):
    for i, co in NARIZ.items():
        m.mover(m.v[i], co)
    vs = [m.v[i] for i in FOSA]
    cara = next(f for f in m.bm.faces if set(f.verts) == set(vs))
    borde = list(cara.verts)
    piel = cara.loops[0][m.uv].uv.copy()
    cara.normal_update()
    adentro = -cara.normal
    centro = sum((v.co for v in borde), Vector()) / 4 + Vector((.0030, 0, 0))   # corrido hacia afuera: queda el tabique
    pesos = dict(borde[0][m.pesos].items())
    m.bm.faces.remove(cara)
    boca = [m.nuevo(centro + (v.co - centro) * 0.62, pesos) for v in borde]
    fondo = [m.nuevo(centro + (v.co - centro) * 0.40 + adentro * HUNDE, pesos) for v in borde]
    m.puente(borde, boca, piel)
    m.puente(boca, fondo, negro)
    m.cara(fondo, negro)


def colmillos(m):
    encia = [m.v[i] for i in ENCIA]
    marfil = next(f for f in m.v[553].link_faces).loops[0][m.uv].uv.copy()
    piel = m.color(m.v[402])
    pesos = dict(encia[0][m.pesos].items())
    m.borrar([m.v[i] for i in COLMILLO_VIEJO])
    centros = [Vector(c) for c, _ in COLMILLO]
    antes = encia
    medio = sum((v.co for v in encia), Vector()) / 4
    u = encia[0].co - medio
    sentido = 1 if (centros[1] - centros[0]).cross(u).dot(encia[1].co - medio) > 0 else -1
    for k, (c, ancho) in enumerate(COLMILLO):
        c = centros[k]
        eje = (centros[min(k + 1, len(centros) - 1)] - centros[max(k - 1, 0)]).normalized()
        # sección cuadrada; la primera esquina se arrastra de anillo en anillo para que el colmillo no se retuerza
        u = (u - eje * u.dot(eje)).normalized()
        w = eje.cross(u) * sentido
        anillo = [m.nuevo(c + d * ancho, pesos) for d in (u, w, -u, -w)]
        m.puente(antes, anillo, piel if k == 0 else marfil)
        antes = anillo
    m.cara(antes, marfil)


def cabeza(m, rig, nombres):
    pivote = rig.data.bones["Head"].head_local.copy()
    grupos = {i for n, i in nombres.items() if n == "Head" or "Ear" in n}
    for v in m.bm.verts:
        w = v[m.pesos]
        total = sum(w.values())
        parte = sum(p for g, p in w.items() if g in grupos) / total if total else 0
        if parte > 0:
            m.mover(v, v.co + (pivote - v.co) * (1 - CABEZA) * parte)
    for nombre in ESQUELETOS:
        ob = bpy.data.objects[nombre]
        oculto = ob.hide_get(), ob.hide_viewport
        ob.hide_viewport = False
        ob.hide_set(False)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        for h in ob.data.edit_bones:
            h.use_connect = h.use_connect and not any(o in h.name for o in OREJAS)
        puntas = {h.name: (h.head.copy(), h.tail.copy()) for h in ob.data.edit_bones if any(o in h.name for o in OREJAS)}
        for n, (a, b) in puntas.items():
            h = ob.data.edit_bones[n]
            h.head, h.tail = pivote + (a - pivote) * CABEZA, pivote + (b - pivote) * CABEZA
        bpy.ops.object.mode_set(mode="OBJECT")
        ob.hide_set(oculto[0])
        ob.hide_viewport = oculto[1]
        print("orejas: %d huesos en %s" % (len(puntas), nombre))


def cuerpo(m, rig, nombres):
    tronco = {nombres[n] for n in ("Hips", "Spine", "Chest", "Neck", "Head", "LeftShoulder", "RightShoulder")}
    huesos = {}
    for parte, tabla in MIEMBROS.items():
        h = rig.data.bones["Left" + parte]
        huesos[nombres["Left" + parte]] = (h.head_local.copy(), h.tail_local.copy(), tabla)
    # los huesos que corrigen el hombro engordan con el brazo: si siguieran al tronco, el deltoides se pellizca
    for n, g in nombres.items():
        if n.startswith(("LeftShoulderHalf", "LeftArmpitFix")):
            huesos[g] = huesos[nombres["LeftUpperArm"]]
    for v in m.bm.verts:
        w = v[m.pesos]
        total = sum(w.values())
        if not total:
            continue
        p, delta = v.co, Vector()
        for g, peso in w.items():
            if g in huesos:
                a, b, tabla = huesos[g]
                eje = b - a
                t = (p - a).dot(eje) / eje.length_squared
                delta += (p - a - eje * t) * (suave(tabla, t)[0] - 1) * peso / total
            else:       # el tronco, y los huesos que corrigen hombro y cadera
                fuera = g not in tronco and p.z < 0.6
                sx, sy = (1, 1) if fuera else suave(TRONCO, p.z)
                cerca = 1 - suave(HOMBRO, p.x)[0]           # la articulación no se mueve: el ancho se apaga al llegar
                delta += Vector((p.x * (sx - 1) * cerca, (p.y - 0.035) * (sy - 1), 0)) * peso / total
        if p.x < 1e-5:
            delta.x = 0
        m.mover(v, p + delta)


def mano(m, nombres):
    muneca = [m.v[i] for i in ANILLO_MUNECA]
    piel = m.color(muneca[0])
    a_mano, antebrazo = nombres["LeftHand"], nombres["LeftLowerArm"]
    viejos = [v for v in m.bm.verts if v[m.pesos].get(a_mano, 0) > 0.3]
    m.borrar(viejos)
    solo = {a_mano: 1.0}
    centro = sum((v.co for v in muneca), Vector()) / 8
    A = LARGO_MANO.normalized()
    R = Vector((0, -1, 0))
    R = (R - A * R.dot(A)).normalized()
    D = R.cross(A)
    D = D if D.x > 0 else -D
    ejes = Matrix((A, R, D)).transposed()

    def en(p):
        return centro + ejes @ Vector(p) * TAMANO_MANO

    # la palma: cada anillo da la vuelta por el costado del pulgar, el dorso, el del meñique y la palma
    anillos = []
    for k, (dorso, palma, pulgar, menique) in enumerate(PALMA):
        pesos = {a_mano: MANO_EN_MUNECA, antebrazo: 1 - MANO_EN_MUNECA} if k == 0 else solo
        anillos.append([m.nuevo(en(p), pesos) for p in (pulgar, *dorso, menique, *reversed(palma))])
    a = anillos[0]
    f, d1, d2, d3, b, p3, p2, p1 = muneca
    for q in ((f, d1, a[2], a[1]), (d1, d2, a[3], a[2]), (d2, d3, a[4], a[3]), (d3, b, a[5], a[4]), (b, a[7], a[6], a[5]),
              (b, p3, a[8], a[7]), (p3, p2, a[9], a[8]), (p2, p1, a[10], a[9]), (p1, f, a[11], a[10]), (f, a[1], a[0], a[11])):
        m.cara(q, piel)
    for k, (a, b) in enumerate(zip(anillos, anillos[1:])):
        for i in range(12):
            if k == 0 and i in (0, 11):
                continue                                   # el hueco de donde sale el pulgar
            m.cara((a[i], a[(i + 1) % 12], b[(i + 1) % 12], b[i]), piel)

    # hexágono de un dedo: dorso (2), costado, palma (2), costado
    def anillo(c, lado, alto, ancho, grueso):
        return [m.nuevo(c + lado * x * ancho / 2 + alto * y * grueso / 2, solo)
                for x, y in ((.58, 1), (-.58, 1), (-1, 0), (-.58, -1), (.58, -1), (1, 0))]

    def cerrar(r):
        m.cara((r[0], r[1], r[2], r[5]), piel)
        m.cara((r[5], r[2], r[3], r[4]), piel)

    # los dedos: entre dos vecinos hay un punto en medio de la membrana, que comparten
    K = anillos[2]
    dorso, palma = K[1:6], list(reversed(K[7:12]))
    medio = [K[0]] + [m.nuevo((dorso[i].co + palma[i].co) / 2 - A * .004, solo) for i in (1, 2, 3)] + [K[6]]
    for k, (largo, ancho, abanico, dobla) in enumerate(DEDOS):
        largo, ancho = largo * TAMANO_MANO, ancho * TAMANO_MANO
        boca = [dorso[k], dorso[k + 1], medio[k + 1], palma[k + 1], palma[k], medio[k]]
        c = sum((v.co for v in boca), Vector()) / 6
        giro = Matrix.Rotation(math.radians(abanico) * (1 if D.cross(A).dot(R) > 0 else -1), 3, D)
        rumbo, lado = giro @ A, giro @ R
        antes = boca
        for t, afina, grados in zip(TRAMOS, AFINA, dobla):
            baja = Matrix.Rotation(math.radians(grados), 3, lado)
            if (baja @ rumbo).dot(D) > rumbo.dot(D):
                baja.transpose()
            rumbo = baja @ rumbo
            c = c + rumbo * largo * t
            alto = lado.cross(rumbo)
            alto = alto if alto.dot(D) > 0 else -alto
            r = anillo(c, lado, alto, ancho * afina, ancho * afina * 0.98)
            m.puente(antes, r, piel)
            antes = r
        cerrar(antes)

    # el pulgar: su raíz son los seis puntos del hueco; el largo de la mano hace de costado y el dorso de arriba
    a, b = anillos[0], anillos[1]
    raiz = [b[1], a[1], a[0], a[11], b[11], b[0]]
    antes, atras = raiz, sum((v.co for v in raiz), Vector()) / 6
    puntos = [en(p) for p, _ in PULGAR]
    for k, (c, ancho) in enumerate(zip(puntos, (w * TAMANO_MANO for _, w in PULGAR))):
        sigue = puntos[min(k + 1, 2)]
        rumbo = (sigue - atras).normalized()
        lado = (A - rumbo * A.dot(rumbo)).normalized()
        alto = lado.cross(rumbo)
        alto = alto if alto.dot(D) > 0 else -alto
        r = anillo(c, lado, alto, ancho * 2, ancho * 1.8)
        m.puente(antes, r, piel)
        antes, atras = r, c
    cerrar(antes)


def main():
    destino = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
    ob, rig = bpy.data.objects[MALLA], bpy.data.objects[RIG]
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    nombres = {g.name: g.index for g in ob.vertex_groups}
    m = Malla(ob)
    negro = m.color(m.v[673])
    nariz(m, negro)
    colmillos(m)
    cabeza(m, rig, nombres)
    cuerpo(m, rig, nombres)
    mano(m, nombres)
    bmesh.ops.recalc_face_normals(m.bm, faces=m.bm.faces[:])
    sueltos = [e for e in m.bm.edges if len(e.link_faces) != 2 and not all(abs(v.co.x) < 1e-4 for v in e.verts)]
    print("vértices %d, caras %d, triángulos %d, bordes abiertos %d" % (
        len(m.bm.verts), len(m.bm.faces), 2 * sum(len(f.verts) - 2 for f in m.bm.faces), len(sueltos)))
    m.bm.to_mesh(ob.data)
    ob.data.update()
    bpy.ops.wm.save_as_mainfile(filepath=destino)


main()
