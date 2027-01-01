"""Botones para elegir una parte del cuerpo y moverla o girarla de a poco."""
import math

from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty
from mathutils import Quaternion, Vector

from ..motor import manijas as M
from ..motor import poses as P
from . import atajos
from .estado import Boton, DeCorreccion, DeEspada, elegidas, en_curso, en_poses, mia

FINO = .2             # con Mayús, el paso se achica a esto


class GOLPES_OT_tomar(Boton):
    bl_idname, bl_label = "golpes.tomar", "Elegir"
    manija: StringProperty()
    suma: BoolProperty(options={"SKIP_SAVE"})
    con_mouse: BoolProperty(options={"SKIP_SAVE"})       # desde el dibujo del cuerpo: Mayús agrega otra parte

    @classmethod
    def description(cls, contexto, propiedades):
        m = propiedades.manija
        return f"{M.VISIBLES[m][2]} ({atajos.de(m)}). {M.AYUDA[m]}" if m in M.VISIBLES else "Elige esta parte del cuerpo"

    def invoke(self, contexto, evento):
        if self.con_mouse:
            self.suma = evento.shift
        return super().invoke(contexto, evento)

    def execute(self, contexto):
        ob = M.rig()
        if self.manija not in M.VISIBLES:        # un atajo de la espada, en un cuerpo que no la tiene
            return {"CANCELLED"}
        en_poses(contexto, ob)
        if self.manija == "espada" and mia(en_curso()[1]):
            P.asentar(ob, en_curso()[1], contexto.scene.frame_current)
        quedan = {self.manija} ^ set(elegidas(ob)) if self.suma else {self.manija}
        for pb in ob.pose.bones:
            pb.select = pb.name in quedan
        if self.manija in quedan:
            ob.data.bones.active = ob.data.bones[self.manija]
        return {"FINISHED"}


class GOLPES_OT_empujar(DeCorreccion):
    bl_idname, bl_label = "golpes.empujar", "Ajuste fino"
    bl_description = "Mueve o gira un poco la manija elegida, según se ve en pantalla, y lo guarda en la pose"
    eje: EnumProperty(items=[("X", "Derecha", ""), ("Y", "Arriba", ""), ("Z", "Lejos", "")])
    signo: IntProperty(default=1)
    gira: BoolProperty()
    fino: BoolProperty()

    def execute(self, contexto):
        ob, accion = en_curso()
        if ob.mode != "POSE" or not elegidas(ob):
            self.report({"WARNING"}, "Elige antes una parte: un clic en el dibujo del cuerpo, o Alt + número")
            return {"CANCELLED"}
        ajustes, vista = contexto.scene.golpes, contexto.region_data
        ojo = vista.view_rotation if vista else Quaternion((1, 0, 0), math.pi / 2)
        a_hueso = ob.matrix_world.to_quaternion().inverted() @ ojo
        cuanto = self.signo * (FINO if self.fino else 1)
        giro, paso = None, None
        if self.gira:                 # X: gira en el plano de la pantalla. Y: se inclina hacia adentro. Z: da vuelta sobre la vertical
            eje = {"X": (0, 0, -1), "Y": (-1, 0, 0), "Z": (0, 1, 0)}[self.eje]
            giro = Quaternion(a_hueso @ Vector(eje) * self.signo, math.radians(ajustes.grados * abs(cuanto)))
        else:
            eje = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, -1)}[self.eje]
            paso = a_hueso @ Vector(eje) * (ajustes.paso / 100 * cuanto)
        no = P.empujar(ob, accion, contexto.scene.frame_current, giro, paso, self.signo)
        for m in no:
            self.report({"INFO"}, f"{M.VISIBLES[m][2]}: sólo se {'mueve, con Alt' if self.gira else 'gira, con Ctrl'} + flechas")
        return {"FINISHED"}


class GOLPES_OT_volver(DeEspada):
    bl_idname, bl_label = "golpes.volver", "Volver la mano al arma"
    bl_description = "Vuelve a empuñar la espada en esta pose: la palma toca el mango y los dedos lo rodean. La mano elegida, o las dos"

    def execute(self, contexto):
        ob, accion = en_curso()
        for m in [m for m in elegidas(ob) if m in P.MANOS] or P.MANOS:
            corrio, giro = P.volver_al_puno(ob, accion, contexto.scene.frame_current, m)
            self.report({"INFO"}, f"{M.VISIBLES[m][2]}: se corrió {corrio * 100:.1f} cm y giró {giro:.0f}°")
        return {"FINISHED"}


CLASES = (GOLPES_OT_tomar, GOLPES_OT_empujar, GOLPES_OT_volver)
