"""Panel para ajustar a mano las marchas del goblin con deslizadores.

Se ejecuta dentro de Blender con el .blend del goblin abierto (pestaña Scripting,
abrir este archivo y pulsar ▶, o el texto `abrir_panel.py` que ya trae el .blend).
Aparece en la vista 3D: tecla N, pestaña «Goblin».

- Cada deslizador es un número de `gaits.json`. Al moverlo se regenera el ciclo
  de esa marcha y se ve de inmediato (mejor con la animación reproduciéndose).
- «Guardar» escribe `gaits.json` y regenera todo (ciclos, arranques y frenadas).
- «Descartar» vuelve a lo que dice `gaits.json`.
Dejar el puntero quieto sobre un deslizador muestra qué hace.
"""
import os

import bpy

LOCO = {"LOCOMOTION_AUTORUN": False}
STATE = {"loading": False, "report": {}}
GAIT_NAMES = (("walk", "Caminar", ""), ("jog", "Trotar", ""), ("run", "Correr", ""))


def tools_dir():
    return os.path.join(os.path.dirname(bpy.data.filepath), "tools")


def load_generator():
    with open(os.path.join(tools_dir(), "goblin_locomotion.py"), encoding="utf-8") as fh:
        exec(compile(fh.read(), "goblin_locomotion.py", "exec"), LOCO)


def props_to_dict(p):
    g = {}
    for key, *_ in LOCO["PARAMS"]:
        v = getattr(p, key)
        g[key] = v if isinstance(v, (bool, int)) else round(v, 4)
    return g


def dict_to_props(g, p):
    for key, *_ in LOCO["PARAMS"]:
        if key in g:
            setattr(p, key, type(getattr(p, key))(g[key]))


def all_from_props(scene):
    return {name: props_to_dict(getattr(scene.goblin_loco, name)) for name, *_ in GAIT_NAMES}


def load_into_props(scene):
    STATE["loading"] = True
    try:
        for name, g in LOCO["load_gaits"]().items():
            dict_to_props(g, getattr(scene.goblin_loco, name))
    finally:
        STATE["loading"] = False


def on_change(self, context):
    """Se movió un deslizador: regenerar el ciclo de esa marcha y mostrarlo."""
    if STATE["loading"]:
        return
    name = self.path_from_id().rsplit(".", 1)[-1]
    STATE["report"][name] = LOCO["update_loop"](name, props_to_dict(self))


def on_gait(self, context):
    if not STATE["loading"]:
        LOCO["show_action"](bpy.data.objects[LOCO["RIG_NAME"]], self.gait + "-loop")


def build_gait_props():
    ann = {}
    for key, group, label, lo, hi, tip in LOCO["PARAMS"]:
        if key == "flight":
            ann[key] = bpy.props.BoolProperty(name=label, description=tip, update=on_change)
        elif key == "frames":
            ann[key] = bpy.props.IntProperty(name=label, description=tip, min=lo, max=hi, update=on_change)
        else:
            fine = hi <= 1.5                       # metros y fracciones: pasos chicos; grados: de a uno
            ann[key] = bpy.props.FloatProperty(name=label, description=tip, min=lo, max=hi, update=on_change,
                                               precision=3 if fine else 1, step=0.5 if fine else 100)
    return type("GoblinGaitProps", (bpy.types.PropertyGroup,), {"__annotations__": ann})


class GOBLIN_OT_loco_save(bpy.types.Operator):
    bl_idname = "goblin.loco_save"
    bl_label = "Guardar"
    bl_description = "Escribe estos números en gaits.json y regenera todas las animaciones (ciclos, arranques y frenadas)"

    def execute(self, context):
        LOCO["save_gaits"](all_from_props(context.scene))
        STATE["saved"] = all_from_props(context.scene)
        rep = LOCO["generate"](context.scene.goblin_loco.gait + "-loop")
        for name, *_ in GAIT_NAMES:
            STATE["report"][name] = rep[name + "-loop"]
        self.report({"INFO"}, "Guardado en gaits.json; animaciones regeneradas. Falta guardar el .blend (Ctrl+S)")
        return {"FINISHED"}


class GOBLIN_OT_loco_revert(bpy.types.Operator):
    bl_idname = "goblin.loco_revert"
    bl_label = "Descartar"
    bl_description = "Vuelve a los números guardados en gaits.json y regenera las animaciones"

    def execute(self, context):
        refresh_saved(context.scene)
        rep = LOCO["generate"](context.scene.goblin_loco.gait + "-loop")
        for name, *_ in GAIT_NAMES:
            STATE["report"][name] = rep[name + "-loop"]
        return {"FINISHED"}


class GOBLIN_OT_loco_show(bpy.types.Operator):
    bl_idname = "goblin.loco_show"
    bl_label = "Ver animación"
    bl_description = "Pone esta animación en el goblin para reproducirla"
    action: bpy.props.StringProperty()

    def execute(self, context):
        if self.action not in bpy.data.actions:
            self.report({"WARNING"}, "No existe " + self.action)
            return {"CANCELLED"}
        LOCO["show_action"](bpy.data.objects[LOCO["RIG_NAME"]], self.action)
        return {"FINISHED"}


class GOBLIN_OT_loco_export(bpy.types.Operator):
    bl_idname = "goblin.loco_export"
    bl_label = "Exportar a Godot"
    bl_description = "Escribe export/goblin.glb y export/goblin_locomotion.json con las animaciones tal como están ahora, y los copia a los proyectos de Godot de export_targets.json"

    def execute(self, context):
        ruta = os.path.join(tools_dir(), "export_godot.py")
        scope = {}
        with open(ruta, encoding="utf-8") as fh:
            exec(compile(fh.read(), ruta, "exec"), scope)
        rep = scope["EXPORT_REPORT"]
        if rep["missing_targets"]:
            self.report({"WARNING"}, "Exportado, pero no existe la carpeta de destino: " + ", ".join(rep["missing_targets"]))
        else:
            self.report({"INFO"}, "Exportado y copiado a %d proyecto(s) de Godot" % len(rep["copied_to"]))
        return {"FINISHED"}


class GOBLIN_PT_loco(bpy.types.Panel):
    bl_label = "Locomoción del goblin"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Goblin"

    def draw(self, context):
        lay = self.layout
        loco = context.scene.goblin_loco
        lay.prop(loco, "gait", expand=True)
        p = getattr(loco, loco.gait)

        row = lay.row(align=True)
        for suffix, text in (("-loop", "Ciclo"), ("-start", "Arranque"), ("-stop", "Frenada")):
            row.operator("goblin.loco_show", text=text).action = loco.gait + suffix
        row.operator("goblin.loco_show", text="Reposo").action = "idle-loop"

        col = lay.column(align=True)
        col.label(text="Velocidad: %.2f m/s" % (p.stride / (p.frames / LOCO["FPS"])))
        rep = STATE["report"].get(loco.gait)
        if rep:
            col.label(text="Cadera baja %.1f cm para alcanzar el suelo" % rep["hips_drop_cm"])
            if rep["hips_drop_cm"] > 6:
                col.label(text="Agachado a la fuerza: apoyo muy largo", icon="ERROR")
                col.label(text="Bajar «Tiempo en el suelo», «Zancada»")
                col.label(text="o «Apoyo adelante»")

        row = lay.row(align=True)
        row.operator("goblin.loco_save", icon="FILE_TICK")
        row.operator("goblin.loco_revert", icon="LOOP_BACK")
        if all_from_props(context.scene) != STATE.get("saved"):
            lay.label(text="Hay cambios sin guardar en gaits.json", icon="INFO")
            lay.label(text="Guardar antes de exportar")
        lay.operator("goblin.loco_export", icon="EXPORT")

        group = None
        for key, grp, label, lo, hi, tip in LOCO["PARAMS"]:
            if grp != group:
                group = grp
                box = lay.box()
                box.label(text=grp)
                col = box.column(align=True)
            if key in ("frames", "flight"):
                col.prop(p, key)
            else:
                col.prop(p, key, slider=True)


def register():
    load_generator()
    gait_props = build_gait_props()
    holder = type("GoblinLocoProps", (bpy.types.PropertyGroup,), {"__annotations__": {
        "gait": bpy.props.EnumProperty(name="Marcha", items=GAIT_NAMES, default="jog", update=on_gait),
        "walk": bpy.props.PointerProperty(type=gait_props),
        "jog": bpy.props.PointerProperty(type=gait_props),
        "run": bpy.props.PointerProperty(type=gait_props),
    }})
    classes = (gait_props, holder, GOBLIN_OT_loco_save, GOBLIN_OT_loco_revert, GOBLIN_OT_loco_show, GOBLIN_OT_loco_export, GOBLIN_PT_loco)
    for name in ("GOBLIN_PT_loco", "GOBLIN_OT_loco_export", "GOBLIN_OT_loco_show", "GOBLIN_OT_loco_revert", "GOBLIN_OT_loco_save", "GoblinLocoProps", "GoblinGaitProps"):
        old = getattr(bpy.types, name, None)        # volver a ejecutar el archivo reemplaza el panel anterior
        if old is not None:
            bpy.utils.unregister_class(old)
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.goblin_loco = bpy.props.PointerProperty(type=holder)


def refresh_saved(scene):
    """Recuerda lo que hay en gaits.json, pasado por los deslizadores, para avisar cuando difieren."""
    load_into_props(scene)
    STATE["saved"] = all_from_props(scene)


register()
refresh_saved(bpy.context.scene)
