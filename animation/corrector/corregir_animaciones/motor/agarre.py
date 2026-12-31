"""Lleva cada mano al mango por lo que mide la mano, no por dónde la traía el clip: el hueco de los dedos cerrados queda sobre el eje."""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import manijas as M

DEDOS, FALANGES = ("Index", "Middle", "Ring", "Little"), ("Proximal", "Intermediate", "Distal")
MANGO = (-.165, .10)          # metros sobre el eje de la espada: del pomo a la cruz
MEDIO_PUNO = .043             # metros: la mitad de lo que ocupa una mano en el mango
GRUESO, PALMA_GRUESA, DEDO = .022, .012, .007       # metros: medio ancho del mango, y de los huesos a la piel en la palma y en los dedos
ADELANTE = .004               # metros: cuánto pasa el mango de los nudillos hacia los dedos
JUNTOS = .75                  # cuánto se corrige el abanico de los dedos
PULGAR = {"Left": Quaternion((.931, .034, .266, .247)).normalized(), "Right": Quaternion((.933, .031, -.262, -.244)).normalized()}
MANOS = {"muneca-izq": ("Left", M.AGARRE), "palma-der": ("Right", M.AGARRE_DER)}
RELAJADA, BUSCA = 20, 60      # grados: hasta dónde una muñeca doblada no molesta, y cuánto puede girar la mano alrededor del mango
FUERA, CRUZADA = .02, 25     # metros y grados desde los que `medir` avisa


def de_la_mano(ob, lado):
    """La mano en reposo, en sus propios ejes: (centro de los nudillos, del meñique al índice, hacia la palma, hacia los dedos)."""
    b, mano = ob.data.bones, ob.data.bones[lado + "Hand"].matrix_local.inverted()
    nudillos = [mano @ b[lado + d + "Proximal"].head_local for d in DEDOS]
    fila = (nudillos[0] - nudillos[-1]).normalized()
    largo = sum(((mano.to_3x3() @ b[lado + d + "Proximal"].matrix_local.to_3x3()).col[1] for d in DEDOS[:3]), Vector())
    largo = (largo - fila * largo.dot(fila)).normalized()
    palma = fila.cross(largo) * (-1 if lado == "Left" else 1)
    return sum(nudillos, Vector()) / len(nudillos), fila, palma, largo


def hueco(ob, lado):
    """Por dónde pasa el eje del mango cuando la palma lo toca, en los ejes de la mano: (centro, dirección del meñique al índice)."""
    nudillos, fila, palma, largo = de_la_mano(ob, lado)
    return nudillos + palma * (PALMA_GRUESA + GRUESO) + largo * ADELANTE, fila


def cerrar(ob, lado):
    """Cierra los dedos alrededor del mango: cada falange gira hasta tocarlo, de la base a la punta. Depende sólo de la mano y del mango."""
    b, pb = ob.data.bones, ob.pose.bones
    mano = b[lado + "Hand"].matrix_local.inverted()
    centro, fila = hueco(ob, lado)
    lejos = lambda p: ((p - centro) - fila * (p - centro).dot(fila)).length

    def tramo(m, largo):
        return min(lejos(m @ Vector((0, largo * t / 6, 0))) for t in range(1, 7))
    for dedo, falanges in [(d, FALANGES) for d in DEDOS] + [("Thumb", ("Proximal", "Distal"))]:
        base = lado + dedo + falanges[0]
        antes = b[base].parent
        padre = mano @ antes.matrix_local
        if dedo == "Thumb":
            pb[antes.name].rotation_quaternion = PULGAR[lado]
            padre = padre @ PULGAR[lado].to_matrix().to_4x4()
        for f in falanges:
            h = b[lado + dedo + f]
            reposo = h.parent.matrix_local.inverted() @ h.matrix_local
            junta = Quaternion()
            if f == "Proximal" and dedo != "Thumb":            # los dedos se juntan: no se abren en abanico sobre el mango
                m = (padre @ reposo).to_3x3()
                recto = m.col[1] - fila * m.col[1].dot(fila) * JUNTOS
                junta = (m.inverted() @ m.col[1]).rotation_difference(m.inverted() @ recto)
            for grados in range(-25, 101, 2):
                m = padre @ reposo @ junta.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(grados), 4, "X")
                if grados > -25 and tramo(m, h.length) < GRUESO * 1.12 + DEDO:
                    break
            q = junta @ Quaternion((1, 0, 0), math.radians(grados))
            pb[h.name].rotation_quaternion, pb[h.name].location = q, (0, 0, 0)
            padre = padre @ reposo @ q.to_matrix().to_4x4()
    bpy.context.view_layer.update()


def medir(ob, manija):
    """Cómo está puesta la mano ahora: (metros del hueco al eje del mango, grados que queda cruzada, metros a lo largo del mango)."""
    lado, _ = MANOS[manija]
    centro, tunel = hueco(ob, lado)
    en_arma = ob.pose.bones["Weapon"].matrix.inverted() @ ob.pose.bones[lado + "Hand"].matrix
    c, t = en_arma @ centro, en_arma.to_3x3() @ tunel
    return math.hypot(c.x, c.z), math.degrees(t.angle(Vector((0, 1, 0)))), c.y


def doblada(ob, lado):
    """Grados que la mano se aparta de la línea del antebrazo."""
    pb = ob.pose.bones
    return math.degrees((pb[lado + "Hand"].head - pb[lado + "LowerArm"].head).angle(pb[lado + "Hand"].matrix.to_3x3().col[1]))


def poner(ob, manija, mano):
    """Mueve la manija para que la mano quede en la matriz `mano`."""
    huesos = ob.data.bones
    pb = ob.pose.bones[manija]
    del_agarre = huesos[MANOS[manija][1]].matrix_local.inverted() @ huesos[manija].matrix_local
    pb.matrix = mano @ del_agarre
    pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def en_el_arma(ob, manija, grados, alto):
    """La mano empuñando, vista desde la espada: `grados` alrededor del mango y `alto` metros sobre él."""
    lado = MANOS[manija][0]
    centro, tunel = hueco(ob, lado)
    palma = de_la_mano(ob, lado)[2]
    de = Matrix((palma, tunel, palma.cross(tunel))).transposed()               # palma, mango y su perpendicular, en la mano
    giro = Matrix.Rotation(math.radians(grados), 3, "Y") @ de.transposed()
    return Matrix.Translation(Vector((0, alto, 0)) - giro @ centro) @ giro.to_4x4()


def como_esta(ob, manija):
    """(grados alrededor del mango, metros sobre él) de la mano que pide la manija, aunque no agarre bien."""
    lado, meta = MANOS[manija]
    en_arma = ob.pose.bones["Weapon"].matrix.inverted() @ ob.pose.bones[meta].matrix
    centro, tunel = hueco(ob, lado)
    recta = (en_arma.to_3x3() @ tunel).rotation_difference(Vector((0, 1, 0)))
    palma = recta @ (en_arma.to_3x3() @ de_la_mano(ob, lado)[2])
    return math.degrees(math.atan2(-palma.z, palma.x)), (en_arma @ centro).y


def cabe(ob, manija, alto):
    """La altura más cercana en que la mano entra en el mango; la izquierda va debajo de la derecha, sin pisarla."""
    alto = min(max(alto, MANGO[0] + MEDIO_PUNO), MANGO[1] - MEDIO_PUNO)
    if manija == "muneca-izq":
        alto = max(min(alto, como_esta(ob, "palma-der")[1] - 2 * MEDIO_PUNO), MANGO[0] + MEDIO_PUNO)
    return alto


def dejar(ob, manija, grados, alto):
    poner(ob, manija, ob.pose.bones["Weapon"].matrix @ en_el_arma(ob, manija, grados, alto))


def empunar(ob, manija):
    """Pone la mano en el mango, en la pose que está en pantalla. Conserva su altura y su giro; si la muñeca queda muy doblada, gira la mano
    alrededor del mango hasta relajarla. Devuelve (metros que se movió, grados que giró)."""
    lado, meta = MANOS[manija]
    cerrar(ob, lado)
    antes = ob.pose.bones[meta].matrix.copy()
    lejos, cruzada, _ = medir(ob, manija)
    giro, alto = como_esta(ob, manija)
    alto = cabe(ob, manija, alto)

    def cuesta(grados):
        dejar(ob, manija, giro + grados, alto)
        return max(0, doblada(ob, lado) - RELAJADA) + .25 * abs(grados)
    mejor = 0
    if not (lejos < .003 and cruzada < 3):                        # si ya agarra, repetirlo no la mueve
        mejor = min(range(-BUSCA, BUSCA + 1, 6), key=cuesta)
        mejor = min(range(mejor - 5, mejor + 6), key=cuesta)
    dejar(ob, manija, giro + mejor, alto)
    centro, ahora = hueco(ob, lado)[0], ob.pose.bones[meta].matrix
    return ((ahora @ centro) - (antes @ centro)).length, math.degrees(antes.to_quaternion().rotation_difference(ahora.to_quaternion()).angle)


def agarra(ob, manija):
    lejos, cruzada, _ = medir(ob, manija)
    return lejos < FUERA and cruzada < CRUZADA


def dedos_de(ob, manija):
    """Los huesos de la mano que `empunar` cambia y que no son manijas."""
    return [h.name for h in ob.data.bones[MANOS[manija][0] + "Hand"].children_recursive if h.name in M.del_juego(ob) and h.name != "Weapon"]
