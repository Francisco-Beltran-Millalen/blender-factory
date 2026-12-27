"""El goblin como cuerpo para el motor de golpes: el mismo que recibe combat-godot, con las manos cerradas sobre el mango.

    python3 espada/cuerpo_goblin.py        arma `espada/work/goblin_lucha.blend` con `rig/vestir.py`

El goblin no tiene huesos de dedos: la mano ya viene hecha puño. El mango corre por el eje z del hueso de la mano (`rig/puno.py`).
"""
import json
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
JUEGO = os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot"))
ARCHIVO = os.path.join(AQUI, "work", "goblin_lucha.blend")
ARMA = .80                                   # la espada larga, a su tamaño
PUNTO = (.0038, .0518, 0.0)                  # por dónde pasa el mango, en los ejes de la mano izquierda


def armar():
    with open(os.path.join(JUEGO, "tools", "cuerpo", "cuerpos_modelo.json"), encoding="utf-8") as fh:
        ficha = json.load(fh)["goblin"]
    datos = os.path.join(AQUI, "work", "goblin_lucha.json")
    with open(datos, "w", encoding="utf-8") as fh:
        json.dump(ficha, fh)
    subprocess.run(["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", os.path.join(AQUI, "..", "rig", "vestir.py"),
                    "--", datos, ARCHIVO], check=True)


def preparar():
    """(rig, cuerpo) listos para `una_mano.resolver`. Corre dentro de Blender, con `ARCHIVO` abierto."""
    import bpy
    import numpy as np
    import animador as N
    from animador import norm

    class Goblin(N.Humano):
        def __init__(self, rig):
            h = [b for b in rig.data.bones if "Probe" not in b.name and "UpRef" not in b.name]
            self.orden = [b.name for b in h]
            self.P = {b.name: np.array(b.head_local) for b in h}
            self.padre = {b.name: b.parent.name if b.parent else None for b in h}
            self.base = {b.name: np.array(b.matrix_local.to_3x3()) for b in h}
            P = self.P
            self.largo = {l + m: [np.linalg.norm(P[l + b] - P[l + a]) for a, b in zip(t, t[1:])] for l in N.LADOS for m, t in
                          (("brazo", ("UpperArm", "LowerArm", "Hand")), ("pierna", ("UpperLeg", "LowerLeg", "Foot")))}
            self.dedos, self.agarre, self.ejes_mano = {}, {}, {}
            for l, s in (("Left", 1), ("Right", -1)):
                B = self.base[l + "Hand"]
                d, f = B[:, 2], B[:, 1]
                self.ejes_mano[l] = (f, d, np.cross(d, f) * s)
                self.agarre[l] = dict(d=d, f=f, M=np.array([d, f, np.cross(d, f)]).T, punto=B @ (np.array(PUNTO) * [s, 1, 1]))
            self.medidas = (.66 / .892, sum(self.largo["Rightbrazo"]) / .479)
            self.talla, self.arma, self.hoja = .78, ARMA, .97 * ARMA

    rig = bpy.data.objects["GoblinRig"]
    rig.data.pose_position = "POSE"
    c = Goblin(rig)
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(JUEGO, "assets", "weapons", "longsword.glb"))
    espada = next(o for o in bpy.data.objects if o not in antes and o.type == "MESH")
    malla = espada.data.copy()
    mundo = np.array(espada.matrix_world)
    for o in [o for o in bpy.data.objects if o not in antes]:
        bpy.data.objects.remove(o)
    # el importador pasa a z arriba; en el hueso la hoja corre por y, como en el juego
    V = np.array([v.co for v in malla.vertices]) @ mundo[:3, :3].T
    V = np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1)
    guarda = V[np.argmax(np.hypot(V[:, 0], V[:, 2]))] * [1, 0, 1]
    g, y = norm(guarda), np.array([0, 1., 0])
    A = c.agarre["Right"]
    B = np.array([A["f"], A["d"], np.cross(A["f"], A["d"])]).T @ np.array([g, y, np.cross(g, y)])
    bpy.context.view_layer.objects.active = rig
    rig.hide_set(False)
    bpy.ops.object.mode_set(mode="EDIT")
    b = rig.data.edit_bones.new("Weapon")
    b.head = (c.P["RightHand"] + A["punto"]).tolist()
    b.tail = (c.P["RightHand"] + A["punto"] + A["d"] * .15).tolist()
    b.align_roll(B[:, 2].tolist())
    b.parent = rig.data.edit_bones["RightHand"]
    bpy.ops.object.mode_set(mode="OBJECT")
    b = rig.data.bones["Weapon"]
    c.P["Weapon"], c.base["Weapon"], c.padre["Weapon"] = np.array(b.head_local), np.array(b.matrix_local.to_3x3()), "RightHand"
    c.orden.append("Weapon")
    assert np.abs(c.base["Weapon"] - B).max() < 1e-3, "el hueso de la espada quedó girado"
    for v, p in zip(malla.vertices, V @ B.T + c.P["Weapon"]):      # a tamaño entero: la achica la escala del hueso
        v.co = p
    o = bpy.data.objects.new("sword", malla)
    bpy.context.scene.collection.objects.link(o)
    o.vertex_groups.new(name="Weapon").add(range(len(malla.vertices)), 1.0, "REPLACE")
    o.modifiers.new("Armature", "ARMATURE").object = rig
    o.parent = rig
    return rig, c


if __name__ == "__main__":
    armar()
