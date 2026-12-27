import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

REPO = Path(__file__).resolve().parents[1]
REFERENCIAS = REPO / "referencias"
KEVIN = REPO.parents[1] / "mount-and-blade-godot" / "reference" / "third_party" / "Human Melee Animations FREE" / "Animations" / "Male"
GOBLIN = REPO / "godot" / "laboratorio" / "goblin" / "goblin.glb"
OUTPUT = REPO / "godot" / "laboratorio" / "goblin" / "reference_timing.json"
CONTACT_SHARE = 0.03
SOLE_BAND = 0.04
SOLE_CONTACT = 0.015
SCUFF_SPEED = 0.3

RIGS = {
    "goblin": {"root": "Root", "hips": "Hips", "chest": "Chest", "head": "Head",
               "foot_l": "LeftFoot", "toe_l": "LeftToes", "foot_r": "RightFoot", "toe_r": "RightToes",
               "hand_r": "RightHand", "hand_l": "LeftHand"},
    "quaternius": {"root": "root", "hips": "pelvis", "chest": "spine_03", "head": "Head",
                   "foot_l": "foot_l", "toe_l": "ball_l", "foot_r": "foot_r", "toe_r": "ball_r",
                   "hand_r": "hand_r", "hand_l": "hand_l"},
    "kevin_iglesias": {"root": "B-root", "hips": "B-hips", "chest": "B-chest", "head": "B-head",
                       "foot_l": "B-foot.L", "toe_l": "B-toe.L", "foot_r": "B-foot.R", "toe_r": "B-toe.R",
                       "hand_r": "B-hand.R", "hand_l": "B-hand.L"},
}

GOBLIN_LOOPS = ["walk-loop", "jog-loop", "run-loop", "strafe-left-loop", "strafe-right-loop", "jog-back-loop"]
SAMPLE_FPS = 60
GOBLIN_ONCE = ["walk-start", "jog-start", "run-start", "jog-stop", "run-stop", "jog-pivot", "run-pivot",
               "roll", "attack-a", "attack-b", "attack-c"]
QUATERNIUS = {
    "UAL1_Standard_RM.glb": {"loops": ["Walk_Loop", "Jog_Fwd_Loop", "Sprint_Loop"],
                             "once": ["Roll", "Sword_Attack"]},
    "UAL2_Standard_RM.glb": {"loops": [],
                             "once": ["Sword_Regular_A", "Sword_Regular_A_Rec", "Sword_Regular_B",
                                      "Sword_Regular_B_Rec", "Sword_Regular_C", "Sword_Heavy_Combo",
                                      "Sword_Dash", "Shield_Dash", "Hit_Knockback"]},
}
KEVIN_LOOPS = [f"Movement/Run/RootMotion/HumanM@Run01_{d} [RM].fbx" for d in
               ["Forward", "ForwardLeft", "Left", "BackwardLeft", "Backward", "BackwardRight", "Right", "ForwardRight"]]
KEVIN_LOOPS += [f"Movement/Strafe/StrafeRun/RootMotion/HumanM@StrafeRun01_{d} [RM].fbx" for d in
                ["ForwardLeft", "Left", "BackwardLeft", "BackwardRight", "Right", "ForwardRight"]]
KEVIN_ONCE = ["Combat/1H/HumanM@Attack1H01_L.fbx", "Combat/1H/HumanM@Attack1H01_R.fbx",
              "Combat/Shield/HumanM@AttackShield01.fbx", "Combat/HumanM@CombatDamage01.fbx"]


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = SAMPLE_FPS
    bpy.context.scene.render.fps_base = 1.0
    if path.suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path))
    else:
        bpy.ops.import_scene.gltf(filepath=str(path))
    return [o for o in bpy.data.objects if o.type == "ARMATURE"][0]


def find_action(name):
    for action in bpy.data.actions:
        if action.name == name or action.name.endswith(f"|{name}") or f"|{name}|" in action.name:
            return action
    return bpy.data.actions[0] if len(bpy.data.actions) == 1 else None


def world(arm, bone, tail=False):
    pose = arm.pose.bones[bone]
    return arm.matrix_world @ (pose.tail if tail else pose.head)


def yaw_offset(arm, bone):
    pose = arm.pose.bones[bone]
    rest = arm.matrix_world.to_3x3() @ arm.data.bones[bone].matrix_local.to_3x3()
    posed = arm.matrix_world.to_3x3() @ pose.matrix.to_3x3()
    turn = (posed @ rest.inverted()).to_quaternion()
    return _wrap(2.0 * math.atan2(turn.z, turn.w))


def skins(arm):
    return [o for o in bpy.data.objects if o.type == "MESH"
            and any(m.type == "ARMATURE" and m.object == arm for m in o.modifiers)]


def sole_vertices(arm, rig):
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    picked = {"l": [], "r": []}
    floor = arm.matrix_world.translation.z
    band = SOLE_BAND * hip_height(arm, rig)
    for skin in skins(arm):
        names = {g.index: g.name for g in skin.vertex_groups}
        evaluated = skin.evaluated_get(depsgraph).to_mesh()
        for vertex, posed in zip(skin.data.vertices, evaluated.vertices):
            height = (skin.matrix_world @ posed.co).z - floor
            if height > band or not vertex.groups:
                continue
            top = max(vertex.groups, key=lambda g: g.weight)
            for side in ("l", "r"):
                if names.get(top.group) in (rig[f"foot_{side}"], rig[f"toe_{side}"]):
                    picked[side].append((skin, vertex.index, height))
        skin.evaluated_get(depsgraph).to_mesh_clear()
    if not picked["l"]:
        for side in ("l", "r"):
            for bone, tail in ((rig[f"foot_{side}"], False), (rig[f"toe_{side}"], False), (rig[f"toe_{side}"], True)):
                picked[side].append((bone, tail, world(arm, bone, tail).z - floor))
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.update()
    return picked


def sole_positions(arm, picked):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    meshes = {}
    out = {}
    for side, points in picked.items():
        row = []
        for source, key, rest in points:
            if isinstance(source, str):
                row.append((world(arm, source, key), rest))
                continue
            if source.name not in meshes:
                meshes[source.name] = (source, source.evaluated_get(depsgraph).to_mesh())
            row.append((source.matrix_world @ meshes[source.name][1].vertices[key].co, rest))
        out[side] = row
    for source, _ in meshes.values():
        source.evaluated_get(depsgraph).to_mesh_clear()
    return out


def hip_height(arm, rig):
    return (arm.matrix_world @ arm.data.bones[rig["hips"]].head_local).z


def sample(arm, action, rig, picked):
    arm.animation_data_create()
    arm.animation_data.action = action
    if hasattr(arm.animation_data, "action_slot") and action.slots:
        arm.animation_data.action_slot = action.slots[0]
    scene = bpy.context.scene
    start, end = (int(round(v)) for v in action.frame_range)
    frames = []
    for frame in range(start, end + 1):
        scene.frame_set(frame)
        entry = {"root": world(arm, rig["root"]), "hand_r": world(arm, rig["hand_r"]),
                 "hand_l": world(arm, rig["hand_l"])}
        root_yaw = yaw_offset(arm, rig["root"])
        for part in ("hips", "chest", "head"):
            entry[part] = math.degrees(_wrap(yaw_offset(arm, rig[part]) - root_yaw))
        for side in ("l", "r"):
            foot = world(arm, rig[f"foot_{side}"])
            toe = world(arm, rig[f"toe_{side}"])
            tip = world(arm, rig[f"toe_{side}"], tail=True)
            entry[f"low_{side}"] = min((foot, toe, tip), key=lambda v: v.z)
            entry[f"pitch_{side}"] = _pitch(toe - foot)
            entry[f"bend_{side}"] = math.degrees((toe - foot).angle(tip - toe, 0.0))
        for side, row in sole_positions(arm, picked).items():
            entry[f"sole_{side}"] = [(point, point.z - arm.matrix_world.translation.z - rest) for point, rest in row]
        frames.append(entry)
    return frames, scene.render.fps / scene.render.fps_base


def _wrap(angle):
    return (angle + math.pi) % (2.0 * math.pi) - math.pi


def _pitch(vector):
    return math.degrees(math.atan2(vector.z, Vector((vector.x, vector.y)).length))


def _span(values):
    return round(max(values) - min(values), 2)


def feet(frames, fps, hip):
    threshold = CONTACT_SHARE * hip
    result = {}
    for side in ("l", "r"):
        heights = [f[f"low_{side}"].z - f["root"].z for f in frames]
        down = [h < threshold for h in heights]
        slides = sole_slides(frames, fps, side, SOLE_CONTACT * hip)
        result[side] = {
            "lift_m": round(max(heights), 3),
            "lift_per_hip": round(max(heights) / hip, 3),
            "contact_share": round(sum(down) / len(down), 2),
            "ankle_pitch_span_deg": _span([f[f"pitch_{side}"] for f in frames]),
            "toe_bend_span_deg": _span([f[f"bend_{side}"] for f in frames]),
            "planted_slide_m_s": round(sum(slides) / len(slides), 3) if slides else None,
            "planted_slide_median_m_s": round(sorted(slides)[len(slides) // 2], 3) if slides else None,
            "planted_slide_peak_m_s": round(max(slides), 3) if slides else None,
            "scuff_m": round(sum(s for s in slides if s > SCUFF_SPEED) / fps, 3),
        }
    return result


def sole_slides(frames, fps, side, contact):
    slides = []
    for a, b in zip(frames, frames[1:]):
        steps = [Vector((pb.x - pa.x, pb.y - pa.y)).length * fps
                 for (pa, ha), (pb, hb) in zip(a[f"sole_{side}"], b[f"sole_{side}"])
                 if ha < contact and hb < contact]
        if steps:
            slides.append(sum(steps) / len(steps))
    return slides


def twist(frames):
    return {part: {"mean_deg": round(sum(f[part] for f in frames) / len(frames), 1),
                   "span_deg": _span([f[part] for f in frames])} for part in ("hips", "chest", "head")}


def measure(frames, fps, hip, loop):
    seconds = (len(frames) - 1) / fps
    travel = frames[-1]["root"] - frames[0]["root"]
    planar = Vector((travel.x, travel.y)).length
    entry = {"seconds": round(seconds, 3), "travel_m": round(planar, 3),
             "travel_per_hip": round(planar / hip, 3), "hip_height_m": round(hip, 3)}
    if seconds > 0:
        entry["speed_m_s"] = round(planar / seconds, 3)
    if loop:
        entry["feet"] = feet(frames, fps, hip)
        entry["twist"] = twist(frames)
    else:
        for hand in ("hand_r", "hand_l"):
            speeds = [((b[hand] - b["root"]) - (a[hand] - a["root"])).length * fps
                      for a, b in zip(frames, frames[1:])]
            peak = max(range(len(speeds)), key=speeds.__getitem__) if speeds else 0
            entry[f"{hand}_peak_s"] = round((peak + 0.5) / fps, 3)
            entry[f"{hand}_peak_m_s"] = round(speeds[peak], 2) if speeds else 0.0
    return entry


def measure_file(path, rig, loops, once, results):
    if not path.exists():
        results[path.name] = "missing"
        return
    arm = load(path)
    hip = hip_height(arm, rig)
    picked = sole_vertices(arm, rig)
    for name, loop in [(n, True) for n in loops] + [(n, False) for n in once]:
        action = find_action(name)
        if action is None:
            results[name] = "missing"
            continue
        frames, fps = sample(arm, action, rig, picked)
        results[name] = measure(frames, fps, hip, loop)


def main():
    out = {"source_note": "Measured by generador/reference_timing.py from the files named per section.",
           "contact_share_of_hip": CONTACT_SHARE, "goblin": {}, "quaternius": {}, "kevin_iglesias": {}}
    measure_file(GOBLIN, RIGS["goblin"], GOBLIN_LOOPS, GOBLIN_ONCE, out["goblin"])
    for file_name, clips in QUATERNIUS.items():
        path = next(REFERENCIAS.glob(f"*/Unreal-Godot/{file_name}"), REFERENCIAS / file_name)
        measure_file(path, RIGS["quaternius"], clips["loops"], clips["once"], out["quaternius"])
    for relative in KEVIN_LOOPS + KEVIN_ONCE:
        path = KEVIN / relative
        clip = {}
        measure_file(path, RIGS["kevin_iglesias"], [path.stem] if relative in KEVIN_LOOPS else [],
                     [] if relative in KEVIN_LOOPS else [path.stem], clip)
        out["kevin_iglesias"][path.stem.split("@")[-1]] = clip.get(path.stem, clip.get(path.name, "missing"))
    OUTPUT.write_text(json.dumps(out, indent=1) + "\n")
    print("WROTE", OUTPUT)


if __name__ == "__main__" or "--" in sys.argv:
    main()
