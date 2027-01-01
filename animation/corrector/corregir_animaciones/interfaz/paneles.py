"""La pestaña «Corregir»: una sección por paso, en el orden en que se trabaja. Las que no se usan se pliegan."""
import bpy

from ..motor import camara_lenta as C
from ..motor import curvas as K
from ..motor import manijas as M
from ..motor import pares
from ..motor import poses as P
from . import atajos
from .estado import clip_de, elegidas, en_curso, mia, versiones

PAREJAS = (("cabeza", "cuello"), ("pecho", "cadera"), ("hombro-izq", "hombro-der"), ("codo-izq", "codo-der"), ("muneca-izq", "palma-der"), ("rodilla-izq", "rodilla-der"), ("pie-izq", "pie-der"),
           ("espada", "mano-der"), ("espada-punta", "espada-puno"), ("espada-filo",))
MENU = 40           # hasta tantos clips caben en un menú; con más, sólo el buscador
ICONO_DE_PAPEL = {"NADA": "KEYFRAME", "CORTE": "TRIA_RIGHT", "FIN": "TRIA_LEFT"}
FLECHA = dict(zip((f[:3] for f in atajos.FLECHAS), ("TRIA_LEFT", "TRIA_RIGHT", "TRIA_UP", "TRIA_DOWN", "ADD", "REMOVE")))


GRUPOS = (("Curvas: girar de a poco", "arc"), ("Giros", "turn"), ("Arranques", "start"), ("Frenadas", "stop"), ("Ciclos", ""))


def grupo(clip):
    """La segunda palabra del nombre dice qué es: `jog-turn-right-90` es un giro. Lo demás es un ciclo."""
    palabra = clip.split("-")[1]
    return palabra if palabra in [p for _, p in GRUPOS] else ""


class Seccion:
    bl_space_type, bl_region_type, bl_category = "VIEW_3D", "UI", "Corregir"


class DeCorreccion(Seccion):
    @classmethod
    def poll(cls, contexto):
        return mia(en_curso()[1])


def aviso(l, texto):
    f = l.row()
    f.alert = True
    f.label(text=texto, icon="ERROR")


class GOLPES_PT_animacion(Seccion, bpy.types.Panel):
    bl_label, bl_idname = "Animación", "GOLPES_PT_animacion"

    def draw(self, contexto):
        l, ajustes = self.layout, contexto.scene.golpes
        ob, accion = en_curso()
        if ob is None:
            aviso(l, "Abre el archivo con corrector/abrir.sh")
            return
        clip = clip_de(accion)
        l.prop(ajustes, "clip", text="", icon="VIEWZOOM")
        if sum(1 for a in bpy.data.actions if a.get("clip")) <= MENU:
            l.menu("GOLPES_MT_clips", icon="PRESET")
        if any(mia(a) for a in bpy.data.actions):
            l.menu("GOLPES_MT_mias", icon="ACTION")
        c = l.box().column(align=True)
        c.label(text=clip or "Elige una animación arriba", icon="ACTION")
        elegida = bpy.data.actions[clip].get("elegida") if clip in bpy.data.actions else None
        for a in versiones(clip):
            nombre = a.name.removesuffix("-loop").removeprefix(clip.removesuffix("-loop")).strip("-") or "original"
            if a.name == elegida:
                nombre += " · en el taller"
            b = c.operator("golpes.ver", text=nombre.capitalize(), icon="HIDE_OFF" if a == accion else "BLANK1", depress=a == accion)
            b.accion = a.name
        if accion and not mia(accion):
            c.label(text="El original no se edita")
        if accion and len(P.fases(accion)) > 1:
            self.acciones(l, ajustes, accion)
        c = l.column(align=True)
        c.operator("golpes.corregir", text="Nueva corrección desde el original", icon="ADD")
        c.prop(ajustes, "cuantas")

    def acciones(self, l, ajustes, accion):
        c = l.column(align=True)
        c.label(text="Acción: cada una es un clip aparte")
        for fase, (a, b) in P.fases(accion).items():
            nombre = ajustes.bl_rna.properties["fase"].enum_items[fase].name
            c.prop_enum(ajustes, "fase", fase, text=f"{nombre}   {(b - a) / M.FPS:.2f} s")


class GOLPES_PT_pruebas(Seccion, bpy.types.Panel):
    bl_label, bl_idname = "Pruebas: clips seguidos", "GOLPES_PT_pruebas"

    @classmethod
    def poll(cls, contexto):
        return M.rig() is not None and bool(pares.pruebas())

    def draw(self, contexto):
        accion, c = en_curso()[1], self.layout.column(align=True)
        for nombre in pares.pruebas():
            c.operator("golpes.ver", text=nombre.removeprefix(pares.PRUEBA), depress=accion is not None and nombre == accion.name).accion = nombre
        tramos = pares.tramos(accion)
        if not tramos:
            return
        cuadro = contexto.scene.frame_current
        c = self.layout.column(align=True)
        c.label(text="Clips que la componen: clic para abrirlo")
        for (desde, clip), (hasta, _) in zip(tramos, [*tramos[1:], (K.largo(accion) + 1, "")]):
            abre = pares.correccion(clip)[0] or bpy.data.actions.get(clip)
            if abre:
                c.operator("golpes.ver", text=f"{desde}-{hasta - 1}   {clip.removesuffix('-loop')}", depress=desde <= cuadro < hasta,
                           icon="GREASEPENCIL" if mia(abre) else "BLANK1").accion = abre.name


class GOLPES_PT_tentativas(Seccion, bpy.types.Panel):
    bl_label, bl_idname = "Tentativas", "GOLPES_PT_tentativas"

    @classmethod
    def poll(cls, contexto):
        return M.rig() is not None and bool(pares.por_revisar())

    def draw(self, contexto):
        l, lista, clip = self.layout, pares.por_revisar(), clip_de(en_curso()[1])
        hechas = sum(1 for c in lista if bpy.data.actions[c].get("revisada"))
        l.operator("golpes.siguiente", text=f"Siguiente sin revisar   {hechas} de {len(lista)}", icon="FORWARD")
        for titulo, palabra in GRUPOS:
            suyas = [c for c in lista if grupo(c) == palabra]
            if not suyas:
                continue
            c = l.column(align=True)
            c.label(text=titulo)
            for nombre in suyas:
                mano = pares.elegida(nombre)
                f = c.row(align=True)
                f.operator("golpes.ver", text=nombre.removesuffix("-loop"), icon="GREASEPENCIL" if mano else "BLANK1",
                           depress=nombre == clip).accion = (mano or bpy.data.actions[nombre]).name
                vista = bool(bpy.data.actions[nombre].get("revisada"))
                f.operator("golpes.revisada", text="", icon="CHECKBOX_HLT" if vista else "CHECKBOX_DEHLT", depress=vista).clip = nombre
        c = l.column(align=True)
        c.label(text="Lápiz: ya tiene corrección a mano", icon="GREASEPENCIL")
        c.label(text="Su par del otro lado sale en espejo")


class GOLPES_PT_cuerpo(DeCorreccion, bpy.types.Panel):
    bl_label, bl_idname = "Cuerpo", "GOLPES_PT_cuerpo"

    def draw(self, contexto):
        l, ajustes, ob = self.layout, contexto.scene.golpes, M.rig()
        cuales = elegidas(ob)
        c = l.box().column(align=True)
        c.label(text=" + ".join(M.VISIBLES[m][2] for m in cuales) or "Haz clic en el dibujo del cuerpo", icon="BONE_DATA")
        if len(cuales) == 1:
            for trozo in M.AYUDA[cuales[0]].replace("; ", ". ").split(". "):
                c.label(text=trozo[0].upper() + trozo[1:])
        c = l.column(align=True)
        c.enabled = bool(cuales)
        for gira, titulo, con in ((False, "Mover", "Alt"), (True, "Girar", "Ctrl")):
            f = c.row(align=True)
            f.label(text=f"{titulo} ({con})")
            for (_, eje, signo), icono in FLECHA.items():
                b = f.operator("golpes.empujar", text="", icon=icono)
                b.eje, b.signo, b.gira, b.fino = eje, signo, gira, False
        f = l.row(align=True)
        f.prop(ajustes, "paso")
        f.prop(ajustes, "grados")
        if M.con_arma(ob):
            l.operator("golpes.volver", icon="SNAP_ON")
        f = l.row(align=True)
        f.prop(ajustes, "dibujo", text="Dibujo", toggle=True, icon="ARMATURE_DATA")
        t = f.row(align=True)
        t.active = ajustes.dibujo
        t.prop(ajustes, "tamano")


class GOLPES_PT_lista(DeCorreccion, bpy.types.Panel):
    bl_label, bl_idname, bl_parent_id = "Lista de partes y atajos", "GOLPES_PT_lista", "GOLPES_PT_cuerpo"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, contexto):
        c, huesos = self.layout.column(align=True), M.rig().pose.bones
        for pareja in PAREJAS:
            f = c.row(align=True)
            for m in [m for m in pareja if m in M.VISIBLES]:
                f.operator("golpes.tomar", text=f"{M.VISIBLES[m][2]}  {atajos.de(m).removeprefix('Alt ')}", depress=huesos[m].select).manija = m
        c = self.layout.column(align=True)
        for texto in ("Alt + número elige. Mayús afina las flechas", "+ y -: Re Pág y Av Pág", "Flechas arriba y abajo: otra pose"):
            c.label(text=texto)


class GOLPES_UL_poses(bpy.types.UIList):
    def filter_items(self, contexto, accion, campo):
        """Sólo las poses de la acción elegida."""
        poses = getattr(accion, campo)
        desde, hasta = P.fases(accion).get(contexto.scene.golpes.fase, (0, K.largo(accion)))
        return [self.bitflag_filter_item if desde <= p.cuadro <= hasta else 0 for p in poses], []

    def draw_item(self, contexto, l, accion, pose, icono, activo, campo, indice):
        aqui = pose.cuadro == contexto.scene.frame_current
        f = l.row(align=True)
        f.prop(pose, "name", text="", emboss=False, icon="KEYFRAME_HLT" if aqui else ICONO_DE_PAPEL[pose.papel])
        t = f.row(align=True)
        t.scale_x, t.enabled = .6, indice > 0
        t.prop(pose, "tiempo", text="", emboss=False)


class GOLPES_PT_poses(DeCorreccion, bpy.types.Panel):
    bl_label, bl_idname = "Poses", "GOLPES_PT_poses"

    def draw(self, contexto):
        l, escena, accion = self.layout, contexto.scene, en_curso()[1]
        poses, i = accion.golpe_poses, escena.golpes.pose
        f = l.row()
        f.template_list("GOLPES_UL_poses", "", accion, "golpe_poses", escena.golpes, "pose", rows=6, maxrows=16)
        c = f.column(align=True)
        c.operator("golpes.agregar", text="", icon="ADD")
        q = c.row(align=True)
        en_pose = poses[i].cuadro == escena.frame_current
        q.enabled = en_pose and poses[i].papel == "NADA" and 0 < i < len(poses) - 1
        q.operator("golpes.quitar", text="", icon="REMOVE").indice = i
        l.prop(escena.golpes, "arrastra")
        if C.andando():
            return
        if not en_pose:
            aviso(l, f"Cuadro {escena.frame_current}: entre dos poses")
            l.operator("golpes.agregar", icon="KEY_HLT")
        if P.abierto(accion):
            aviso(l, "El final no llega al principio: salta")
            l.operator("golpes.cerrar", icon="FILE_REFRESH")
        sueltos = P.sueltos(accion)
        if sueltos:
            aviso(l, f"Retoques sueltos: {', '.join(map(str, sueltos[:7]))}{'…' if len(sueltos) > 7 else ''}")
            l.operator("golpes.limpiar", icon="BRUSH_DATA")


class GOLPES_PT_recortar(DeCorreccion, bpy.types.Panel):
    bl_label, bl_idname, bl_parent_id = "Borrar cuadros", "GOLPES_PT_recortar", "GOLPES_PT_poses"
    bl_options = {"DEFAULT_CLOSED"}

    def draw(self, contexto):
        c = self.layout.column(align=True)
        c.label(text=f"Estás en el {contexto.scene.frame_current} de {K.largo(en_curso()[1])}")
        f = c.row(align=True)
        f.operator("golpes.borrar", text="Empezar aquí", icon="TRIA_RIGHT_BAR").parte = "ANTES"
        f.operator("golpes.borrar", text="Terminar aquí", icon="TRIA_LEFT_BAR").parte = "DESPUES"
        f = c.row(align=True)
        f.operator("golpes.borrar", text="Borrar desde aquí", icon="TRASH").parte = "TRAMO"
        f.prop(contexto.scene.golpes, "tramo")


class GOLPES_PT_camara(Seccion, bpy.types.Panel):
    bl_label, bl_idname = "Cámara lenta", "GOLPES_PT_camara"

    @classmethod
    def poll(cls, contexto):
        return en_curso()[1] is not None

    def draw(self, contexto):
        l, ajustes, andando = self.layout, contexto.scene.golpes, C.andando()
        f = l.row()
        f.scale_y = 1.3
        f.operator("golpes.reproducir", text="Parar (Alt V)" if andando else "Reproducir (Alt V)", icon="PAUSE" if andando else "PLAY", depress=andando)
        l.row(align=True).prop(ajustes, "rapidez", expand=True)
        c = l.column(align=True)
        c.prop(ajustes, "cerca")
        c.prop(ajustes, "esconde")


class GOLPES_PT_terminar(DeCorreccion, bpy.types.Panel):
    bl_label, bl_idname = "Suavizar, mirar y aprobar", "GOLPES_PT_terminar"

    def draw(self, contexto):
        l, ajustes = self.layout, contexto.scene.golpes
        arma = M.con_arma()
        f = l.row(align=True)
        f.operator("golpes.suavizar", icon="MOD_SMOOTH")
        f.prop(ajustes, "fuerza")
        c = l.column(align=True)
        if arma:
            c.operator("golpes.recorrido", icon="CURVE_BEZCURVE")
        c.operator("golpes.revisar", icon="CHECKMARK")
        if ajustes.revisado and not ajustes.avisos:
            c.label(text="Todo llega y nada se hunde")
        for a in ajustes.avisos:
            c.operator("golpes.ir", text=a.name, icon="ERROR").cuadro = a.cuadro
        if not arma:
            f = l.row()
            f.scale_y = 1.3
            f.operator("golpes.al_taller", icon="PLAY")
            return
        f = l.row()
        f.scale_y = 1.3
        f.operator("golpes.probar", icon="PLAY")
        f = l.row()
        f.scale_y = 1.3
        f.operator("golpes.aprobar", icon="CHECKMARK")


CLASES = (GOLPES_UL_poses, GOLPES_PT_animacion, GOLPES_PT_pruebas, GOLPES_PT_tentativas, GOLPES_PT_cuerpo, GOLPES_PT_lista, GOLPES_PT_poses, GOLPES_PT_recortar, GOLPES_PT_camara, GOLPES_PT_terminar)
