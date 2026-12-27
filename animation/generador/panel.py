"""Panel de locomoción de un personaje: pocas perillas, el resto se deduce.

Se ejecuta dentro de Blender con el .blend del personaje abierto (pestaña
Scripting, texto `abrir_panel.py` que trae el .blend, botón ▶).
Aparece en la vista 3D: tecla N, pestaña «Animación».

- **Velocidades**: una por marcha. De la velocidad salen la cadencia, la zancada,
  el tiempo de apoyo, el rebote y la postura (`gait_model.py`).
- **Estilo**: unos pocos controles compartidos por las tres marchas, así siguen
  pareciéndose entre sí.
- Al mover algo se regenera el ciclo que se está viendo. «Guardar» escribe el
  `gait_setup.json` del personaje y regenera todo (ciclos, arranques y frenadas).
Dejar el puntero quieto sobre un control muestra qué hace.
"""
import os

import bpy

LOCO = {"LOCOMOTION_AUTORUN": False}
STATE = {"loading": False, "report": {}, "saved": None}
GAIT_ITEMS = (("walk", "Caminar", ""), ("jog", "Trotar", ""), ("run", "Correr", ""))


def generator_file(name):
    """El generador es común a todos: personajes/<nombre>/x.blend -> generador/."""
    return os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador", name))


def load_generator():
    ruta = generator_file("locomotion.py")
    with open(ruta, encoding="utf-8") as fh:
        exec(compile(fh.read(), ruta, "exec"), LOCO)


def controls(section):
    return [c for c in LOCO["MODEL"]["CONTROLS"] if c[0] == section]


def setup_from_props(scene):
    loco = scene.personaje_loco
    return {section: {c[1]: round(getattr(getattr(loco, section), c[1]), 4) for c in controls(section)} for section in ("speeds", "style")}


def props_from_setup(scene, setup):
    STATE["loading"] = True
    try:
        for section in ("speeds", "style"):
            group = getattr(scene.personaje_loco, section)
            for c in controls(section):
                setattr(group, c[1], setup[section][c[1]])
    finally:
        STATE["loading"] = False


def refresh(scene):
    """Regenera el ciclo de la marcha que se está viendo con lo que dicen los controles."""
    gait = scene.personaje_loco.gait
    STATE["report"][gait] = LOCO["update_loop"](gait, setup_from_props(scene))


def on_change(self, context):
    if not STATE["loading"]:
        refresh(context.scene)


def build_group(name, section):
    ann = {}
    for _, key, label, lo, hi, tip in controls(section):
        ann[key] = bpy.props.FloatProperty(name=label, description=tip, min=lo, max=hi, precision=2, step=1, update=on_change)
    return type(name, (bpy.types.PropertyGroup,), {"__annotations__": ann})


class PERSONAJE_OT_loco_save(bpy.types.Operator):
    bl_idname = "personaje.loco_save"
    bl_label = "Guardar"
    bl_description = "Escribe los controles en gait_setup.json y regenera todas las animaciones (ciclos, arranques y frenadas)"

    def execute(self, context):
        setup = setup_from_props(context.scene)
        LOCO["save_setup"](setup)
        STATE["saved"] = setup
        rep = LOCO["generate"](context.scene.personaje_loco.gait + "-loop", setup)
        for gait, *_ in GAIT_ITEMS:
            STATE["report"][gait] = rep[gait + "-loop"]
        self.report({"INFO"}, "Guardado; animaciones regeneradas. Falta guardar el .blend (Ctrl+S)")
        return {"FINISHED"}


class PERSONAJE_OT_loco_revert(bpy.types.Operator):
    bl_idname = "personaje.loco_revert"
    bl_label = "Descartar"
    bl_description = "Vuelve a los controles guardados en gait_setup.json y regenera las animaciones"

    def execute(self, context):
        setup = LOCO["load_setup"]()
        props_from_setup(context.scene, setup)
        STATE["saved"] = setup_from_props(context.scene)
        rep = LOCO["generate"](context.scene.personaje_loco.gait + "-loop", setup)
        for gait, *_ in GAIT_ITEMS:
            STATE["report"][gait] = rep[gait + "-loop"]
        return {"FINISHED"}


class PERSONAJE_OT_loco_defaults(bpy.types.Operator):
    bl_idname = "personaje.loco_defaults"
    bl_label = "Valores de fábrica"
    bl_description = "Pone todos los controles en su valor por defecto (no guarda hasta que se pulse Guardar)"

    def execute(self, context):
        props_from_setup(context.scene, LOCO["MODEL"]["DEFAULT_SETUP"])
        refresh(context.scene)
        return {"FINISHED"}


class PERSONAJE_OT_loco_show(bpy.types.Operator):
    bl_idname = "personaje.loco_show"
    bl_label = "Ver animación"
    bl_description = "Pone esta animación en el personaje para reproducirla. Arranques y frenadas se actualizan al Guardar"
    action: bpy.props.StringProperty()

    def execute(self, context):
        if self.action not in bpy.data.actions:
            self.report({"WARNING"}, "No existe " + self.action)
            return {"CANCELLED"}
        game = bpy.data.objects[LOCO["RIG_NAME"]]
        if game.get("seguir_rig_de_control"):
            game["seguir_rig_de_control"] = 0
            game.update_tag()
        LOCO["show_action"](game, self.action)
        return {"FINISHED"}


class PERSONAJE_OT_loco_export(bpy.types.Operator):
    bl_idname = "personaje.loco_export"
    bl_label = "Exportar a Godot"
    bl_description = "Escribe en export/ el .glb y el .json de locomoción con lo guardado, y los copia a los proyectos de Godot de export_targets.json"

    def execute(self, context):
        ruta = generator_file("export_godot.py")
        scope = {}
        with open(ruta, encoding="utf-8") as fh:
            exec(compile(fh.read(), ruta, "exec"), scope)
        rep = scope["EXPORT_REPORT"]
        if rep["missing_targets"]:
            self.report({"WARNING"}, "Exportado, pero no existe la carpeta de destino: " + ", ".join(rep["missing_targets"]))
        else:
            self.report({"INFO"}, "Exportado y copiado a %d proyecto(s) de Godot" % len(rep["copied_to"]))
        return {"FINISHED"}


def load_hand():
    """Las funciones de a_mano.py (pasar, hornear, medir)."""
    ruta = generator_file("a_mano.py")
    scope = {"__name__": "a_mano", "__file__": ruta}
    with open(ruta, encoding="utf-8") as fh:
        exec(compile(fh.read(), ruta, "exec"), scope)
    return scope


class PERSONAJE_OT_hand_edit(bpy.types.Operator):
    bl_idname = "personaje.hand_edit"
    bl_label = "Editar"
    bl_description = "Muestra el rig de control con la acción <clip>-control en modo pose: se anima moviendo los controles (pies, rodillas, cadera, torso, brazos) y la malla los sigue"
    clip: bpy.props.StringProperty()

    def execute(self, context):
        hand = load_hand()
        game, control = hand["rigs"]()
        action = bpy.data.actions.get(self.clip + hand["SUFFIX"])
        if action is None:
            self.report({"WARNING"}, "Falta %s%s: pasarlo primero con a_mano.py" % (self.clip, hand["SUFFIX"]))
            return {"CANCELLED"}
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        hand["set_modes"](control)
        hand["assign"](control, action)
        hand["follow"](game, 1)
        control.hide_set(False)
        control.show_in_front = True
        for o in context.view_layer.objects:
            o.select_set(o == control)
        context.view_layer.objects.active = control
        bpy.ops.object.mode_set(mode="POSE")
        if context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        scene = context.scene
        scene.frame_start, scene.frame_end = 0, int(action.frame_end) - 1
        # lo que se mueva queda guardado como pose sin apretar I, y la línea de tiempo muestra las
        # poses de todas las manijas aunque no haya ninguna seleccionada
        scene.tool_settings.use_keyframe_insert_auto = True
        for area in context.screen.areas:
            for space in area.spaces:
                if space.type == "DOPESHEET_EDITOR":
                    space.dopesheet.show_only_selected = False
            area.tag_redraw()
        keys = sorted({round(k.co.x) for fc in hand["channels"](action) for k in fc.keyframe_points
                       if not fc.data_path.startswith('pose.bones["root"]')})
        scene.frame_set(keys[0] if keys else 0)
        self.report({"INFO"}, "Listo para editar: cuadro %d. Clic en una manija, G mueve, R gira; queda guardado solo" % scene.frame_current)
        return {"FINISHED"}


class PERSONAJE_OT_hand_bake(bpy.types.Operator):
    bl_idname = "personaje.hand_bake"
    bl_label = "Hornear y ver"
    bl_description = "Pasa lo editado en el rig de control al esqueleto del juego y lo muestra como se va a exportar (Exportar a Godot también lo hornea)"
    clip: bpy.props.StringProperty()

    def execute(self, context):
        hand = load_hand()
        game, control = hand["rigs"]()
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        hand["hornear"](self.clip)
        hand["follow"](game, 0)
        LOCO["show_action"](game, self.clip)
        self.report({"INFO"}, "Horneado %s: así se exporta" % self.clip)
        return {"FINISHED"}


class PERSONAJE_PT_loco(bpy.types.Panel):
    bl_label = "Locomoción"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Animación"

    def draw(self, context):
        lay = self.layout
        loco = context.scene.personaje_loco
        lay.label(text="Personaje: " + LOCO["CHARACTER"]["name"], icon="ARMATURE_DATA")
        lay.prop(loco, "gait", expand=True)

        row = lay.row(align=True)
        for suffix, text in (("-loop", "Ciclo"), ("-start", "Arranque"), ("-stop", "Frenada")):
            row.operator("personaje.loco_show", text=text).action = loco.gait + suffix
        row.operator("personaje.loco_show", text="Giro").action = loco.gait + "-pivot"
        row = lay.row(align=True)
        row.operator("personaje.loco_show", text="Reposo").action = "idle-loop"
        row.operator("personaje.loco_show", text="Atrás").action = "jog-back-loop"
        row.operator("personaje.loco_show", text="Izquierda").action = "strafe-left-loop"
        row.operator("personaje.loco_show", text="Derecha").action = "strafe-right-loop"

        hand_clips = LOCO["CHARACTER"].get("a_mano", [])
        if hand_clips:
            box = lay.box()
            box.label(text="A mano (el generador no los pisa)", icon="HAND")
            game = bpy.data.objects[LOCO["RIG_NAME"]]
            if game.get("seguir_rig_de_control"):
                box.label(text="Editando: la malla sigue a las manijas", icon="CHECKMARK")
            else:
                box.label(text="La malla NO sigue a las manijas: apretá Editar", icon="ERROR")
            for clip in hand_clips:
                row = box.row(align=True)
                row.label(text=clip)
                row.operator("personaje.hand_edit", text="Editar", icon="POSE_HLT").clip = clip
                row.operator("personaje.hand_bake", text="Hornear y ver", icon="PLAY").clip = clip

        box = lay.box()
        box.label(text="Velocidades")
        col = box.column(align=True)
        for _, key, *_rest in controls("speeds"):
            col.prop(loco.speeds, key, slider=True)

        box = lay.box()
        box.label(text="Estilo (las tres marchas)")
        col = box.column(align=True)
        for _, key, *_rest in controls("style"):
            col.prop(loco.style, key, slider=True)

        rep = STATE["report"].get(loco.gait)
        if rep and "steps_per_minute" in rep:
            box = lay.box()
            box.label(text="Lo que se deduce para esta marcha")
            col = box.column(align=True)
            col.label(text="%d pasos por minuto, ciclo de %d cuadros" % (rep["steps_per_minute"], rep["frames"]))
            col.label(text="Zancada %.2f m, pie en el suelo %d %% del ciclo" % (rep["stride_m"], round(rep["ground_time"] * 100)))
            col.label(text="Rebote %.1f cm, inclinación %.0f°" % (rep["bounce_cm"], rep["lean_deg"]))
            if rep["hips_drop_cm"] > 6:
                col.label(text="Va agachado %.0f cm: bajar Zancada" % rep["hips_drop_cm"], icon="ERROR")

        row = lay.row(align=True)
        row.operator("personaje.loco_save", icon="FILE_TICK")
        row.operator("personaje.loco_revert", icon="LOOP_BACK")
        if setup_from_props(context.scene) != STATE["saved"]:
            lay.label(text="Hay cambios sin guardar", icon="INFO")
            lay.label(text="Guardar antes de exportar")
        lay.operator("personaje.loco_export", icon="EXPORT")
        lay.operator("personaje.loco_defaults", icon="FILE_REFRESH")


def on_gait(self, context):
    if not STATE["loading"]:
        refresh(context.scene)


def register():
    load_generator()
    speeds = build_group("PersonajeLocoSpeeds", "speeds")
    style = build_group("PersonajeLocoStyle", "style")
    holder = type("PersonajeLocoProps", (bpy.types.PropertyGroup,), {"__annotations__": {
        "gait": bpy.props.EnumProperty(name="Marcha", items=GAIT_ITEMS, default="jog", update=on_gait),
        "speeds": bpy.props.PointerProperty(type=speeds),
        "style": bpy.props.PointerProperty(type=style),
    }})
    operators = (PERSONAJE_OT_loco_save, PERSONAJE_OT_loco_revert, PERSONAJE_OT_loco_defaults, PERSONAJE_OT_loco_show, PERSONAJE_OT_loco_export,
                 PERSONAJE_OT_hand_edit, PERSONAJE_OT_hand_bake, PERSONAJE_PT_loco)
    old_names = [c.__name__ for c in reversed(operators)] + ["PersonajeLocoProps", "PersonajeLocoStyle", "PersonajeLocoSpeeds"]
    for name in old_names:                       # volver a ejecutar el archivo reemplaza el panel anterior
        old = getattr(bpy.types, name, None)
        if old is not None:
            bpy.utils.unregister_class(old)
    for cls in (speeds, style, holder) + operators:
        bpy.utils.register_class(cls)
    bpy.types.Scene.personaje_loco = bpy.props.PointerProperty(type=holder)


register()
props_from_setup(bpy.context.scene, LOCO["load_setup"]())
STATE["saved"] = setup_from_props(bpy.context.scene)
