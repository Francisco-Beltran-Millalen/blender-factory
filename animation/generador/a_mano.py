"""Animaciones retocadas a mano sobre el rig de control.

El generador escribe cada animación hueso por hueso, con una clave por cuadro: sirve de primera
versión, pero así no se puede retocar. Este archivo:

- `pasar`: copia una animación generada al rig de control (pies con cinemática inversa, rodilla con
  su objetivo, cadera, torso, pecho, cuello, cabeza, orejas y brazos en FK) y deja sólo poses clave.
  La acción del rig de control se llama `<clip>-control`.
- `hornear`: escribe lo que haya en `<clip>-control` en la acción `<clip>` del esqueleto del juego,
  que es la que se exporta.
- `medir`: cuánto se apartan los huesos del juego moviéndose con el rig de control respecto de la
  acción `<clip>` (centímetros), cuadro por cuadro.

    blender -b personajes/goblin/goblin_v14.blend --python generador/a_mano.py -- pasar walk-loop 4 3
    blender -b personajes/goblin/goblin_v14.blend --python generador/a_mano.py -- medir walk-loop
    blender -b personajes/goblin/goblin_v14.blend --python generador/a_mano.py -- hornear walk-loop

`pasar` recibe cada cuántos cuadros va una pose clave y el primer cuadro con pose (por defecto 4 y
0). Sin ventana no guarda el .blend: agregar `--python-expr "import bpy; bpy.ops.wm.save_mainfile()"`.

`personaje.json` lista en `a_mano` los clips cuyo original pasó a ser `<clip>-control`: el generador
ya no los reescribe y el exportador los hornea antes de exportar.
"""
import json
import math
import os
import sys

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix

SOFT = {"__name__": "soft_ik", "__file__": os.path.join(os.path.dirname(os.path.abspath(__file__)), "soft_ik.py")}
with open(SOFT["__file__"], encoding="utf-8") as _fh:
    exec(compile(_fh.read(), SOFT["__file__"], "exec"), SOFT)
SOFT_IK_M = SOFT["SOFTNESS_M"]   # ver soft_ik.py; 0 = como antes, la pierna se estira hasta el final
ABSORB_M = SOFT["ABSORB_M"]
ROOT_BONE = "Root"                # lleva el avance del juego (root motion): el cuerpo baja, la raíz no
GAIT_DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", "marcha_reznick.json")
GAIT_LEG_M = 0.91                 # largo de pierna medio de las personas de GAIT_DATA
SURGE = {"walk-loop": ("walk_s1", 1.0)}   # clip -> (condición de GAIT_DATA, ganancia); ver `surge`
FOLLOW = "seguir_rig_de_control"
SUFFIX = "-control"
POLE_AHEAD = 0.35            # metros delante de la rodilla a los que va su objetivo
PLANTED_M = 0.01             # tobillo y dedos a menos de esto de su altura de reposo: pie apoyado
TOLERANCE_M = 0.01           # cuánto puede apartarse una manija del original entre poses
LEVER_M = 0.15               # largo con que se pasa una rotación a distancia (el de un pie)
EXTRA_POSES = 12             # cuántas poses intermedias puede agregar como mucho
# Con la pierna casi estirada, 5 mm menos de distancia entre cadera y tobillo doblan la rodilla 15°:
# el cuerpo y los pies se pasan con 5 veces más exigencia (2 mm) o la rodilla se traba y salta.
STRICT = {'pose.bones["torso"].location': 5.0, 'pose.bones["foot_ik.L"].location': 5.0,
          'pose.bones["foot_ik.R"].location': 5.0}
HELPER = "JUEGO-"            # prefijo de los huesos de enlace del rig de control (ver rig/construir_rig_control.py)
TURN_ONLY = {"hips", "chest", "neck", "head", "shoulder", "toe", "extra0", "extra1",
             "upper_arm_fk", "forearm_fk", "hand_fk", "foot_heel_ik"}
LEG_ROOTS ={"LeftUpperLeg": "LeftLowerLeg", "RightUpperLeg": "RightLowerLeg"}
LEG_JOINTS = set(LEG_ROOTS.values())
LEG_FEET = {"LeftUpperLeg": "LeftFoot", "RightUpperLeg": "RightFoot"}


def _follows():
    pairs = [("root", "Root"), ("torso", "Hips"), ("hips", "Hips"), ("chest", "Chest"), ("neck", "Neck"),
             ("head", "Head"), ("extra0", "LeftEar1"), ("extra0.001", "LeftEar2"), ("extra1", "RightEar1"),
             ("extra1.001", "RightEar2")]
    for side, name in (("L", "Left"), ("R", "Right")):
        pairs += [("shoulder." + side, name + "Shoulder"), ("upper_arm_fk." + side, name + "UpperArm"),
                  ("forearm_fk." + side, name + "LowerArm"), ("hand_fk." + side, name + "Hand"),
                  ("foot_ik." + side, name + "Foot"), ("toe." + side, name + "Toes")]
    return pairs


# manija del rig de control -> hueso del juego que tiene que copiar (en orden: padres primero)
FOLLOWS = _follows()
# objetivo de la rodilla -> (muslo, pierna, pie) del juego
POLES = {"thigh_ik_target.L": ("LeftUpperLeg", "LeftLowerLeg", "LeftFoot"),
         "thigh_ik_target.R": ("RightUpperLeg", "RightLowerLeg", "RightFoot")}


def character():
    folder = os.path.dirname(bpy.data.filepath)
    with open(os.path.join(folder, "personaje.json"), encoding="utf-8") as fh:
        return json.load(fh)


def rigs():
    data = character()
    game = bpy.data.objects[data["rig"]]
    return game, bpy.data.objects[data.get("control", data["rig"].replace("Rig", "Control"))]


def assign(ob, action):
    ad = ob.animation_data or ob.animation_data_create()
    ad.action = action
    if action is not None and ad.action_slot is None:
        ad.action_slot = action.slots[0] if len(action.slots) else action.slots.new(id_type="OBJECT", name=ob.name)


def follow(game, value):
    """El interruptor del esqueleto del juego; Blender no recalcula las restricciones hasta que se le pide."""
    game[FOLLOW] = value
    game.update_tag()
    bpy.context.view_layer.update()


def world(ob, bone):
    return ob.matrix_world @ ob.pose.bones[bone].matrix


def set_modes(control):
    """Brazos en FK (se copian hueso por hueso) y piernas en IK con objetivo de rodilla, sin estirarse:
    el juego no escala huesos, y una pierna estirada se exportaría con su largo de siempre."""
    for side in ("L", "R"):
        control.pose.bones["upper_arm_parent." + side]["IK_FK"] = 1.0
        legs = control.pose.bones["thigh_parent." + side]
        legs["IK_FK"] = 0.0
        legs["pole_vector"] = True
        legs["IK_Stretch"] = 0.0
    lock_proportions(control)
    control.update_tag()
    bpy.context.view_layer.update()


def lock_proportions(control):
    """Que mover una manija no pueda deformar al goblin, porque el juego no estira ni escala huesos.

    Se esconden las manijas que no se usan: las Tweak, que mueven un hueso fuera de su lugar; la FK de
    las piernas y la IK de los brazos, que están apagadas. Ninguna manija escala. Las que giran una
    articulación (cadera, pecho, cuello, cabeza, hombros, brazos, dedos del pie, orejas) sólo giran.
    Se mueven con G sólo root, torso (todo el cuerpo), foot_ik, foot_spin_ik y los objetivos de rodilla."""
    for coll in control.data.collections_all:
        if "(Tweak)" in coll.name or coll.name.startswith("Leg.") and "(FK)" in coll.name \
                or coll.name.startswith("Arm.") and "(IK)" in coll.name:
            coll.is_visible = False
    for pb in control.pose.bones:
        pb.lock_scale = (True, True, True)
        if pb.name.split(".")[0] in TURN_ONLY:
            pb.lock_location = (True, True, True)


def offsets(game, control):
    """En reposo, dónde está cada manija respecto del hueso del juego que copia."""
    keep = game.animation_data.action if game.animation_data else None
    assign(game, None)
    assign(control, None)
    for ob in (game, control):
        for pb in ob.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
    follow(game, 0)
    bpy.context.view_layer.update()
    found = {c: world(game, g).inverted() @ world(control, c) for c, g in FOLLOWS}
    assign(game, keep)
    return found


def pole(game, bones):
    hip, knee, ankle = (world(game, b).translation for b in bones)
    line = ankle - hip
    along = hip + line * ((knee - hip).dot(line) / line.length_squared)
    return knee + (knee - along).normalized() * POLE_AHEAD


def key_bone(pb, frame):
    pb.keyframe_insert("location", frame=frame, group=pb.name)
    rotation = "rotation_quaternion" if pb.rotation_mode == "QUATERNION" else "rotation_euler"
    pb.keyframe_insert(rotation, frame=frame, group=pb.name)


def snap(game, control, found, frame):
    """Pone cada manija donde hace falta para que el juego quede como su acción en ese cuadro."""
    bpy.context.scene.frame_set(frame)
    targets = {g: world(game, g) for _, g in FOLLOWS}
    poles = {c: pole(game, bones) for c, bones in POLES.items()}
    inverse = control.matrix_world.inverted()
    for c, g in FOLLOWS:
        control.pose.bones[c].matrix = inverse @ targets[g] @ found[c]
        bpy.context.view_layer.update()
    for c, at in poles.items():
        pb = control.pose.bones[c]
        m = pb.matrix.copy()
        m.translation = inverse @ at
        pb.matrix = m
        bpy.context.view_layer.update()


def channels(action):
    return anim_utils.action_ensure_channelbag_for_slot(action, action.slots[0]).fcurves


def thin(action, keep, last, planted, budget=EXTRA_POSES):
    """Deja las poses clave y hace el ciclo continuo; `Root` queda recto del primer al último cuadro.

    Donde las poses pedidas se apartan más de `TOLERANCE_M` del original (lo que en animación se llama
    un intermedio o *breakdown*: al pisar, al despegar) agrega otra pose, hasta `budget` más.
    """
    curves = list(channels(action))
    dense = continuous({fc: [fc.evaluate(f) for f in range(last + 1)] for fc in curves})
    keys = sorted(keep)
    for _ in range(budget + 1):
        for fc in curves:
            rebuild(fc, dense[fc], keys, last, planted)
        frame, error = worst(curves, dense, keys, last)
        if error < TOLERANCE_M:
            break
        keys = sorted(set(keys) | {frame})
    return keys


def rebuild(fc, values, keys, last, planted):
    """La curva con claves sólo en `keys`. La primera se repite un ciclo después: el modificador de
    ciclos toma como período lo que va de la primera a la última clave. Entre dos poses con el pie
    apoyado la curva del pie va recta, para que retroceda parejo respecto del cuerpo (en el mundo queda
    quieto) y no resbale."""
    root = fc.data_path.startswith('pose.bones["root"]')
    frames = [0, last] if root else keys + [keys[0] + last]
    points = fc.keyframe_points
    points.clear()
    points.add(len(frames))
    co = []
    for f in frames:
        co += [float(f), values[f if root else f % last]]
    points.foreach_set("co", co)
    side = foot_side(fc.data_path)
    for i, k in enumerate(points):
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
        following = frames[i + 1] if i + 1 < len(frames) else None
        on_ground = side and following is not None and all(
            f % last in planted[side] for f in range(frames[i], following + 1))
        k.interpolation = "LINEAR" if root or on_ground else "BEZIER"
    if not root and not any(m.type == "CYCLES" for m in fc.modifiers):
        fc.modifiers.new("CYCLES")
    fc.update()


def worst(curves, dense, keys, last):
    """El cuadro en que alguna manija más se aparta del original: metros de posición, y la rotación
    como el arco que recorre a `LEVER_M` del hueso."""
    best = (keys[0], 0.0)
    for f in range(keys[0], keys[0] + last):
        moved = {}
        for fc in curves:
            if fc.data_path.startswith('pose.bones["root"]'):
                continue
            diff = fc.evaluate(f) - dense[fc][f % last]
            weight = 2.0 * LEVER_M if fc.data_path.endswith("rotation_quaternion") else STRICT.get(fc.data_path, 1.0)
            moved[fc.data_path] = moved.get(fc.data_path, 0.0) + (weight * diff) ** 2
        error = max(moved.values()) ** 0.5
        if error > best[1]:
            best = (f, error)
    return best


def continuous(dense):
    """Una misma rotación tiene dos cuaterniones opuestos; si se alternan, la interpolación da la vuelta larga."""
    groups = {}
    for fc in dense:
        if fc.data_path.endswith("rotation_quaternion"):
            groups.setdefault(fc.data_path, {})[fc.array_index] = fc
    for parts in groups.values():
        if len(parts) != 4:
            continue
        for f in range(1, len(dense[parts[0]])):
            if sum(dense[parts[j]][f] * dense[parts[j]][f - 1] for j in range(4)) < 0:
                for j in range(4):
                    dense[parts[j]][f] = -dense[parts[j]][f]
    return dense


def foot_side(path):
    for side in ("L", "R"):
        if '"foot_ik.%s"' % side in path or '"toe.%s"' % side in path:
            return side
    return None


def planted_frames(game, last):
    """Cuadros en que tobillo y dedos de cada pie están a su altura de reposo (pie plano en el suelo)."""
    rest = {b.name: (game.matrix_world @ b.head_local).z for b in game.data.bones}
    found = {"L": set(), "R": set()}
    for frame in range(last + 1):
        bpy.context.scene.frame_set(frame)
        for side, name in (("L", "Left"), ("R", "Right")):
            if all(world(game, name + part).translation.z - rest[name + part] < PLANTED_M for part in ("Foot", "Toes")):
                found[side].add(frame % last)
    return found


def pasar(clip, every=4, first=0):
    game, control = rigs()
    source = bpy.data.actions[clip]
    last = int(source.frame_end)
    set_modes(control)
    found = offsets(game, control)
    name = clip + SUFFIX
    old = bpy.data.actions.get(name)
    if old is not None:
        bpy.data.actions.remove(old)
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    action.slots.new(id_type="OBJECT", name=control.name)
    assign(control, action)
    assign(game, source)
    follow(game, 0)
    planted = planted_frames(game, last)
    handles = [c for c, _ in FOLLOWS] + list(POLES)
    for frame in range(last + 1):
        snap(game, control, found, frame)
        for c in handles:
            key_bone(control.pose.bones[c], frame)
    keep = list(range(first, first + last, every))
    poses = thin(action, keep, last, planted)
    action.use_frame_range = True
    action.frame_start, action.frame_end = 0, last
    action.use_cyclic = source.use_cyclic
    return dict(clip=name, frames=last, poses=poses, breakdowns=sorted(set(poses) - set(keep)))


def sample(game, frames, bones):
    out = []
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        out.append({b: world(game, b).translation.copy() for b in bones})
    return out


def medir(clip):
    game, control = rigs()
    assign(game, bpy.data.actions[clip])
    assign(control, bpy.data.actions[clip + SUFFIX])
    last = int(bpy.data.actions[clip].frame_end)
    bones = [b.name for b in game.data.bones]
    follow(game, 0)
    before = sample(game, range(last + 1), bones)
    follow(game, 1)
    after = sample(game, range(last + 1), bones)
    follow(game, 0)
    worst = {b: max((a[b] - c[b]).length for a, c in zip(before, after)) for b in bones}
    for b in sorted(worst, key=worst.get, reverse=True)[:8]:
        print("A_MANO medir %-14s hasta %.2f cm" % (b, worst[b] * 100))
    return worst


def hornear(clip, into=None, frames=None):
    """Escribe en la acción `<clip>` del juego, con una clave por cuadro, la pose del rig de control.

    No se copia tal cual: los huesos que deforman en Rigify se estiran y se comprimen (la pierna hasta
    un 4 %) y el juego no escala huesos. De cada hueso de enlace se toma sólo hacia dónde apunta, y
    cada pierna se resuelve de nuevo con los largos del juego: el tobillo cae donde lo dejó el rig de
    control y la rodilla en su mismo plano.

    Con `frames`, el clip del juego dura esos cuadros: el rig de control se muestrea entre sus cuadros, como si se
    reprodujera más rápido o más lento (el «tempo» de la marcha en locomotion.py, 11-dic)."""
    game, control = rigs()
    target = bpy.data.actions[clip] if into is None else comparison(game, into)
    source = bpy.data.actions[clip + SUFFIX]
    span = int(source.frame_end)
    last = span if frames is None else int(frames)

    def goto(frame):
        t = frame * span / last
        bpy.context.scene.frame_set(int(t), subframe=t - int(t))

    assign(control, source)
    assign(game, None)
    follow(game, 0)
    # solo los huesos con enlace en el rig de control; los correctivos (medio giro, axila) los mueven sus
    # restricciones y drivers, y el exportador los hornea al muestrear
    bones = sorted((pb for pb in game.pose.bones if HELPER + pb.name in control.pose.bones),
                   key=lambda pb: len(pb.parent_recursive))
    quats = {pb.name: [] for pb in bones}
    locs = {pb.name: [] for pb in bones}
    legs = []
    ahead = surge(game, clip, last)
    for frame in range(last + 1):
        goto(frame)
        link = links(game, control, bones)
        shift(game, link, ahead[frame], 0.0)
        legs.append((pelvis_drop(game, link, signed=True), leg_geometry(game, link)))
    drops = absorb(legs, clip.endswith("-loop"))
    for frame in range(last + 1):
        goto(frame)
        pose_from_control(game, control, bones, drops[frame], ahead[frame])
        for pb in bones:
            q = pb.matrix_basis.to_quaternion()
            if quats[pb.name] and quats[pb.name][-1].dot(q) < 0:
                q.negate()
            quats[pb.name].append(q)
            locs[pb.name].append(pb.matrix_basis.translation.copy())
    curves = channels(target)
    for fc in list(curves):
        curves.remove(fc)
    for name, values in quats.items():
        game.pose.bones[name].rotation_mode = "QUATERNION"
        for i in range(4):
            write(curves, 'pose.bones["%s"].rotation_quaternion' % name, i, name, [q[i] for q in values])
        for i in range(3):
            write(curves, 'pose.bones["%s"].location' % name, i, name, [v[i] for v in locs[name]])
    for pb in bones:
        pb.matrix_basis = Matrix.Identity(4)
    assign(game, target)
    target.use_frame_range = True
    target.frame_start, target.frame_end = 0, last
    if into is not None:
        track_for(game, target)
    fit_strips(game, target, last)
    return dict(clip=clip, frames=last)


def leaned(game, rows, last, lean):
    """Las rotaciones de columna, pecho y cabeza con el torso inclinado `lean` grados más (negativo = atrás),
    mitad en la columna y mitad en el pecho; la cabeza conserva su orientación, así la mirada no cambia."""
    bones = game.pose.bones
    spine, chest, head = bones["Spine"], bones["Chest"], bones["Head"]
    half = Matrix.Rotation(math.radians(lean / 2), 4, "X")
    found = {name: [] for name in ("Spine", "Chest", "Head")}
    for f in range(last + 1):
        bpy.context.scene.frame_set(f)
        look = head.matrix.to_3x3()
        for pb in (spine, chest):
            pivot = Matrix.Translation(pb.head)
            pb.matrix = pivot @ half @ pivot.inverted() @ pb.matrix
            bpy.context.view_layer.update()
        head.matrix = Matrix.Translation(head.matrix.translation) @ look.to_4x4()
        bpy.context.view_layer.update()
        for pb in (spine, chest, head):
            found[pb.name].append(pb.rotation_quaternion.copy())
    out = {}
    for key in rows:
        path, index, _ = key
        for name, quats in found.items():
            if path == 'pose.bones["%s"].rotation_quaternion' % name:
                out[key] = [q[index] for q in quats]
    return out


def invertir(clip, into, lands=0.09, contact_m=0.012, lean=0.0):
    """Escribe en `into` el ciclo `clip` recorrido al revés (11-dic: caminar hacia atrás es `walk` invertido;
    el generado aparte se veía roto). `lean`: grados que se suman a la inclinación del torso (ver `leaned`);
    al revés el trote quedaba echado hacia adelante, y hacia atrás el cuerpo va inclinado hacia atrás.

    `Root` lleva el avance: su parte que crece cuadro a cuadro cambia de signo (retrocede lo mismo que avanzaba)
    y el resto se invierte como los demás. El ciclo se corre para que el pie izquierdo pise en la fase `lands`,
    como en `walk`: el juego mezcla estos clips sincronizados por fase (ver LOCK_LEFT_LANDS en locomotion.py).
    Pisar = la base de los dedos baja a menos de `contact_m` de su altura de reposo, como lo detecta el juego."""
    game, _ = rigs()
    source = bpy.data.actions[clip]
    last = int(source.frame_end)
    target = comparison(game, into)
    dense = {}
    for fc in channels(source):
        values = [fc.evaluate(f) for f in range(last + 1)]
        dense[(fc.data_path, fc.array_index, fc.group.name if fc.group else "")] = values

    def reversed_from(shift):
        out = {}
        for key, values in dense.items():
            rate = (values[last] - values[0]) / last
            cyc = [v - rate * f for f, v in enumerate(values)]
            out[key] = [cyc[(last - f - shift) % last] - rate * f for f in range(last + 1)]
        return out

    def write_all(rows):
        curves = channels(target)
        for fc in list(curves):
            curves.remove(fc)
        for (path, index, group), values in rows.items():
            write(curves, path, index, group, values)
        target.use_frame_range = True
        target.frame_start, target.frame_end = 0, last

    write_all(reversed_from(0))
    assign(game, target)
    toes = game.pose.bones["LeftToes"]
    rest = (game.matrix_world @ toes.bone.head_local).z
    down = []
    for f in range(last):
        bpy.context.scene.frame_set(f)
        down.append((game.matrix_world @ toes.head).z < rest + contact_m)
    land = next(f for f in range(last) if down[f] and not down[f - 1])
    shift = (land - round(lands * last)) % last
    rows = reversed_from(shift)
    if lean:
        write_all(rows)
        rows.update(leaned(game, rows, last, lean))
    write_all(rows)
    if not any(s.action == target for t in game.animation_data.nla_tracks for s in t.strips):
        track_for(game, target)
    fit_strips(game, target, last)
    assign(game, None)
    return dict(clip=into, source=clip, frames=last, shift=shift)


def fit_strips(game, action, last):
    """Las pistas NLA que usan la acción toman su largo nuevo: se exporta la pista, y con el largo viejo el ciclo
    quedaba cortado (el paso ×1,1 de `walk` pasó de 32 a 35 cuadros y Godot recibía 32, 11-dic)."""
    for track in game.animation_data.nla_tracks:
        for strip in track.strips:
            if strip.action == action and (strip.action_frame_start, strip.action_frame_end) != (0, last):
                strip.action_frame_start, strip.action_frame_end = 0, last
                strip.scale, strip.repeat = 1.0, 1.0
                strip.frame_end_ui = strip.frame_start + last


def comparison(game, name):
    """Una acción aparte para exportar una variante al lado del original (su pista NLA la pone `track_for`)."""
    action = bpy.data.actions.get(name) or bpy.data.actions.new(name)
    if not len(action.slots):
        action.slots.new(id_type="OBJECT", name=game.name)
    return action


def track_for(game, action):
    ad = game.animation_data or game.animation_data_create()
    for track in list(ad.nla_tracks):
        if track.name == action.name:
            ad.nla_tracks.remove(track)
    track = ad.nla_tracks.new()
    track.name = action.name
    track.strips.new(action.name, 0, action)
    track.mute = True


def links(game, control, bones):
    inverse = game.matrix_world.inverted()
    return {pb.name: inverse @ world(control, HELPER + pb.name) for pb in bones}


def pose_from_control(game, control, bones, drop=None, ahead=0.0):
    """Pone el esqueleto del juego como el rig de control en el cuadro actual (ver `hornear`); el cuerpo, menos los
    pies, va `ahead` metros adelante y baja `drop` (sin dar, lo que pida el soft IK en este cuadro)."""
    link = links(game, control, bones)
    shift(game, link, ahead, 0.0)
    if drop is None:
        drop = pelvis_drop(game, link)
    shift(game, link, 0.0, drop)
    for pb in bones:
        if pb.name in LEG_JOINTS:
            continue
        if pb.name in LEG_ROOTS:
            place_leg(game, pb, link)
            continue
        m = rotation_of(link[pb.name])
        m.translation = link[pb.name].translation
        pb.matrix = m
        bpy.context.view_layer.update()


def shift(game, link, ahead, drop):
    """Mueve el cuerpo (todo menos la raíz y los pies) `ahead` metros adelante (−Y) y `drop` abajo."""
    if not ahead and not drop:
        return
    planted = {ROOT_BONE} | set(LEG_FEET.values()) | {
        b.name for f in LEG_FEET.values() for b in game.pose.bones[f].children_recursive}
    for name, m in link.items():
        if name not in planted:
            t = m.translation.copy()
            t.y -= ahead
            t.z -= drop
            m.translation = t


def surge(game, clip, last):
    """El empujón: cuánto va el cuerpo adelante o atrás de un avance parejo en cada cuadro.

    Una persona no avanza a velocidad pareja: frena a mitad del apoyo, cuando la cadera pasa sobre el pie, y acelera
    cuando la pierna de atrás empuja y los dos pies están en el suelo (en GAIT_DATA, a 1 m/s, entre 0,88 y 1,19 m/s).
    Sale la curva medida de la pelvis, escalada por el largo de pierna (semejanza dinámica) y por la ganancia de
    `SURGE`; el cuadro 0 es un apoyo de talón, como en los datos. Los pies y la raíz no se mueven."""
    if clip not in SURGE:
        return [0.0] * (last + 1)
    condition, gain = SURGE[clip]
    with open(GAIT_DATA, encoding="utf-8") as fh:
        curve = json.load(fh)["conditions"][condition]["pelvis_fwd_m"]
    hips = game.data.bones["Hips"].head_local.z
    scale = gain * hips / GAIT_LEG_M
    n = len(curve) - 1
    out = []
    for frame in range(last + 1):
        x = (frame / last) * n
        i = min(int(x), n - 1)
        out.append(scale * (curve[i] + (curve[i + 1] - curve[i]) * (x - i)))
    return out


def leg_geometry(game, link):
    return [(link[thigh].translation.copy(), link[foot].translation.copy(), game.pose.bones[thigh].bone.length,
             game.pose.bones[LEG_ROOTS[thigh]].bone.length) for thigh, foot in LEG_FEET.items()]


def knees(geometry, drop):
    return [SOFT["knee_deg"](((hip.x - a.x) ** 2 + (hip.y - a.y) ** 2 + (hip.z - drop - a.z) ** 2) ** 0.5, up, lo)
            for hip, a, up, lo in geometry]


def absorb(legs, loop):
    """La cadera amortigua (ver soft_ik.py): cuánto baja el cuerpo en cada cuadro para que la rodilla casi estirada y
    la cadera cambien de velocidad lo más parejo posible, sin bajar menos de lo que pide el soft IK ni más de
    `ABSORB_M` sobre eso, y con el cuerpo tirando a quedar `RAISE_M` más alto (con fuerza `RAISE_WEIGHT`). Busca
    cuadro por cuadro, con pasos cada vez más finos."""
    low = [max(need, -ABSORB_M) for need, _ in legs]
    high = [max(need, 0.0) + ABSORB_M for need, _ in legs]
    drops = [max(need, 0.0) for need, _ in legs]
    n = len(legs) - 1 if loop else len(legs)
    raw = [knees(geo, d) for d, (_, geo) in zip(drops, legs)]
    counted = [[k < SOFT["BENT_DEG"] for k in ks] for ks in raw]
    cache = [knees(geo, d) for d, (_, geo) in zip(drops, legs)]

    def at(f):
        return f % n if loop else min(max(f, 0), len(legs) - 1)

    def local(f):
        c = 0.0
        for g in (f - 1, f, f + 1):
            a, b, e = at(g - 1), at(g), at(g + 1)
            for leg in range(len(cache[b])):
                if counted[b][leg]:
                    c += (cache[a][leg] - 2 * cache[b][leg] + cache[e][leg]) ** 2
            c += SOFT["HIPS_WEIGHT"] * ((drops[a] - 2 * drops[b] + drops[e]) * 1000.0) ** 2
        return c + SOFT["RAISE_WEIGHT"] * ((drops[at(f)] + SOFT["RAISE_M"]) * 1000.0) ** 2

    step = 0.004
    while step > 0.00005:
        moved = True
        while moved:
            moved = False
            for f in range(n):
                best, keep = local(f), drops[f]
                for d in (keep - step, keep + step):
                    if low[f] <= d <= high[f]:
                        drops[f], cache[f] = d, knees(legs[f][1], d)
                        if local(f) < best - 1e-9:
                            best, keep, moved = local(f), d, True
                drops[f], cache[f] = keep, knees(legs[f][1], keep)
        step /= 2
    if loop:
        drops[-1] = drops[0]
    return drops


def pelvis_drop(game, link, signed=False):
    """Cuánto bajar todo el cuerpo (menos los pies) para que ninguna pierna pase de la distancia que le da el soft
    IK (soft_ik.py): la rodilla se dobla igual de suave que con soft IK y los pies quedan donde estaban. Con
    `signed`, si las dos piernas tienen holgura, cuánto podría subir (negativo) antes de entrar en la zona suave."""
    drop = None
    for thigh, foot in LEG_FEET.items():
        total = game.pose.bones[thigh].bone.length + game.pose.bones[LEG_ROOTS[thigh]].bone.length
        v = link[thigh].translation - link[foot].translation
        start = total - SOFT_IK_M
        r = SOFT["soft_reach"](v.length, total, SOFT_IK_M) if v.length > start else start
        flat = v.x * v.x + v.y * v.y
        if r * r > flat:
            here = v.z - (r * r - flat) ** 0.5
            drop = here if drop is None else max(drop, here)
    drop = 0.0 if drop is None else drop
    return drop if signed else max(drop, 0.0)


def rotation_of(m):
    return m.to_3x3().normalized().to_4x4()


def place_leg(game, thigh, link):
    shin = game.pose.bones[LEG_ROOTS[thigh.name]]
    hip = thigh.matrix.translation.copy()
    ankle = link[LEG_FEET[thigh.name]].translation
    knee_hint = link[shin.name].translation
    upper, lower = thigh.bone.length, shin.bone.length
    reach = ankle - hip
    d = min(reach.length, (upper + lower) * 0.99999)
    axis = reach.normalized()
    a = (upper * upper - lower * lower + d * d) / (2 * d)
    h = max(upper * upper - a * a, 0.0) ** 0.5
    side = (knee_hint - hip) - axis * (knee_hint - hip).dot(axis)
    knee = hip + axis * a + side.normalized() * h
    for pb, head, tail in ((thigh, hip, knee), (shin, knee, ankle)):
        pb.matrix = aim(rotation_of(link[pb.name]), head, tail)
        bpy.context.view_layer.update()


def aim(m, head, tail):
    """La rotación de `m` girada lo justo para que su eje Y vaya de `head` a `tail`."""
    y = (tail - head).normalized()
    turn = m.col[1].xyz.rotation_difference(y).to_matrix().to_4x4()
    out = turn @ m
    out.translation = head
    return out


def write(curves, path, index, group, values):
    fc = curves.new(path, index=index, group_name=group)
    fc.keyframe_points.add(len(values))
    co = []
    for i, v in enumerate(values):
        co += [float(i), v]
    fc.keyframe_points.foreach_set("co", co)
    for k in fc.keyframe_points:
        k.interpolation = "LINEAR"
    fc.update()


def main(argv):
    if "--" not in argv:
        return
    args = argv[argv.index("--") + 1:]
    if not args:
        return
    command, clip, rest = args[0], args[1], args[2:]
    if command == "pasar":
        print("A_MANO", pasar(clip, *(int(v) for v in rest)))
    elif command == "medir":
        medir(clip)
    elif command == "hornear":
        print("A_MANO", hornear(clip))


if __name__ == "__main__":
    main(sys.argv)
