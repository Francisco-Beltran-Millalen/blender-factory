"""Qué hay en pantalla, y lo que comparten los botones."""
import bpy

from ..motor import camara_lenta as C
from ..motor import manijas as M


def en_curso():
    ob = M.rig()
    accion = ob.animation_data.action if ob and ob.animation_data else None
    return ob, accion


def mia(accion):
    return accion is not None and len(accion.golpe_poses) > 0


def clip_de(accion):
    """El clip del juego al que pertenece: él mismo, o aquel del que salió la corrección."""
    return accion.get("origen", accion.name) if accion else ""


def versiones(clip):
    """El original y sus correcciones, en el orden en que se hicieron."""
    mias = [a for a in bpy.data.actions if mia(a) and a.get("origen") == clip and a.name != clip]
    return [a for a in [bpy.data.actions.get(clip)] if a] + sorted(mias, key=lambda a: (len(a.name), a.name))


def en_poses(contexto, ob):
    """Modo pose, con la clave automática puesta: mover una manija ya guarda."""
    if contexto.view_layer.objects.active is not ob or ob.mode != "POSE":
        if contexto.object and contexto.object.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        contexto.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.mode_set(mode="POSE")
    contexto.scene.tool_settings.use_keyframe_insert_auto = True


def olvidar_avisos(contexto):
    contexto.scene.golpes.avisos.clear()
    contexto.scene.golpes.revisado = False


def elegidas(ob):
    return [m for m in M.VISIBLES if ob.pose.bones[m].select]


class Boton(bpy.types.Operator):
    bl_options = {"REGISTER", "UNDO"}

    def invoke(self, contexto, evento):
        C.parar()                     # cualquier botón detiene la cámara lenta: se edita en un cuadro entero
        return self.execute(contexto)

    @classmethod
    def poll(cls, contexto):
        return M.rig() is not None


class DeEspada(Boton):
    """Lo que sólo tiene sentido con una espada en las manos."""
    @classmethod
    def poll(cls, contexto):
        return mia(en_curso()[1]) and M.con_arma()


class DeCorreccion(Boton):
    @classmethod
    def poll(cls, contexto):
        return mia(en_curso()[1])
