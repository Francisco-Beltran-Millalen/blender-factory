"""Arma un `.blend` para mirar un movimiento de `mover.py` o `golpe_arriba.py`, junto al clip actual si lo hay. No toca
el archivo del goblin: parte de una copia.

    blender -b personajes/goblin/goblin_v14.blend --python simulacion/mostrar.py -- simulacion/work/recoger.json salida.blend

Si el juego ya tiene un clip con ese nombre queda a la izquierda, con el letrero ACTUAL. El nuevo es `<clip>-myo`.
"""
import json
import os
import sys

import bpy
from mathutils import Matrix, Vector

SEPARACION = 0.75
GLB = "personajes/goblin/export/goblin.glb"
ESPADA = "Espada2H"
AYUDAS = ("ShoulderHalf", "ArmpitFix", "HipFix", "HipProbe", "ArmUpRef")


def traer_glb():
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(GLB))
    return [o for o in bpy.data.objects if o not in antes]


def escribir(rig, cuadros, nombre):
    """Una clave por cuadro en los huesos que trae el `.json`; los de ayuda los siguen por sus propias reglas."""
    accion = bpy.data.actions.new(nombre)
    accion.use_fake_user = True
    rig.animation_data_create().action = accion
    orden = [b.name for b in rig.data.bones if b.name in cuadros[0]["giros"]]
    reposo = {n: rig.data.bones[n].matrix_local for n in orden}
    previo = {}
    for f, c in enumerate(cuadros):
        mundo = {}
        for n in orden:
            hueso, padre = rig.data.bones[n], rig.data.bones[n].parent
            giro = (Matrix(c["giros"][n]) @ reposo[n].to_3x3()).to_4x4()
            base = reposo[n].copy()
            if padre and padre.name in mundo:
                base = mundo[padre.name] @ padre.matrix_local.inverted() @ reposo[n]
            giro.translation = Vector(c["cadera"]) if n == "Hips" else base.translation
            mundo[n] = giro
            local = base.inverted() @ giro
            pb = rig.pose.bones[n]
            pb.rotation_mode = "QUATERNION"
            q = local.to_quaternion()
            if n in previo and q.dot(previo[n]) < 0:
                q.negate()
            previo[n] = q
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if n == "Hips":
                pb.location = local.translation
                pb.keyframe_insert("location", frame=f)
    return accion


def main():
    origen, salida = sys.argv[-2:]
    datos = json.load(open(origen, encoding="utf-8"))
    escena = bpy.context.scene
    escena.render.fps, escena.render.fps_base = 60, 1.0
    escena.frame_start, escena.frame_end = 0, len(datos["cuadros"]) - 1
    for o in bpy.context.view_layer.objects:
        o.hide_set(True)
        o.hide_render = True

    # el actual, tal como sale del glb
    piezas = traer_glb()
    actual = next(o for o in piezas if o.type == "ARMATURE")
    accion = next((a for a in bpy.data.actions if a.name == datos["clip"] or a.name.startswith(datos["clip"] + "_")), None)
    for pista in list(actual.animation_data.nla_tracks):
        actual.animation_data.nla_tracks.remove(pista)
    if accion:
        actual.animation_data.action = accion
        actual.animation_data.action_slot = accion.slots[0]
    # el nuevo, sobre el esqueleto de trabajo del goblin, que corrige hombros y caderas solo
    rig, malla = bpy.data.objects["GoblinRig"], bpy.data.objects["Goblin"]
    if "seguir_rig_de_control" in rig:
        rig["seguir_rig_de_control"] = 0.0
    for pista in rig.animation_data.nla_tracks:
        pista.mute = True
    for b in rig.pose.bones:
        if not b.name.startswith(tuple(l + a for l in ("Left", "Right") for a in AYUDAS)):
            b.matrix_basis = Matrix()
    nueva = escribir(rig, datos["cuadros"], datos["clip"] + "-myo")
    arma = datos.get("arma", ESPADA)
    espada = next(o for o in piezas if o.name.split(".")[0] == ESPADA)
    copia = espada.copy()
    escena.collection.objects.link(copia)
    copia.parent, copia.parent_type, copia.parent_bone = rig, espada.parent_type, espada.parent_bone
    copia.matrix_parent_inverse, copia.matrix_basis = espada.matrix_parent_inverse.copy(), espada.matrix_basis.copy()
    # lo que cuelga de un hueso se mide desde su punta, y Blender alarga los huesos al traer un glb
    hueso = espada.parent_bone
    copia.matrix_parent_inverse.translation.y += actual.data.bones[hueso].length - rig.data.bones[hueso].length
    copia.name = ESPADA + "-myo"

    sobra = ("Espada1H", "Escudo", "Arco", "Icosphere")
    for o in piezas:
        o.hide_set(accion is None or o.name.split(".")[0] in sobra)
        o.hide_render = accion is None or o.name.split(".")[0] in sobra
    for o in (rig, malla, copia):
        o.hide_set(o == copia and arma is None)
        o.hide_render = o == copia and arma is None
    if accion:
        actual.location.x -= SEPARACION
        rig.location.x += SEPARACION
    for objeto in datos.get("objetos", []):
        bpy.ops.mesh.primitive_cube_add(size=objeto["tamano"])
        cosa = bpy.context.object
        cosa.name = "Objeto"
        toma = round(objeto["desde"] * 60)
        corre = Vector((rig.location.x, 0, 0))
        falta = Vector(objeto["lugar"]) - Vector(datos["cuadros"][toma]["manos"][objeto["lado"]])
        giro0 = Matrix(datos["cuadros"][toma]["giros"][objeto["lado"] + "Hand"])
        for f, c in enumerate(datos["cuadros"]):
            giro = Matrix(c["giros"][objeto["lado"] + "Hand"]) @ giro0.inverted() if f >= toma else Matrix.Identity(3)
            cosa.location = corre + (Vector(c["manos"][objeto["lado"]]) + giro @ falta if f >= toma
                                     else Vector(objeto["lugar"]))
            cosa.rotation_euler = giro.to_euler("XYZ", cosa.rotation_euler)
            cosa.keyframe_insert("location", frame=f)
            cosa.keyframe_insert("rotation_euler", frame=f)
    for r, texto in ((actual, "ACTUAL"), (rig, "NUEVO")) if accion else ():
        r.hide_set(True)
        t = bpy.data.objects.new(texto, bpy.data.curves.new(texto, "FONT"))
        t.data.body, t.data.size, t.data.align_x = texto, 0.16, "CENTER"
        t.location, t.rotation_euler = (r.location.x, 0.0, 1.75), (1.5708, 0, -0.64)
        escena.collection.objects.link(t)
    rig.hide_set(True)
    bpy.ops.mesh.primitive_plane_add(size=5, location=(0, 0, 0))
    bpy.context.object.name = "Suelo"

    camara = bpy.data.objects.new("Camara", bpy.data.cameras.new("Camara"))
    escena.collection.objects.link(camara)
    hacia = Vector((-0.75, -1.0, 0.22)).normalized()
    caderas = [Vector(c["cadera"]) for c in datos["cuadros"]]
    camino = Vector((0, (min(c.y for c in caderas) + max(c.y for c in caderas)) / 2, 0.62))
    camara.location = camino + hacia * 6.0
    camara.rotation_euler = (-hacia).to_track_quat("-Z", "Y").to_euler()
    camara.data.lens = 58 if accion else 55
    escena.camera = camara
    for pantalla in bpy.data.screens:
        for area in pantalla.areas:
            if area.type == "VIEW_3D":
                for e in area.spaces:
                    if e.type == "VIEW_3D":
                        e.region_3d.view_perspective = "CAMERA"
                        e.overlay.show_relationship_lines = False
    escena.render.resolution_x, escena.render.resolution_y = 1280, 720
    escena.sync_mode = "FRAME_DROP"
    escena.frame_set(0)
    print("MOSTRAR", accion and accion.name, "|", nueva.name, nueva.frame_range[:])
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(salida), copy=False)


main()
