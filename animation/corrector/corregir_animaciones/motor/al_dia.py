"""Un archivo armado con un addon anterior recibe las manijas que le falten. El movimiento queda igual."""
import bpy
from bpy_extras import anim_utils
from mathutils import Quaternion

from . import armar as A
from . import convertir as V
from . import curvas as K
from . import manijas as M
from . import poses as P


def poner_al_dia(ob):
    """Agrega las manijas que le falten a un archivo armado con un addon anterior. El movimiento queda igual."""
    if not M.con_arma(ob):            # los cuerpos sin espada nacieron con todas
        return False
    cambios = [poner_dobleces_al_dia(ob, M.CODOS), poner_en_cero(ob, M.AGARRE, A.poner_munecas, ["muneca-izq"]), poner_en_cero(ob, M.EJE, A.poner_retoques, M.DE_LA_ESPADA),
               poner_en_cero(ob, M.RUMBO, A.poner_manos, ["palma-der", M.RUMBO]), poner_en_cero(ob, "cuello", A.poner_cuello, ["cuello"]),
               poner_hombros_al_dia(ob), poner_dobleces_al_dia(ob, M.RODILLAS)]
    return any(cambios)


def poner_en_cero(ob, senal, poner, nuevas):
    """Manijas que parten sin mover nada. `senal`: el hueso que dice si ya están."""
    if senal in ob.data.bones:
        return False
    poner(ob)
    for accion in [a for a in bpy.data.actions if len(a.golpe_poses)]:
        cuadros = [p.cuadro for p in accion.golpe_poses]
        bolsa = anim_utils.action_ensure_channelbag_for_slot(accion, accion.slots[0])
        for nombre in nuevas:
            K.clavar(bolsa, nombre, {c: (0, 0, 0, 1, 0, 0, 0) for c in cuadros}, cuadros)
        if senal == M.RUMBO:
            K.calcar(bolsa, "Weapon", M.ARMA)
    P.mostrar(ob, ob.animation_data.action)
    return True


def en_vuelta(bolsa, nombre):
    """En un ciclo, las curvas nuevas también saben que el final sigue en el principio."""
    suyas = [fc for fc in bolsa.fcurves if fc.data_path.startswith(f'pose.bones["{nombre}"].')]
    if any(m.type == "CYCLES" for m in next(fc for fc in bolsa.fcurves if fc not in suyas).modifiers):
        for fc in suyas:
            fc.modifiers.new("CYCLES")
            fc.update()


def poner_hombros_al_dia(ob):
    """Cada manija queda donde el clip ya tenía el hombro."""
    if all(h in ob.data.bones for h in M.HOMBROS):
        return False
    A.poner_hombros(ob)
    for accion in [a for a in bpy.data.actions if len(a.golpe_poses)]:
        bolsa = anim_utils.action_ensure_channelbag_for_slot(accion, accion.slots[0])
        for nombre, lado in M.HOMBROS.items():
            giro = {fc.array_index: fc for fc in bolsa.fcurves if fc.data_path == f'pose.bones["{lado}Shoulder"].rotation_quaternion'}
            cuadros = sorted({round(k.co.x) for fc in giro.values() for k in fc.keyframe_points})
            v = {c: K.numeros([V.hombro_propio(ob, nombre, Quaternion([giro[i].evaluate(c) for i in range(4)]).normalized().to_matrix().to_4x4())])[0] for c in cuadros}
            K.clavar(bolsa, nombre, v, cuadros)
            en_vuelta(bolsa, nombre)
    if ob.animation_data and ob.animation_data.action:
        P.mostrar(ob, ob.animation_data.action)
    return True


def poner_dobleces_al_dia(ob, nombres):
    """A un archivo armado sin manijas de codo o de rodilla se las agrega, y las coloca en cada pose donde ya está el codo o la rodilla."""
    if all(c in ob.data.bones for c in nombres):
        return False
    en_pantalla, cuadro = ob.animation_data.action, bpy.context.scene.frame_current
    lugares_ = {}
    for accion in [a for a in bpy.data.actions if len(a.golpe_poses)]:
        P.mostrar(ob, accion)
        cuadros = [p.cuadro for p in accion.golpe_poses]
        lugares_[accion.name] = cuadros, P.muestrear(ob, [*{M.cuelga(c) for c in nombres}, *(h for c in nombres for h in M.brazo_de(c))], cuadros)
    A.poner_dobleces(ob, nombres)
    for nombre, (cuadros, G) in lugares_.items():
        accion = bpy.data.actions[nombre]
        bolsa = anim_utils.action_ensure_channelbag_for_slot(accion, accion.slots[0])
        for codo in nombres:
            v = K.numeros([V.codo_propio(ob, codo, G[M.cuelga(codo)][k], [G[h][k] for h in M.brazo_de(codo)]) for k in range(len(cuadros))])
            K.clavar(bolsa, codo, dict(zip(cuadros, v)), cuadros)
            en_vuelta(bolsa, codo)
        P.mostrar(ob, accion)
        for k, c in enumerate(cuadros):                      # la cuenta de Blender puede dejar la articulación en otro lugar: se apunta hasta que calza
            bpy.context.scene.frame_set(c)
            for codo in nombres:
                V.apuntar(ob, codo, G[M.copia(codo)][k].translation)
                for fc in [fc for fc in bolsa.fcurves if fc.data_path == f'pose.bones["{codo}"].location']:
                    next(x for x in fc.keyframe_points if round(x.co.x) == c).co.y = ob.pose.bones[codo].location[fc.array_index]
        for fc in bolsa.fcurves:
            fc.update()
    P.mostrar(ob, en_pantalla)
    bpy.context.scene.frame_set(cuadro)
    return True
