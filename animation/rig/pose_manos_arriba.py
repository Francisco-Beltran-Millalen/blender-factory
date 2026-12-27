"""Pone al goblin con las manos arriba (la espada alzada del golpe de arriba) para ver la deformación en Blender.

Con el .blend abierto: pestaña Scripting, abrir este archivo, botón ▶. Correrlo otra vez deja todo como estaba.

Qué hace al ponerla
- `GoblinRig` deja de seguir al rig de control (`seguir_rig_de_control` = 0) y toma la acción `pose-manos-arriba`,
  un solo cuadro con la pose del último cuadro de `2h-up-ready` (generador/espada_2h.py, 17-dic).
- El modificador Armature de `Goblin` se muestra también en modo edición y sobre la caja (on cage): así se editan
  los vértices viendo la malla deformada.
Al sacarla vuelve a poner la acción, `seguir_rig_de_control` y el modificador como estaban, y borra la acción.
"""
import bpy

RIG = "GoblinRig"
MALLA = "Goblin"
ACCION = "pose-manos-arriba"
GUARDADO = "pose_manos_arriba_antes"

POSE = {
    "Root": {"location": (0.0, 0.0, 0.0), "rotation_quaternion": (1.0, 0.0, 0.0, 0.0)},
    "Hips": {"rotation_quaternion": (0.94891, 0.03841, -0.30892, 0.05166), "location": (0.00056, -0.1057, 0.00434)},
    "Spine": {"rotation_quaternion": (0.9924, 0.07953, 0.06167, -0.07081)},
    "Chest": {"rotation_quaternion": (0.99532, 0.08205, 0.00331, 0.051)},
    "Neck": {"rotation_quaternion": (0.95222, 0.05419, 0.25914, -0.15228)},
    "Head": {"rotation_quaternion": (0.97744, -0.20622, -0.04557, -0.00095)},
    "LeftEar1": {"rotation_quaternion": (1.0, 0.0, 0.0, 0.0)},
    "LeftEar2": {"rotation_quaternion": (1.0, 0.0, 0.0, 0.0)},
    "RightEar1": {"rotation_quaternion": (1.0, 0.0, 0.0, 0.0)},
    "RightEar2": {"rotation_quaternion": (1.0, 0.0, 0.0, 0.0)},
    "LeftShoulder": {"rotation_quaternion": (0.92468, 0.09946, 0.13638, -0.3413)},
    "LeftUpperArm": {"rotation_quaternion": (0.50693, 0.83662, -0.13472, 0.15793)},
    "LeftLowerArm": {"rotation_quaternion": (0.6602, 0.75086, -0.01619, -0.00897)},
    "LeftHand": {"rotation_quaternion": (0.7184, -0.63572, -0.23715, -0.15338)},
    "RightShoulder": {"rotation_quaternion": (0.96858, 0.02377, -0.22604, 0.10092)},
    "RightUpperArm": {"rotation_quaternion": (0.24966, 0.96221, 0.01497, 0.10769)},
    "RightLowerArm": {"rotation_quaternion": (0.63583, 0.7716, 0.01647, 0.00845)},
    "RightHand": {"rotation_quaternion": (0.64166, -0.74183, 0.13879, 0.13672)},
    "LeftUpperLeg": {"rotation_quaternion": (0.8642, 0.31877, -0.3316, 0.20391)},
    "LeftLowerLeg": {"rotation_quaternion": (0.92958, -0.36773, 0.00728, -0.02437)},
    "LeftFoot": {"rotation_quaternion": (0.97683, -0.12209, -0.05509, -0.16693)},
    "LeftToes": {"rotation_quaternion": (0.98853, 0.14645, 0.03119, 0.0198)},
    "RightUpperLeg": {"rotation_quaternion": (0.95374, 0.09614, -0.023, -0.28392)},
    "RightLowerLeg": {"rotation_quaternion": (0.95786, -0.2863, -0.00554, 0.02242)},
    "RightFoot": {"rotation_quaternion": (0.94567, 0.09982, 0.13032, 0.28065)},
    "RightToes": {"rotation_quaternion": (0.98431, 0.17256, -0.03172, -0.01889)},
}


def modificador(malla):
    return next(m for m in malla.modifiers if m.type == "ARMATURE")


def poner(rig, malla):
    ad = rig.animation_data_create()
    mod = modificador(malla)
    rig[GUARDADO] = {
        "accion": ad.action.name if ad.action else "",
        "seguir": float(rig.get("seguir_rig_de_control", 1.0)),
        "editar": mod.show_in_editmode,
        "caja": mod.show_on_cage,
    }
    vieja = bpy.data.actions.get(ACCION)
    if vieja:
        bpy.data.actions.remove(vieja)
    ad.action = bpy.data.actions.new(ACCION)
    cuadro = bpy.context.scene.frame_current
    for hueso, props in POSE.items():
        pb = rig.pose.bones.get(hueso)
        if pb is None:
            continue
        pb.rotation_mode = "QUATERNION"
        for prop, valor in props.items():
            setattr(pb, prop, valor)
            pb.keyframe_insert(prop, frame=cuadro)
    rig["seguir_rig_de_control"] = 0.0
    mod.show_in_editmode = True
    mod.show_on_cage = True
    print("pose con las manos arriba puesta; correr otra vez para sacarla")


def sacar(rig, malla):
    antes = dict(rig[GUARDADO])
    ad = rig.animation_data
    ad.action = bpy.data.actions.get(antes["accion"]) if antes["accion"] else None
    nuestra = bpy.data.actions.get(ACCION)
    if nuestra:
        bpy.data.actions.remove(nuestra)
    rig["seguir_rig_de_control"] = antes["seguir"]
    mod = modificador(malla)
    mod.show_in_editmode = bool(antes["editar"])
    mod.show_on_cage = bool(antes["caja"])
    del rig[GUARDADO]
    print("pose con las manos arriba sacada; todo como estaba")


def main():
    rig = bpy.data.objects[RIG]
    malla = bpy.data.objects[MALLA]
    if GUARDADO in rig:
        sacar(rig, malla)
    else:
        poner(rig, malla)
    rig.update_tag()
    bpy.context.view_layer.update()


main()
