"""Un archivo armado con un addon anterior recibe las manijas que le falten. El movimiento queda igual."""
import bpy
from bpy_extras import anim_utils

from . import armar as A
from . import convertir as V
from . import curvas as K
from . import manijas as M
from . import poses as P


def poner_al_dia(ob):
    """Agrega las manijas que le falten a un archivo armado con un addon anterior. El movimiento queda igual."""
    cambios = [poner_codos_al_dia(ob), poner_en_cero(ob, M.AGARRE, A.poner_munecas, ["muneca-izq"]), poner_en_cero(ob, M.EJE, A.poner_retoques, M.DE_LA_ESPADA),
               poner_en_cero(ob, M.RUMBO, A.poner_manos, ["palma-der", M.RUMBO]), poner_en_cero(ob, "cuello", A.poner_cuello, ["cuello"])]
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


def poner_codos_al_dia(ob):
    """A un archivo armado sin manijas de codo se las agrega, y las coloca en cada pose donde ya están los codos."""
    if all(c in ob.data.bones for c in M.CODOS):
        return False
    en_pantalla, cuadro = ob.animation_data.action, bpy.context.scene.frame_current
    lugares_ = {}
    for accion in [a for a in bpy.data.actions if len(a.golpe_poses)]:
        P.mostrar(ob, accion)
        cuadros = [p.cuadro for p in accion.golpe_poses]
        lugares_[accion.name] = cuadros, P.muestrear(ob, ["pecho", *(h for c in M.CODOS for h in M.brazo_de(c))], cuadros)
    A.poner_codos(ob)
    for nombre, (cuadros, G) in lugares_.items():
        accion = bpy.data.actions[nombre]
        bolsa = anim_utils.action_ensure_channelbag_for_slot(accion, accion.slots[0])
        for codo in M.CODOS:
            v = K.numeros([V.codo_propio(ob, codo, G["pecho"][k], [G[h][k] for h in M.brazo_de(codo)]) for k in range(len(cuadros))])
            K.clavar(bolsa, codo, dict(zip(cuadros, v)), cuadros)
    P.mostrar(ob, en_pantalla)
    bpy.context.scene.frame_set(cuadro)
    return True
