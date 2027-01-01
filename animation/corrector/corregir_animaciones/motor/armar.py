"""Pone las manijas sobre el esqueleto del juego: huesos, restricciones y dibujo de cada una."""
import math

import bpy
from mathutils import Matrix, Vector

from . import curvas as K
from . import manijas as M
from . import poses as P

CADERA_HUMANA = .892         # metros: las formas están dibujadas para ese cuerpo


def construir(ob, union_arma=None):
    """Agrega las manijas a `ob`. `union_arma`: la pose de reposo de `Weapon` en los ejes de glTF, con la hoja hacia +Y; nada en un cuerpo sin espada."""
    M.usar(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ob.data.edit_bones
    nombres = M.armazon()
    for nombre in nombres:
        n, modelo = eb.new(nombre), eb[M.copia(nombre)]
        n.head, n.tail = modelo.head, modelo.tail
        n.matrix = modelo.matrix
        n.length, n.use_deform = max(modelo.length, .05), False
    for nombre in nombres:
        if M.cuelga(nombre):
            eb[nombre].parent = eb[M.cuelga(nombre)]
    hoja = M.DE_GLTF @ union_arma if union_arma else None
    if hoja:
        n = eb.new(M.PUNTA)
        n.head, n.tail = hoja @ Vector((0, M.LARGO_HOJA, 0)), hoja @ Vector((0, M.LARGO_HOJA + .03, 0))
        n.parent, n.use_deform = eb["Weapon"], False
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in ob.pose.bones:
        pb.rotation_mode = "QUATERNION"
    atar(ob)
    vestir(ob, hoja)
    poner_dobleces(ob, M.CODOS)
    if hoja:
        poner_munecas(ob)
        poner_retoques(ob)
        poner_manos(ob)
    else:
        poner_manos_libres(ob)
    poner_cuello(ob)
    poner_hombros(ob)
    poner_dobleces(ob, M.RODILLAS)


def poner_dobleces(ob, nombres):
    """Agrega las manijas de los codos o de las rodillas y las ata al brazo o a la pierna. Sirve también para un archivo que se armó sin ellas."""
    bpy.context.view_layer.objects.active = ob
    antes = ob.mode
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ob.data.edit_bones
    for nombre in nombres:
        n = eb.new(nombre)
        n.head = M.lugar_del_codo(nombre, *(eb[h].matrix for h in M.brazo_de(nombre)))
        n.tail = n.head + Vector((0, 0, .05))
        n.parent, n.use_deform = eb[M.cuelga(nombre)], False
    bpy.ops.object.mode_set(mode="OBJECT")
    p, lados = bola(.035)
    for nombre, (_, giro) in nombres.items():
        capas = ob.data.collections
        for capa in list(ob.data.bones[nombre].collections):
            capa.unassign(ob.data.bones[nombre])
        capas["Manijas"].assign(ob.data.bones[nombre])
        dibujar(ob, nombre, p, lados)
        pb = ob.pose.bones[nombre]
        pb.rotation_mode, pb.lock_rotation, pb.lock_rotation_w = "QUATERNION", (True, True, True), True
        r = next(r for r in ob.pose.bones[M.copia(nombre)].constraints if r.type == "IK")
        r.pole_target, r.pole_subtarget, r.pole_angle = ob, nombre, giro
    bpy.ops.object.mode_set(mode=antes)


def poner_munecas(ob):
    """Agrega las manijas de las muñecas. Sirve también para un archivo que se armó sin ellas."""
    bpy.context.view_layer.objects.active = ob
    antes = ob.mode
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ob.data.edit_bones
    mano = eb["mano-izq"].matrix.copy()
    for nombre, padre, lugar in (("muneca-izq", "mano-izq", mano @ Matrix.Translation(M.PALMA)), (M.AGARRE, "muneca-izq", mano)):
        n = eb.new(nombre)
        n.tail = (0, .05, 0)
        n.matrix, n.length = lugar, .05
        n.parent, n.use_deform = eb[padre], False
    bpy.ops.object.mode_set(mode="OBJECT")
    huesos, capas = ob.data.bones, ob.data.collections
    for nombre, capa in (("muneca-izq", "Manijas"), ("mano-der", "Manijas"), (M.AGARRE, "Esqueleto del juego")):
        for c in list(huesos[nombre].collections):
            c.unassign(huesos[nombre])
        capas[capa].assign(huesos[nombre])
        ob.pose.bones[nombre].rotation_mode = "QUATERNION"
    dibujar(ob, "muneca-izq", *aro(.085, "Y"))
    dibujar(ob, "mano-der", *aro(.085, "Y"))
    ob.pose.bones["mano-der"].lock_location = (True, True, True)
    ob.pose.bones["espada"].custom_shape_transform = ob.pose.bones["Weapon"]      # el dibujo va con la espada aunque gire la muñeca
    for hueso in ("LeftLowerArm", "LeftHand"):
        for r in ob.pose.bones[hueso].constraints:
            if r.name.startswith(M.MARCA):
                r.subtarget = M.AGARRE
    bpy.ops.object.mode_set(mode=antes)


def poner_retoques(ob):
    """Agrega las manijas Punta, Puño y Filo entre la espada y la mano derecha. Sirve también para un archivo que se armó sin ellas."""
    bpy.context.view_layer.objects.active = ob
    antes = ob.mode
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ob.data.edit_bones
    espada = eb["espada"].matrix.copy()
    for nombre, padre, alto in (("espada-punta", "espada", M.LARGO_HOJA), ("espada-puno", "espada", 0), (M.EJE, "espada", 0), ("espada-filo", M.EJE, 0)):
        n = eb.new(nombre)
        n.tail = (0, .05, 0)
        n.matrix, n.length = espada @ Matrix.Translation((0, alto, 0)), .05
        n.parent, n.use_deform = eb[padre], False
    eb["mano-der"].parent = eb["espada-filo"]
    bpy.ops.object.mode_set(mode="OBJECT")
    huesos, capas = ob.data.bones, ob.data.collections
    for nombre in (*M.DE_LA_ESPADA, M.EJE):
        for c in list(huesos[nombre].collections):
            c.unassign(huesos[nombre])
        capas["Esqueleto del juego" if nombre == M.EJE else "Manijas"].assign(huesos[nombre])
        ob.pose.bones[nombre].rotation_mode = "QUATERNION"
    dibujar(ob, "espada-punta", *bola(.05))
    dibujar(ob, "espada-puno", *bola(.05, (0, -M.LARGO_MANGO, 0)))
    dibujar(ob, "espada-filo", *aro(.1, "Y", (0, M.LARGO_HOJA / 2, 0)))
    for nombre in M.DE_LA_ESPADA:                 # el dibujo va pegado a la espada de verdad
        pb = ob.pose.bones[nombre]
        pb.custom_shape_transform = ob.pose.bones[M.PUNTA if nombre == "espada-punta" else "Weapon"]
        gira = nombre in M.SOLO_GIRAN
        pb.lock_location, pb.lock_rotation, pb.lock_rotation_w = (gira,) * 3, (True, not gira, True), not gira
    for tipo, meta, mas in (("COPY_LOCATION", "espada-puno", {}), ("DAMPED_TRACK", "espada-punta", {"track_axis": "TRACK_Y"})):
        r = ob.pose.bones[M.EJE].constraints.new(tipo)
        r.name, r.target, r.subtarget = "retoque " + meta, ob, meta
        for k, v in mas.items():
            setattr(r, k, v)
    bpy.ops.object.mode_set(mode=antes)


def poner_manos(ob):
    """Agrega la manija de la mano derecha, que se mueve sin la espada, y el rumbo. Sirve también para un archivo que se armó sin ellos."""
    bpy.context.view_layer.objects.active = ob
    antes = ob.mode
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ob.data.edit_bones
    mano = eb["mano-der"].matrix.copy()
    for nombre, padre, lugar in (("palma-der", "mano-der", mano @ Matrix.Translation(M.PALMA_DER)), (M.AGARRE_DER, "palma-der", mano),
                                 (M.ARMA, "mano-der", eb["Weapon"].matrix.copy()), (M.RUMBO, None, eb["Root"].matrix.copy())):
        n = eb.new(nombre)
        n.tail = (0, .05, 0)
        n.matrix, n.length = lugar, .05
        n.parent, n.use_deform = eb[padre] if padre else None, False
    bpy.ops.object.mode_set(mode="OBJECT")
    huesos, capas = ob.data.bones, ob.data.collections
    for nombre in ("palma-der", M.AGARRE_DER, M.ARMA, M.RUMBO):
        for c in list(huesos[nombre].collections):
            c.unassign(huesos[nombre])
        capas["Manijas" if nombre in M.VISIBLES else "Esqueleto del juego"].assign(huesos[nombre])
        ob.pose.bones[nombre].rotation_mode = "QUATERNION"
    dibujar(ob, "palma-der", *aro(.085, "Y"))
    ob.pose.bones["mano-der"].color.palette = M.VISIBLES["mano-der"][3]
    for hueso in ("RightLowerArm", "RightHand"):
        for r in ob.pose.bones[hueso].constraints:
            if r.name.startswith(M.MARCA):
                r.subtarget = M.AGARRE_DER
    seguir(ob, "Weapon", "COPY_TRANSFORMS", M.ARMA)
    bpy.ops.object.mode_set(mode=antes)


def poner_manos_libres(ob):
    """En un cuerpo sin espada: cada mano con su manija, el rumbo, y el punto que sigue la vista."""
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ob.data.edit_bones
    alto = Matrix.Translation((0, 0, eb["Hips"].head.z))
    izq, der = eb["mano-izq"].matrix.copy(), eb["mano-der"].matrix.copy()
    for nombre, padre, lugar in (("muneca-izq", "mano-izq", izq), (M.AGARRE, "muneca-izq", izq), ("palma-der", "mano-der", der), (M.AGARRE_DER, "palma-der", der),
                                 (M.RUMBO, None, eb["Root"].matrix.copy()), (M.MIRA, None, alto)):
        n = eb.new(nombre)
        n.tail = (0, .05, 0)
        n.matrix, n.length = lugar, .05
        n.parent, n.use_deform = eb[padre] if padre else None, False
    bpy.ops.object.mode_set(mode="OBJECT")
    huesos, capas = ob.data.bones, ob.data.collections
    for nombre in ("muneca-izq", M.AGARRE, "palma-der", M.AGARRE_DER, M.RUMBO, M.MIRA):
        capas["Manijas" if nombre in M.VISIBLES else "Esqueleto del juego"].assign(huesos[nombre])
        ob.pose.bones[nombre].rotation_mode = "QUATERNION"
    for nombre in ("muneca-izq", "palma-der"):
        dibujar(ob, nombre, *aro(.075, "Y"))
    for lado, meta in (("Left", M.AGARRE), ("Right", M.AGARRE_DER)):
        for hueso in (lado + "LowerArm", lado + "Hand"):
            for r in ob.pose.bones[hueso].constraints:
                if r.name.startswith(M.MARCA):
                    r.subtarget = meta
    for de in ("Root", M.RUMBO):                      # avanza uno u otro: `Root` en el original, el rumbo en una corrección
        r = ob.pose.bones[M.MIRA].constraints.new("COPY_LOCATION")
        r.name, r.target, r.subtarget, r.use_offset = "sigue a " + de, ob, de, True


def medir_dobleces(ob, acciones):
    """Hacia dónde doblan los codos y las rodillas de este cuerpo, medido en sus clips. Devuelve {manija: (giro, cuánto varía en grados)}."""
    fuera = {}
    suma = {n: [] for n in M.DOBLECES}
    for accion in acciones:
        K.asignar(ob, accion)
        G = P.muestrear(ob, {h for n in suma for h in M.brazo_de(n)}, range(0, K.largo(accion) + 1, 2))
        for n in suma:
            for a, b, c in zip(*(G[h] for h in M.brazo_de(n))):
                eje = (c.translation - a.translation).normalized()
                v = b.translation - a.translation
                v = a.to_3x3().inverted() @ (v - eje * v.dot(eje))
                suma[n].append((v.x, v.z))
    for n, v in suma.items():
        total = Vector(map(sum, zip(*v)))
        giro = math.atan2(total.y, total.x)
        fuera[n] = giro, max((abs(math.degrees(total.angle(Vector(x)))) for x in v if Vector(x).length > .03), default=0)
    return fuera


def poner_cuello(ob):
    """Agrega la manija del cuello, que se lleva la cabeza. Sirve también para un archivo que se armó sin ella."""
    bpy.context.view_layer.objects.active = ob
    antes = ob.mode
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ob.data.edit_bones
    n = eb.new("cuello")
    n.head = eb["Neck"].head
    n.tail = n.head + Vector((0, .05, 0))                # sin girar en reposo: lo que gira la manija es lo que gira el cuello
    n.roll, n.use_deform = 0, False
    eb["cabeza"].parent = n
    alto = (eb["Head"].head - eb["Neck"].head).z
    bpy.ops.object.mode_set(mode="OBJECT")
    hueso = ob.data.bones["cuello"]
    for c in list(hueso.collections):
        c.unassign(hueso)
    ob.data.collections["Manijas"].assign(hueso)
    pb = ob.pose.bones["cuello"]
    pb.rotation_mode, pb.lock_location = "QUATERNION", (True, True, True)
    dibujar(ob, "cuello", *aro(.11, "Z", (0, 0, alto / 2)))
    r = pb.constraints.new("COPY_LOCATION")
    r.name, r.target, r.subtarget, r.head_tail = "lugar", ob, "Chest", 1.0
    r = ob.pose.bones["cuello-a"].constraints.new("COPY_ROTATION")
    r.name, r.target, r.subtarget, r.mix_mode = "gira con el cuello", ob, "cuello", "BEFORE"
    r.target_space = r.owner_space = "POSE"
    bpy.ops.object.mode_set(mode=antes)


def poner_hombros(ob):
    """Agrega las manijas de los hombros, y el relleno del hombro sigue al brazo como en el juego. Sirve también para un archivo que se armó sin ellas."""
    bpy.context.view_layer.objects.active = ob
    antes = ob.mode
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ob.data.edit_bones
    for nombre, lado in M.HOMBROS.items():
        n = eb.new(nombre)
        n.head = eb[lado + "UpperArm"].head
        n.tail = n.head + Vector((0, 0, .05))
        n.parent, n.use_deform = eb[M.cuelga(nombre)], False
    bpy.ops.object.mode_set(mode="OBJECT")
    for nombre, lado in M.HOMBROS.items():
        hueso = ob.data.bones[nombre]
        for c in list(hueso.collections):
            c.unassign(hueso)
        ob.data.collections["Manijas"].assign(hueso)
        dibujar(ob, nombre, *bola(.055))
        pb = ob.pose.bones[nombre]
        pb.rotation_mode, pb.lock_rotation, pb.lock_rotation_w = "QUATERNION", (True, True, True), True
        seguir(ob, lado + "Shoulder", "DAMPED_TRACK", nombre, track_axis="TRACK_Y")
        for de, cuanto in (("Root", 1), (lado + "UpperArm", .5)) if M.con_arma(ob) else ():              # `Root` no gira: primero suelta el giro del clip, después toma la mitad del brazo
            seguir(ob, lado + "ShoulderHalf", "COPY_ROTATION", de, influence=cuanto, target_space="LOCAL", owner_space="LOCAL")
    bpy.ops.object.mode_set(mode=antes)


def seguir(ob, hueso, tipo, manija, **mas):
    r = ob.pose.bones[hueso].constraints.new(tipo)
    r.name = f"{M.MARCA} {manija}"
    r.target, r.subtarget = ob, manija
    for k, v in mas.items():
        setattr(r, k, v)


def atar(ob):
    seguir(ob, "Hips", "COPY_TRANSFORMS", "cadera")
    for hueso, par in (("Spine", "columna"), ("Neck", "cuello")):
        seguir(ob, hueso, "COPY_ROTATION", par + "-a")
        seguir(ob, hueso, "COPY_ROTATION", par + "-b", influence=.5)
    seguir(ob, "Chest", "COPY_ROTATION", "pecho")
    seguir(ob, "Head", "COPY_ROTATION", "cabeza")
    for hueso, meta in (("RightLowerArm", "mano-der"), ("LeftLowerArm", "mano-izq"), ("LeftLowerLeg", "pie-izq"), ("RightLowerLeg", "pie-der")):
        seguir(ob, hueso, "IK", meta, chain_count=2, use_stretch=False)
    for hueso, meta in (("RightHand", "mano-der"), ("LeftHand", "mano-izq"), ("LeftFoot", "pie-izq"), ("RightFoot", "pie-der")):
        seguir(ob, hueso, "COPY_ROTATION", meta)
    r = ob.pose.bones["cabeza"].constraints.new("COPY_LOCATION")       # la manija de la cabeza sólo gira: va donde vaya el pecho
    r.name, r.target, r.subtarget, r.head_tail = "lugar", ob, "Chest", 1.0


def aro(radio, eje, centro=(0, 0, 0), n=32):
    a, b = [Vector((0, 1, 0)), Vector((0, 0, 1))] if eje == "X" else [Vector((1, 0, 0)), Vector((0, 0, 1))] if eje == "Y" else [Vector((1, 0, 0)), Vector((0, 1, 0))]
    p = [Vector(centro) + (a * math.cos(2 * math.pi * i / n) + b * math.sin(2 * math.pi * i / n)) * radio for i in range(n)]
    return p, [(i, (i + 1) % n) for i in range(n)]


def bola(radio, centro=(0, 0, 0)):
    p, lados = [], []
    for eje in "XYZ":
        q, l = aro(radio, eje, centro, 16)
        lados += [(a + len(p), b + len(p)) for a, b in l]
        p += q
    return p, lados


def caja(desde, hasta):
    p = [Vector((x, y, z)) for x in (desde[0], hasta[0]) for y in (desde[1], hasta[1]) for z in (desde[2], hasta[2])]
    return p, [(a, b) for a in range(8) for b in range(a + 1, 8) if bin(a ^ b).count("1") == 1]


def dibujar(ob, nombre, puntos, lados):
    """Le da forma y color a una manija. `puntos`: en los ejes de su hueso."""
    _, _, titulo, color = M.VISIBLES[nombre]
    malla = bpy.data.meshes.new("manija " + titulo)
    malla.from_pydata(puntos, lados, [])
    forma = bpy.data.objects.new(malla.name, malla)
    forma.use_fake_user = True
    pb = ob.pose.bones[nombre]
    pb.custom_shape, pb.use_custom_shape_bone_size, pb.custom_shape_wire_width = forma, False, 3.0
    pb.color.palette = color
    pb.lock_scale = (True, True, True)


def vestir(ob, hoja):
    """La forma de cada manija, dibujada donde está el cuerpo en reposo."""
    huesos = ob.data.bones
    e = 1 if hoja else huesos["Hips"].head_local.z / CADERA_HUMANA
    formas = {"cadera": aro(.30 * e, "Z"), "pecho": aro(.27 * e, "Z", (0, 0, .12 * e)), "cabeza": aro(.17, "Y", (0, -.17, .24))}
    for lado in ("izq", "der"):
        c = huesos["pie-" + lado].head_local
        formas["pie-" + lado] = caja((-.07 * e, -.22 * e, -c.z), (.07 * e, .09 * e, .05 * e - c.z))
    visibles = ob.data.collections.new("Manijas")
    cuerpo = ob.data.collections.new("Esqueleto del juego")
    for b in huesos:
        (visibles if b.name in M.VISIBLES else cuerpo).assign(b)
    cuerpo.is_visible = False
    for nombre in [n for n in M.PRIMERAS if n in M.VISIBLES]:
        reposo = huesos[nombre].matrix_local
        if nombre == "espada":
            puntos, lados = caja((-.05, -.17, -.035), (.05, M.LARGO_HOJA + .04, .035))
            puntos = [hoja @ p for p in puntos]
        else:
            puntos, lados = formas[nombre]
            puntos = [reposo.translation + p for p in puntos]
        dibujar(ob, nombre, [reposo.inverted() @ p for p in puntos], lados)
        if nombre in M.SOLO_GIRAN:
            ob.pose.bones[nombre].lock_location = (True, True, True)
    ob.show_in_front = True
