"""Lo que se guarda en el `.blend`: las poses de cada corrección y los ajustes del panel."""
import bpy
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty

from ..motor import camara_lenta as C
from ..motor import manijas as M
from ..motor import poses as P
from ..motor import suavizar as U
from .estado import clip_de, en_curso, mia, olvidar_avisos


class GolpePose(bpy.types.PropertyGroup):
    def leer(self):
        return self.cuadro / M.FPS

    def poner(self, segundos):
        accion = self.id_data
        i = next(i for i, p in enumerate(accion.golpe_poses) if p == self)
        P.mover(accion, i, round(segundos * M.FPS), bpy.context.scene.golpes.arrastra)
        P.acotar(accion)

    cuadro: IntProperty()
    papel: EnumProperty(items=[("NADA", "", ""), ("CORTE", "", ""), ("FIN", "", "")])
    tiempo: FloatProperty(name="Segundos", description="Cuándo llega el cuerpo a esta pose", get=leer, set=poner, min=0, precision=2, step=100 / M.FPS)


class GolpeAviso(bpy.types.PropertyGroup):
    cuadro: IntProperty()


class GolpesAjustes(bpy.types.PropertyGroup):
    def leer_pose(self):
        """La pose en que está la animación, o la última que ya pasó."""
        accion, cuadro = en_curso()[1], self.id_data.frame_current
        return max((i for i, p in enumerate(accion.golpe_poses) if p.cuadro <= cuadro), default=0) if mia(accion) else 0

    def ir_a_pose(self, i):
        accion = en_curso()[1]
        if mia(accion) and i < len(accion.golpe_poses):
            self.id_data.frame_set(accion.golpe_poses[i].cuadro)

    def mostrar_clip(self, contexto):
        """Elegir un clip lo pone en pantalla: el panel y la vista siempre hablan del mismo."""
        ob, accion = en_curso()
        elegido = bpy.data.actions.get(self.clip)
        if ob and elegido and elegido.get("clip") and clip_de(accion) != self.clip:
            C.parar()
            P.mostrar(ob, elegido)
            olvidar_avisos(contexto)

    def elegir_fase(self, contexto):
        accion = en_curso()[1]
        if accion:
            C.parar()
            P.acotar(accion)
            self.id_data.frame_set(self.id_data.frame_start)

    def clips(self, contexto, texto):
        busca = "" if texto == self.clip else texto.lower()          # al abrir el buscador viene escrito el clip actual
        return [a.name for a in bpy.data.actions if a.get("clip") and busca in a.name]

    clip: StringProperty(name="Animación", description="Escribe parte del nombre y elige: aparece en pantalla", default="longsword-slash-right", search=clips, update=mostrar_clip)
    fase: EnumProperty(name="Acción", description="Cada una es un clip aparte en el juego", default="GOLPE", update=elegir_fase,
                       items=[("GOLPE", "Todo seguido", "Las tres seguidas, para juzgar el ritmo"), ("TELEGRAPH", "Telegraph", "Avisa: de la postura a Sale el corte"),
                              ("STRIKE", "Strike", "Pega: de Sale el corte a Fin del corte"), ("RECOVERY", "Recovery", "Vuelve a la guardia, desde Fin del corte")])
    cuantas: IntProperty(name="Poses", description="Con menos poses es más fácil; con más, se parece más al original", default=10, min=4, max=20)
    pose: IntProperty(name="Pose", get=leer_pose, set=ir_a_pose)
    arrastra: BoolProperty(name="Correr también las siguientes", description="Al cambiar el momento de una pose, las que vienen después se corren lo mismo", default=True)
    paso: FloatProperty(name="Paso (cm)", description="Cuánto mueve cada toque de Alt + flecha. Con Mayús, la quinta parte", default=1, min=.05, max=20, precision=1)
    grados: FloatProperty(name="Giro (°)", description="Cuánto gira cada toque de Ctrl + flecha. Con Mayús, la quinta parte", default=3, min=.1, max=45, precision=1)
    fuerza: FloatProperty(name="Fuerza", description="Con más fuerza queda más pareja, pero se aparta más de lo que hiciste", default=U.FUERZA, min=1, max=500, precision=0)
    tramo: IntProperty(name="Cuadros", description="Cuántos cuadros se borran después de éste. 60 cuadros son un segundo", default=5, min=1, max=200)
    rapidez: EnumProperty(name="Rapidez", description="Qué tan rápido se reproduce", default="25",
                          items=[(v, v + " %", "") for v in ("100", "50", "25", "10")])
    cerca: BoolProperty(name="Sólo alrededor de esta pose", description="Repite de la pose anterior a la siguiente, en vez de todo el clip")
    esconde: BoolProperty(name="Esconder las manijas", description="Mientras se reproduce no se ven las manijas", default=True)
    dibujo: BoolProperty(name="Dibujo del cuerpo", description="Muestra el cuerpo en la vista 3D: un clic elige la parte", default=True)
    tamano: FloatProperty(name="Tamaño", description="Alto del dibujo del cuerpo, en puntos", default=300, min=160, max=700, precision=0, step=1000)
    avisos: CollectionProperty(type=GolpeAviso)
    revisado: BoolProperty()


CLASES = (GolpePose, GolpeAviso, GolpesAjustes)


def registrar():
    bpy.types.Action.golpe_poses = CollectionProperty(type=GolpePose)
    bpy.types.Scene.golpes = PointerProperty(type=GolpesAjustes)


def quitar():
    del bpy.types.Scene.golpes, bpy.types.Action.golpe_poses
