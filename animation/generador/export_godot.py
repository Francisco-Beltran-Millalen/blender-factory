"""Exporta un personaje con sus animaciones de locomoción para Godot.

Se ejecuta dentro de Blender con el .blend del personaje abierto (botón
«Exportar a Godot» del panel), o sin ventana:
    blender -b personajes/goblin/goblin_v11.blend --python generador/export_godot.py

Escribe, en la carpeta `export/` del personaje:

- `<nombre>.glb`: malla, esqueleto y una animación por pista NLA (idle-loop,
  walk-loop, walk-start...). Las `ref_*` no tienen pista, así que no salen.
  Godot marca como cíclicas las que terminan en `-loop`.
- `<nombre>_locomotion.json`: de cada marcha, cuánto dura el ciclo, cuánto
  avanza y a qué velocidad. Godot lo necesita para mezclar las marchas según
  la velocidad sin que los pies resbalen.
- `<nombre>_blades.json`: si el personaje lleva un arma, dónde está su filo
  (de la guarda a la punta) en cada cuadro de los clips de
  `clips_con_filo` (`personaje.json`), en ejes de Godot y desde el origen
  del personaje. El juego choca la espada con esto.
- `<nombre>_markers.json`: los marcadores de cada clip que los tiene (las
  fases de un ataque, `espada_2h_nombres.py`), en cuadros desde el primero.
  glTF no lleva marcadores: el addon `clip_markers` de Godot los lee al
  importar el glb y el dominio del juego los lee de aquí.

Después copia los archivos a cada carpeta listada en el
`export_targets.json` del personaje (los proyectos de Godot que lo usan),
para no tener que copiarlos a mano tras cada ajuste, y el addon
`godot/addons/clip_markers` a la carpeta `addons/` de su proyecto. Una ruta
relativa se toma desde la raíz de `animation/`. Un destino con `fuera` recibe
su propio glb sin esos clips ni los objetos con esos nombres (ver
`read_targets`). Un arma con `filo_clips` se sigue sólo en los clips que calzan.

No cambia nada en el .blend: la selección, la acción activa y las pistas se
restauran.
"""
import fnmatch
import json
import os
import shutil

import bpy
from mathutils import Vector

FPS = 60
ADDON = "clip_markers"
CONTACT_M = 0.012   # la base de los dedos a menos de esto de su altura de reposo: el juego da el pie por apoyado


def plant_frame(rig, action):
    """Cuadro del ciclo en que el juego ve pisar al pie izquierdo (su punta baja a CONTACT_M). Las frenadas y los
    giros empiezan donde el talón toca, unos cuadros antes; el juego entra a ellos así de corrido (12-dic)."""
    rig.animation_data.action = action
    if rig.animation_data.action_slot is None:
        rig.animation_data.action_slot = action.slots[0]
    toes = rig.pose.bones["LeftToes"]
    rest = (rig.matrix_world @ toes.bone.head_local).z
    last = int(action.frame_end)
    down = []
    for f in range(last):
        bpy.context.scene.frame_set(f)
        down.append((rig.matrix_world @ toes.head).z < rest + CONTACT_M)
    rig.animation_data.action = None
    return next(f for f in range(last) if down[f] and not down[f - 1])


def godot_axes(v):
    """De Blender (Z arriba, -Y adelante del personaje) a Godot (Y arriba), como lo hace el exportador con export_yup."""
    return [round(v.x, 5), round(v.z, 5), round(-v.y, 5)]


def blade_tracks(rig, patterns):
    """El filo de cada arma hija del esqueleto (las que guardan `filo_desde_y` y `filo_hasta_y`), cuadro a cuadro, en
    los clips que calzan con `patterns`, medido desde el origen del personaje. El juego choca la espada con esto: la
    animación manda el arco (17-dic)."""
    weapons = [o for o in rig.children if "filo_desde_y" in o]
    if not weapons:
        return None
    clips = {}
    for track in rig.animation_data.nla_tracks:
        if not any(fnmatch.fnmatch(track.name, p) for p in patterns):
            continue
        action = track.strips[0].action
        rig.animation_data.action = action
        if rig.animation_data.action_slot is None:
            rig.animation_data.action_slot = action.slots[0]
        clip = {}
        for weapon in weapons:
            if not fnmatch.fnmatch(track.name, weapon.get("filo_clips", "*")):
                continue
            base, tip = [], []
            for f in range(int(action.frame_end) + 1):
                bpy.context.scene.frame_set(f)
                to_rig = rig.matrix_world.inverted() @ weapon.matrix_world
                base.append(godot_axes(to_rig @ Vector((0.0, weapon["filo_desde_y"], 0.0))))
                tip.append(godot_axes(to_rig @ Vector((0.0, weapon["filo_hasta_y"], 0.0))))
            clip[weapon.name] = {"base": base, "tip": tip}
        clips[track.name] = clip
        rig.animation_data.action = None
    return {"fps": FPS, "clips": clips}


def clip_markers(rig):
    """Los marcadores de las acciones que salen, por clip con el nombre que le da Godot (sin `-loop`)."""
    clips = {}
    for track in rig.animation_data.nla_tracks:
        action = track.strips[0].action if len(track.strips) else None
        if action and len(action.pose_markers):
            first = int(action.frame_range[0])
            clips[track.name.removesuffix("-loop")] = {m.name: m.frame - first for m in action.pose_markers}
    return {"fps": FPS, "clips": clips}


def write_clip_table(folder, name, kind, table, leave_out):
    """Una tabla por clip (`<nombre>_<kind>.json`) con sólo los clips que se quedan: los mismos que su glb."""
    kept = {clip: row for clip, row in table["clips"].items()
            if not any(fnmatch.fnmatch(clip, p) or fnmatch.fnmatch(clip + "-loop", p) for p in leave_out)}
    with open(os.path.join(folder, "%s_%s.json" % (name, kind)), "w", encoding="utf-8") as fh:
        json.dump(dict(table, clips=kept), fh, separators=(",", ":"))
        fh.write("\n")


def copy_addon(target):
    """El addon que pone los marcadores al importar, en el proyecto de Godot que contiene `target`."""
    source = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "godot", "addons", ADDON))
    project = target
    while not os.path.exists(os.path.join(project, "project.godot")):
        parent = os.path.dirname(project)
        if parent == project:
            return None
        project = parent
    destination = os.path.join(project, "addons", ADDON)
    if os.path.normpath(destination) != source:
        shutil.copytree(source, destination, dirs_exist_ok=True)
    return destination


def write_glb(path, rig, leave_out, guides):
    """Escribe el glb con todas las pistas NLA menos las que calzan con `leave_out` (patrones como `climb-*`). El
    exportador no se salta las pistas silenciadas: las de fuera se quitan mientras exporta y se vuelven a poner.
    Salen sólo los huesos que deforman y las `guides` (`huesos_guia` de `personaje.json`, como el Root del root
    motion): las sondas de los correctivos sólo mueven drivers dentro de Blender y triplicaban el glb (20-dic). Las
    guías se marcan como que deforman mientras exporta; no tienen grupo en la malla, así que no la mueven."""
    tracks = rig.animation_data.nla_tracks
    removed = []
    for track in list(tracks):
        if any(fnmatch.fnmatch(track.name, p) for p in leave_out):
            removed.append((track.name, track.strips[0].action, track.mute))
            tracks.remove(track)
    marked = [rig.data.bones[b] for b in guides if not rig.data.bones[b].use_deform]
    for bone in marked:
        bone.use_deform = True
    try:
        bpy.ops.export_scene.gltf(
            filepath=path, export_format="GLB", use_selection=True,
            export_animations=True, export_animation_mode="NLA_TRACKS",
            export_force_sampling=True, export_optimize_animation_size=False,
            # export_apply aplica el Mirror (la malla se modela por mitades); el Armature lo deja fuera solo
            export_skins=True, export_yup=True, export_apply=True, export_def_bones=True,
        )
    finally:
        for bone in marked:
            bone.use_deform = False
        for name, action, mute in removed:
            track = tracks.new()
            track.name = name
            track.strips.new(name, 0, action)
            track.mute = mute


def export_godot():
    # El generador sabe dónde vive el personaje y da las cifras de cada marcha con los controles guardados.
    generator = {"LOCOMOTION_AUTORUN": False}
    ruta = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador", "locomotion.py"))
    with open(ruta, encoding="utf-8") as fh:
        exec(compile(fh.read(), ruta, "exec"), generator)
    character = generator["CHARACTER"]
    name = character["name"]
    # el exportador pasa los cuadros a segundos con los fps de la escena: tienen que ser los del generador
    bpy.context.scene.render.fps, bpy.context.scene.render.fps_base = generator["FPS"], 1.0
    following = bpy.data.objects[character["rig"]].get("seguir_rig_de_control", 0)
    # los clips retocados a mano se hornean desde el rig de control al esqueleto del juego antes de exportar
    if character.get("a_mano"):
        ruta_mano = os.path.join(os.path.dirname(ruta), "a_mano.py")
        hand = {"__name__": "a_mano", "__file__": ruta_mano}
        with open(ruta_mano, encoding="utf-8") as fh:
            exec(compile(fh.read(), ruta_mano, "exec"), hand)
        # un ciclo de marcha retocado a mano dura lo que diga su marcha, con su «tempo» (ver locomotion.retime)
        gaits = generator["gait_table"]()
        for clip in character["a_mano"]:
            gait = gaits.get(clip.removesuffix("-loop"))
            print("A_MANO horneado", hand["hornear"](clip, frames=gait["frames"] if gait else None))
        # clips que son otro recorrido al revés, después de hornearlo; "inclinar": grados que se suman al torso desde
        # la columna. El goblin ya no lo usa: inclinar desde la columna no lleva el peso atrás, y su `jog-back` lo
        # genera `locomotion.backward_clip`, con la pelvis inclinada y la cadera detrás de los pies
        for into, spec in character.get("invertidos", {}).items():
            print("INVERTIDO", hand["invertir"](spec["de"], into, generator["LOCK_LEFT_LANDS"], lean=spec.get("inclinar", 0.0)))

    folder = generator["character_path"]("export")
    os.makedirs(folder, exist_ok=True)
    glb = os.path.join(folder, name + ".glb")
    view = bpy.context.view_layer
    rig = bpy.data.objects[character["rig"]]
    ad = rig.animation_data
    targets = read_targets(generator["character_path"]("export_targets.json"))
    keep = dict(mode=bpy.context.mode, active=view.objects.active, selected=[o for o in view.objects if o.select_get()],
                action=ad.action, frame=bpy.context.scene.frame_current)
    if keep["mode"] != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    # un objeto oculto no se exporta con use_selection (GoblinRig está oculto desde la v12): se muestra mientras dura
    hidden = [o for o in view.objects if o.name in character["export_objects"] and o.hide_get()]
    for o in hidden:
        o.hide_set(False)
    # si se estaba editando a mano, el esqueleto sigue al rig de control: se suelta mientras se exporta
    rig["seguir_rig_de_control"] = 0
    rig.update_tag()
    view.update()
    try:
        for o in view.objects:
            o.select_set(o.name in character["export_objects"])
        view.objects.active = rig
        ad.action = None                 # con una acción activa el exportador la sumaría como animación aparte
        plants = {gait: plant_frame(rig, bpy.data.actions[gait + "-loop"]) for gait in generator["gait_table"]()}
        blades = blade_tracks(rig, character.get("clips_con_filo", []))
        markers = clip_markers(rig)
        write_glb(glb, rig, [], character.get("huesos_guia", []))
        # un juego que pide sólo algunos clips recibe su propio glb, sin los clips ni los objetos de fuera
        for target, leave_out in targets:
            if leave_out and os.path.isdir(target):
                for o in view.objects:
                    o.select_set(o.name in character["export_objects"]
                                 and not any(fnmatch.fnmatch(o.name, p) for p in leave_out))
                write_glb(os.path.join(target, name + ".glb"), rig, leave_out, character.get("huesos_guia", []))
    finally:
        ad.action = keep["action"]
        if ad.action and ad.action_slot is None:
            ad.action_slot = ad.action.slots[0]
        for o in view.objects:
            o.select_set(o in keep["selected"])
        for o in hidden:
            o.hide_set(True)
        view.objects.active = keep["active"]
        if keep["mode"] == "POSE":
            bpy.ops.object.mode_set(mode="POSE")
        rig["seguir_rig_de_control"] = following
        rig.update_tag()
        bpy.context.scene.frame_set(keep["frame"])

    info = {"fps": FPS, "gaits": {}}
    for gait, g in generator["gait_table"]().items():
        info["gaits"][gait] = {
            # nombres como quedan en Godot: al importar le quita el sufijo "-loop" a las cíclicas
            "loop": gait, "start": gait + "-start",
            "stop": gait + "-stop",            # frenada que sale con el pie izquierdo adelante (fase 0 del ciclo)
            "stop_mirrored": gait + "-stop-r",   # y con el derecho adelante (fase 0.5)
            "cycle_seconds": g["cycle_seconds"],         # duración real del ciclo (dos pasos)
            "stride_m": g["stride_m"],                   # metros que avanza en un ciclo
            "speed_m_s": g["speed_m_s"],
            "plant_seconds": round(plants[gait] / FPS, 4),   # del cuadro 0 del ciclo a que el juego ve pisar el pie
        }
    # perfil de frenada y de giro de cada marcha, y los ciclos hacia atrás y de lado
    extra = generator["transition_table"]()
    for gait, values in extra["gaits"].items():
        info["gaits"][gait].update(values)
    info["directions"] = extra["directions"]
    side = os.path.join(folder, name + "_locomotion.json")
    with open(side, "w", encoding="utf-8") as fh:
        json.dump(info, fh, indent=2)
        fh.write("\n")
    tables = {"markers": markers, **({"blades": blades} if blades else {})}
    for kind, table in tables.items():
        write_clip_table(folder, name, kind, table, [])
    copied, missing = [], []
    for target, leave_out in targets:
        if os.path.isdir(target):
            for f in [side] if leave_out else [glb, side]:
                shutil.copy2(f, target)
            for kind, table in tables.items():
                write_clip_table(target, name, kind, table, leave_out)
            copy_addon(target)
            copied.append(target)
        else:
            missing.append(target)
    return {"glb": glb, "info": side, "tracks": [t.name for t in ad.nla_tracks], "copied_to": copied, "missing_targets": missing}


def read_targets(path):
    """Cada destino es una carpeta (recibe todo) o {"carpeta": ..., "fuera": ["climb-*", ...]}: un juego que deja
    fuera los clips de prueba del laboratorio. Una ruta relativa se toma desde la raíz de `animation/`."""
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        entries = json.load(fh)
    targets = []
    for entry in entries:
        folder, leave_out = (entry, []) if isinstance(entry, str) else (entry["carpeta"], entry["fuera"])
        if not os.path.isabs(folder):
            folder = os.path.normpath(os.path.join(os.path.dirname(path), "..", "..", folder))
        targets.append((folder, leave_out))
    return targets


EXPORT_REPORT = export_godot()
