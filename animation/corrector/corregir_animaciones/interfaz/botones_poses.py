"""Botones de la lista de poses y del largo de la animación."""
from bpy.props import EnumProperty, IntProperty

from ..motor import curvas as K
from ..motor import manijas as M
from ..motor import poses as P
from .estado import DeCorreccion, en_curso, olvidar_avisos


class GOLPES_OT_ir(DeCorreccion):
    bl_idname, bl_label = "golpes.ir", "Ir a la pose"
    bl_description = "Lleva la animación a esta pose"
    cuadro: IntProperty()

    def execute(self, contexto):
        contexto.scene.frame_set(self.cuadro)
        return {"FINISHED"}


class GOLPES_OT_agregar(DeCorreccion):
    bl_idname, bl_label = "golpes.agregar", "Pose nueva aquí"
    bl_description = "Guarda como pose lo que se ve en este cuadro"

    def execute(self, contexto):
        ob, accion = en_curso()
        P.agregar(ob, accion, contexto.scene.frame_current)
        contexto.scene.frame_set(contexto.scene.frame_current)
        return {"FINISHED"}


class GOLPES_OT_quitar(DeCorreccion):
    bl_idname, bl_label = "golpes.quitar", "Quitar la pose"
    bl_description = "Borra esta pose; el movimiento pasa de largo entre las vecinas"
    indice: IntProperty()

    def execute(self, contexto):
        P.quitar(en_curso()[1], self.indice)
        contexto.scene.frame_set(contexto.scene.frame_current)
        return {"FINISHED"}


class GOLPES_OT_cerrar(DeCorreccion):
    bl_idname, bl_label = "golpes.cerrar", "Cerrar el ciclo"
    bl_description = "Copia la primera pose en la última, para que se repita sin salto"

    def execute(self, contexto):
        accion = en_curso()[1]
        P.cerrar(accion, 0, K.largo(accion))
        contexto.scene.frame_set(contexto.scene.frame_current)
        return {"FINISHED"}


class GOLPES_OT_borrar(DeCorreccion):
    bl_idname, bl_label = "golpes.borrar", "Borrar cuadros"
    parte: EnumProperty(items=[("ANTES", "Empezar aquí", ""), ("DESPUES", "Terminar aquí", ""), ("TRAMO", "Borrar desde aquí", "")])

    @classmethod
    def description(cls, contexto, propiedades):
        return {"ANTES": "Borra todo lo anterior: el golpe parte de lo que se ve ahora",
                "DESPUES": "Borra todo lo que sigue: el golpe acaba en lo que se ve ahora",
                "TRAMO": "Borra los cuadros que siguen a éste. El cuerpo pasa seguido de la pose anterior a la siguiente"}[propiedades.parte]

    def execute(self, contexto):
        escena, (_, accion) = contexto.scene, en_curso()
        aqui, fin = escena.frame_current, K.largo(accion)
        desde, hasta = {"ANTES": (0, aqui), "DESPUES": (aqui + 1, fin + 1), "TRAMO": (aqui + 1, aqui + 1 + escena.golpes.tramo)}[self.parte]
        if hasta <= desde or (self.parte == "TRAMO" and hasta > fin) or (self.parte == "DESPUES" and aqui < 1):
            self.report({"WARNING"}, "No hay cuadros que borrar ahí")
            return {"CANCELLED"}
        clave = P.impide(accion, desde, hasta)
        if clave:
            self.report({"WARNING"}, f"Ahí está «{clave}», y el juego la necesita")
            return {"CANCELLED"}
        P.borrar(accion, desde, hasta)
        escena.frame_end = K.largo(accion)
        escena.frame_set(0 if self.parte == "ANTES" else aqui)
        olvidar_avisos(contexto)
        self.report({"INFO"}, f"{hasta - desde} cuadros menos. El golpe dura {K.largo(accion) / M.FPS:.2f} s")
        return {"FINISHED"}


CLASES = (GOLPES_OT_ir, GOLPES_OT_agregar, GOLPES_OT_quitar, GOLPES_OT_cerrar, GOLPES_OT_borrar)
