"""Resuelve las fichas de `heroica.py` y las deja en `espada/work/heroica/`. «2/4» en lugar de fichas resuelve el segundo de cuatro grupos.

    blender -b personajes/humano/humano.blend --python-exit-code 1 --python espada/serie_heroica.py -- [ficha…]
    blender -b espada/work/goblin_lucha.blend --python-exit-code 1 --python espada/serie_heroica.py -- =sora [ficha…]
"""
import importlib
import os
import sys

import bpy
import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import animador as N  # noqa: E402
import serie  # noqa: E402
import una_mano as U  # noqa: E402



def otra_arma(rig, c, nombre, hoja):
    """Cambia la espada por un arma de `combat-godot/tools/blender/weapons.py`, que viene en los ejes del hueso `Weapon`."""
    sys.path.insert(0, os.path.join(AQUI, "..", "..", "..", "combat-godot", "tools", "blender"))
    import weapons
    from mathutils import Matrix
    vieja, nueva = bpy.data.objects["sword-2h"], getattr(weapons, nombre)()
    for m in nueva.data.materials:
        m.diffuse_color = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value
    nueva.data.transform(rig.matrix_world @ rig.data.bones["Weapon"].matrix_local)
    nueva.vertex_groups.new(name="Weapon").add(range(len(nueva.data.vertices)), 1, "REPLACE")
    bpy.data.objects.remove(vieja)
    nueva.name, nueva.parent = "sword-2h", rig
    nueva.matrix_parent_inverse = Matrix()
    nueva.modifiers.new("Armature", "ARMATURE").object = rig
    c.hoja = hoja
    c.arma_montada = nueva


def main():
    quiere = sys.argv[sys.argv.index("--") + 1:]
    modulo = quiere.pop(0)[1:] if quiere and quiere[0].startswith("=") else "heroica"
    fichas = importlib.import_module(modulo)
    FICHAS, SALIDA = fichas.FICHAS, os.path.join(AQUI, "work", modulo)
    nombre = "todo"
    if quiere and quiere[0][0].isdigit():
        k, n = (int(x) for x in quiere[0].split("/"))
        quiere = sorted(FICHAS, key=lambda x: -FICHAS[x]["dura"])[k - 1::n]
        nombre = "grupo%d" % k
    elif quiere:
        nombre = quiere[0]
    if getattr(fichas, "CUERPO", "") == "goblin":
        import cuerpo_goblin
        rig, c = cuerpo_goblin.preparar()
    else:
        rig, c = serie.preparar()
        if hasattr(fichas, "ARMA"):
            otra_arma(rig, c, fichas.ARMA, getattr(fichas, "HOJA", .85))
        if hasattr(fichas, "montaje"):
            print("MONTAJE", *fichas.montaje(c))
    os.makedirs(SALIDA, exist_ok=True)
    pistas = {}
    for n in quiere or FICHAS:
        f = FICHAS[n]
        cuadros = getattr(fichas, "resolver", U.resolver)(c, f)
        print("\n=== ", n)
        getattr(fichas, "revisar", U.revisar)(c, cuadros, f)
        cuadros = serie.cortar(cuadros, f)
        quieta = np.array([1, 1, 0]) * cuadros[0]["Q"]["Hips"]
        for q in cuadros:
            q["Q"]["Hips"] = q["Q"]["Hips"] - (quieta if "ciclo" in f else 0)
        pistas[n] = (getattr(fichas, "escribir", U.escribir)(rig, c, cuadros, n), len(cuadros) - 1)
        rig.animation_data.action = None
    for n, (accion, largo) in pistas.items():
        pista = rig.animation_data.nla_tracks.new()
        pista.name = n
        tira = pista.strips.new(n, 0, accion)
        tira.action_slot = accion.slots[0]
        pista.mute = True
    e = bpy.context.scene
    e.render.fps, e.frame_start, e.frame_end = N.FPS, 0, max(l for _, l in pistas.values())
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SALIDA, nombre + ".blend"), copy=True)
    for o in bpy.data.objects:
        o.select_set(o is rig or o.name in ("Skin", "sword-2h", "Goblin", "sword"))
    for p in rig.animation_data.nla_tracks:
        p.mute = False
    bpy.ops.export_scene.gltf(filepath=os.path.join(SALIDA, nombre + ".glb"), export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False, export_def_bones=False)


if __name__ == "__main__":
    main()
