"""Botones que tratan la animación entera: elegirla, copiarla, suavizarla, mirarla y llevarla al juego."""
import bpy
from bpy.props import BoolProperty, StringProperty

from ..motor import camara_lenta as C
from ..motor import convertir as V
from ..motor import curvas as K
from ..motor import envio
from ..motor import manijas as M
from ..motor import pares
from ..motor import poses as P
from ..motor import suavizar as U
from ..motor import suavizar_libre as L
from .estado import Boton, DeCorreccion, DeEspada, clip_de, en_curso, en_poses, mia, olvidar_avisos


class GOLPES_OT_corregir(Boton):
    bl_idname, bl_label = "golpes.corregir", "Corregir este golpe"
    bl_description = "Hace una copia con manijas y pocas poses. El original no cambia"

    def execute(self, contexto):
        ajustes = contexto.scene.golpes
        original = bpy.data.actions.get(ajustes.clip)
        if original is None or not original.get("clip"):
            self.report({"ERROR"}, "Elige un golpe del juego")
            return {"CANCELLED"}
        ob = M.rig()
        accion = V.corregir(ob, original, envio.marcas_de(original), ajustes.cuantas)
        olvidar_avisos(contexto)
        en_poses(contexto, ob)
        self.report({"INFO"}, f"Listo: {accion.name}")
        return {"FINISHED"}


class GOLPES_OT_ver(Boton):
    bl_idname, bl_label = "golpes.ver", "Mostrar"
    bl_description = "Muestra esta animación"
    accion: StringProperty()

    def execute(self, contexto):
        accion = bpy.data.actions[self.accion]
        P.mostrar(M.rig(), accion)
        contexto.scene.golpes.clip = clip_de(accion)
        olvidar_avisos(contexto)
        return {"FINISHED"}


class GOLPES_OT_revisada(Boton):
    bl_idname, bl_label = "golpes.revisada", "Revisada"
    bl_description = "Anota que ya la miraste. Es sólo para llevar la cuenta: no la aprueba ni cambia el juego"
    clip: StringProperty()

    def execute(self, contexto):
        a = bpy.data.actions[self.clip]
        if a.get("revisada"):
            del a["revisada"]
        else:
            a["revisada"] = True
        return {"FINISHED"}


class GOLPES_OT_siguiente(Boton):
    bl_idname, bl_label = "golpes.siguiente", "Siguiente sin revisar"
    bl_description = "Muestra la próxima tentativa que no has marcado"

    def execute(self, contexto):
        lista, clip = pares.por_revisar(), clip_de(en_curso()[1])
        aqui = lista.index(clip) + 1 if clip in lista else 0
        faltan = [c for c in lista[aqui:] + lista[:aqui] if not bpy.data.actions[c].get("revisada")]
        if not faltan:
            self.report({"INFO"}, "Están todas revisadas")
            return {"CANCELLED"}
        return bpy.ops.golpes.ver(accion=(pares.elegida(faltan[0]) or bpy.data.actions[faltan[0]]).name)


class GOLPES_MT_clips(bpy.types.Menu):
    bl_label = "Todas las animaciones"

    def draw(self, contexto):
        for a in bpy.data.actions:
            if a.get("clip"):
                self.layout.operator("golpes.ver", text=a.name).accion = a.name


class GOLPES_MT_mias(bpy.types.Menu):
    bl_label = "Ir a una corrección mía"

    def draw(self, contexto):
        for a in bpy.data.actions:
            if mia(a):
                self.layout.operator("golpes.ver", text=a.name).accion = a.name


class GOLPES_OT_limpiar(DeCorreccion):
    bl_idname, bl_label = "golpes.limpiar", "Copia limpia"
    bl_description = "Hace una copia sólo con las poses de la lista, sin los retoques sueltos que dan tirones. Ésta no cambia"

    def execute(self, contexto):
        ob, accion = en_curso()
        nueva = P.copia_limpia(accion)
        P.mostrar(ob, nueva)
        self.report({"INFO"}, f"En pantalla: {nueva.name}. La anterior sigue en «Mis correcciones»")
        return {"FINISHED"}


class GOLPES_OT_suavizar(DeCorreccion):
    bl_idname, bl_label = "golpes.suavizar", "Suavizar (copia)"
    bl_description = "Hace una copia sin tirones, con los pies clavados al apoyar. Respeta tus poses y los frenazos en seco de la espada"

    def execute(self, contexto):
        ob, accion = en_curso()
        if K.largo(accion) < 8:
            self.report({"WARNING"}, "Es muy corta para suavizarla")
            return {"CANCELLED"}
        if not M.con_arma(ob):
            original = bpy.data.actions.get(accion["origen"])
            if original is None or L.referencia(accion, original) is None:
                self.report({"WARNING"}, "Para suavizar hace falta una versión anterior que dure lo mismo")
                return {"CANCELLED"}
            nueva, _ = L.suavizar(ob, accion, original, contexto.scene.golpes.fuerza)
            self.report({"INFO"}, f"En pantalla: {nueva.name}. La anterior no cambió")
            return {"FINISHED"}
        nueva, _, cortes = U.suavizar(ob, accion, contexto.scene.golpes.fuerza)
        frena = f" Frena en seco en el {', '.join(map(str, cortes))}." if cortes else ""
        self.report({"INFO"}, f"En pantalla: {nueva.name}.{frena} La anterior sigue en «Mis correcciones»")
        return {"FINISHED"}


class GOLPES_OT_reproducir(bpy.types.Operator):
    bl_idname, bl_label = "golpes.reproducir", "Cámara lenta"
    bl_description = "Reproduce y repite lo que está en pantalla, a la rapidez elegida. Otra vez, para"
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, contexto):
        return en_curso()[1] is not None

    def execute(self, contexto):
        if C.andando():
            C.parar()
        else:
            if contexto.screen and contexto.screen.is_animation_playing:
                bpy.ops.screen.animation_cancel(restore_frame=False)
            C.empezar(*en_curso())
        return {"FINISHED"}


class GOLPES_OT_recorrido(DeEspada):
    bl_idname, bl_label = "golpes.recorrido", "Recorrido de la punta"
    bl_description = "Dibuja por dónde pasa la punta de la espada. Repetir para actualizarlo"

    def execute(self, contexto):
        ob, accion = en_curso()
        en_poses(contexto, ob)
        capa = ob.data.collections["Esqueleto del juego"]
        antes = [pb.name for pb in ob.pose.bones if pb.select]
        capa.is_visible = True
        for pb in ob.pose.bones:
            pb.select = pb.name == M.PUNTA
        ob.pose.animation_visualization.motion_path.type = "RANGE"
        bpy.ops.pose.paths_calculate(display_type="RANGE", range="SCENE", bake_location="HEADS")
        for pb in ob.pose.bones:
            pb.select = pb.name in antes
        capa.is_visible = False
        return {"FINISHED"}


class GOLPES_OT_revisar(DeCorreccion):
    bl_idname, bl_label = "golpes.revisar", "Revisar"
    bl_description = "Busca manos y piernas que no llegan y pies que se hunden"

    def execute(self, contexto):
        ajustes = contexto.scene.golpes
        ajustes.avisos.clear()
        for cuadro, texto in P.revisar(*en_curso()):
            a = ajustes.avisos.add()
            a.name, a.cuadro = texto, cuadro
        ajustes.revisado = True
        return {"FINISHED"}


class GOLPES_OT_probar(DeCorreccion):
    bl_idname, bl_label = "golpes.probar", "Mirar en el duelo"
    bl_description = "Deja un borrador y abre el visor de duelo-godot en cámara lenta. No cambia el clip oficial"
    abre: BoolProperty(default=True, options={"SKIP_SAVE"})

    @classmethod
    def poll(cls, contexto):
        return mia(en_curso()[1]) and contexto.scene.get("fuente") == "humano_longsword"

    def execute(self, contexto):
        ob, accion = en_curso()
        error = envio.borrador(ob, accion) or envio.al_visor()
        if error:
            self.report({"ERROR"}, error)
            return {"CANCELLED"}
        if self.abre:
            envio.abrir_visor(accion.name)
        self.report({"INFO"}, f"{accion.name} está en el visor, que tarda unos segundos")
        return {"FINISHED"}


class GOLPES_OT_aprobar(DeEspada):
    bl_idname, bl_label = "golpes.aprobar", "Aprobar: que sea el clip"
    bl_description = "Esta corrección reemplaza al clip en la biblioteca, con el nombre de siempre. Se puede volver atrás con clips.py restaurar"

    def invoke(self, contexto, evento):
        C.parar()
        return contexto.window_manager.invoke_confirm(self, evento)

    def execute(self, contexto):
        ob, accion = en_curso()
        error = envio.borrador(ob, accion) or envio.aprobar(accion)
        if error:
            self.report({"ERROR"}, error)
            return {"CANCELLED"}
        self.report({"INFO"}, f"{accion['origen']} ahora es {accion.name}. Los juegos lo reciben con clips.py enviar")
        return {"FINISHED"}


class GOLPES_OT_al_taller(DeCorreccion):
    bl_idname, bl_label = "golpes.al_taller", "Llevar al taller de Godot"
    bl_description = "Esta corrección pasa a ser la de su clip, y el laboratorio de movimiento la recibe. Tarda cerca de medio minuto"

    @classmethod
    def poll(cls, contexto):
        accion = en_curso()[1]
        return mia(accion) and "generador" in contexto.scene and not accion.name.startswith(pares.PRUEBA)

    def execute(self, contexto):
        accion = en_curso()[1]
        error = envio.al_taller(accion)
        if error:
            self.report({"ERROR"}, error)
            return {"CANCELLED"}
        self.report({"INFO"}, f"El taller recibió {accion.name}. Si el editor de Godot está abierto, vuelve a él para que lo importe. Guarda aquí con Ctrl+S")
        return {"FINISHED"}


CLASES = (GOLPES_OT_revisada, GOLPES_OT_siguiente, GOLPES_OT_al_taller, GOLPES_OT_corregir, GOLPES_OT_ver, GOLPES_MT_clips, GOLPES_MT_mias, GOLPES_OT_limpiar, GOLPES_OT_suavizar, GOLPES_OT_reproducir, GOLPES_OT_recorrido, GOLPES_OT_revisar, GOLPES_OT_probar, GOLPES_OT_aprobar)
