LEG = [
    {"id": "R00", "name": "reference_sheet", "runner": "python", "script": "reference_sheet", "check": "reference"},
    {"id": "S01", "name": "scene", "runner": "blender", "action": "scene", "check": "scene"},
    {"id": "S02", "name": "cylinder", "runner": "blender", "action": "cylinder", "check": "cylinder"},
    {"id": "S03", "name": "fit_ankle_and_lower_shin", "runner": "blender", "action": "fit_cylinder", "check": "rings", "rings": 2},
    {"id": "S04", "name": "extrude_calf_peak", "runner": "blender", "action": "extrude", "label": "calf_peak", "check": "rings", "rings": 3},
    {"id": "S05", "name": "extrude_below_knee", "runner": "blender", "action": "extrude", "label": "below_knee", "check": "rings", "rings": 4},
    {"id": "S06", "name": "extrude_knee", "runner": "blender", "action": "extrude", "label": "knee", "check": "rings", "rings": 5},
    {"id": "S07", "name": "extrude_above_knee", "runner": "blender", "action": "extrude", "label": "above_knee", "check": "rings", "rings": 6},
    {"id": "S08", "name": "extrude_mid_thigh", "runner": "blender", "action": "extrude", "label": "mid_thigh", "check": "rings", "rings": 7},
    {"id": "S09", "name": "extrude_groin_crease", "runner": "blender", "action": "extrude", "label": "groin_crease", "check": "rings", "rings": 8},
    {"id": "S10", "name": "knee_loop_cuts", "runner": "blender", "action": "knee_loop_cuts", "check": "knee_loop_cuts"},
    {"id": "S11", "name": "knee_side_merge", "runner": "blender", "action": "knee_side_merge", "check": "knee_side_merge"},
    {"id": "S12", "name": "final_review", "runner": "blender", "action": "final_review", "check": "final"},
]

BODY_SPEC = {"id": "R00", "name": "body_spec", "runner": "python", "script": "body_spec", "check": "body_spec"}
SCENE = {"id": "S01", "name": "scene", "runner": "blender", "action": "scene", "check": "scene"}

PELVIS = [
    BODY_SPEC,
    SCENE,
    {"id": "S02", "name": "half_cylinder", "runner": "blender", "action": "half_cylinder", "check": "start_cylinder"},
    {"id": "S03", "name": "fit_waist_and_hip", "runner": "blender", "action": "fit_first_rings", "check": "rings", "rings": 2},
    {"id": "S04", "name": "extrude_leg_loop", "runner": "blender", "action": "extrude", "label": "leg_loop", "check": "rings", "rings": 3},
    {"id": "S05", "name": "bridge_leg_hole", "runner": "blender", "action": "bridge_leg_hole", "check": "leg_hole"},
    {"id": "S06", "name": "final_review", "runner": "blender", "action": "final_review", "check": "final"},
]

TORSO = [
    BODY_SPEC,
    SCENE,
    {"id": "S02", "name": "half_cylinder", "runner": "blender", "action": "half_cylinder", "check": "start_cylinder"},
    {"id": "S03", "name": "fit_waist_and_rib", "runner": "blender", "action": "fit_first_rings", "check": "rings", "rings": 2},
    {"id": "S04", "name": "extrude_chest", "runner": "blender", "action": "extrude", "label": "chest", "check": "rings", "rings": 3},
    {"id": "S05", "name": "extrude_axilla", "runner": "blender", "action": "extrude", "label": "axilla", "check": "rings", "rings": 4},
    {"id": "S06", "name": "extrude_shoulder", "runner": "blender", "action": "extrude", "label": "shoulder", "check": "rings", "rings": 5},
    {"id": "S07", "name": "extrude_neck_base", "runner": "blender", "action": "extrude", "label": "neck_base", "check": "rings", "rings": 6},
    {"id": "S08", "name": "extrude_neck_top", "runner": "blender", "action": "extrude", "label": "neck_top", "check": "rings", "rings": 7},
    {"id": "S09", "name": "open_shoulder", "runner": "blender", "action": "open_shoulder", "label": "deltoid_cap", "check": "shoulder_loop"},
    {"id": "S10", "name": "extrude_deltoid", "runner": "blender", "action": "extrude_shoulder", "label": "deltoid", "check": "shoulder_loop"},
    {"id": "S11", "name": "extrude_armpit_ring", "runner": "blender", "action": "extrude_shoulder", "label": "armpit", "check": "arm_hole"},
    {"id": "S12", "name": "final_review", "runner": "blender", "action": "final_review", "check": "final"},
]

ARM = [
    BODY_SPEC,
    SCENE,
    {"id": "S02", "name": "cylinder", "runner": "blender", "action": "full_cylinder", "check": "start_cylinder"},
    {"id": "S03", "name": "fit_armpit_and_biceps", "runner": "blender", "action": "fit_first_rings", "check": "rings", "rings": 2},
    {"id": "S04", "name": "extrude_above_elbow", "runner": "blender", "action": "extrude", "label": "above_elbow", "check": "rings", "rings": 3},
    {"id": "S05", "name": "extrude_elbow", "runner": "blender", "action": "extrude", "label": "elbow", "check": "rings", "rings": 4},
    {"id": "S06", "name": "extrude_below_elbow", "runner": "blender", "action": "extrude", "label": "below_elbow", "check": "rings", "rings": 5},
    {"id": "S07", "name": "extrude_forearm", "runner": "blender", "action": "extrude", "label": "forearm", "check": "rings", "rings": 6},
    {"id": "S08", "name": "extrude_wrist", "runner": "blender", "action": "extrude", "label": "wrist", "check": "rings", "rings": 7},
    {"id": "S09", "name": "elbow_loop_cuts", "runner": "blender", "action": "joint_loop_cuts", "check": "joint_loop_cuts"},
    {"id": "S10", "name": "elbow_side_merge", "runner": "blender", "action": "joint_side_merge", "check": "joint_side_merge"},
    {"id": "S11", "name": "final_review", "runner": "blender", "action": "final_review", "check": "final"},
]

FOOT = [
    {"id": "R00", "name": "foot_spec", "runner": "python", "script": "foot_spec", "check": "foot_spec"},
    SCENE,
    {"id": "S02", "name": "drop_heel", "runner": "blender", "action": "drop_heel", "check": "foot_heel"},
    {"id": "S03", "name": "turn_to_midfoot", "runner": "blender", "action": "turn_forward", "label": "midfoot", "check": "foot_ring"},
    {"id": "S04", "name": "extrude_ball", "runner": "blender", "action": "extrude_foot", "label": "ball", "check": "foot_ring"},
    {"id": "S05", "name": "extrude_toes", "runner": "blender", "action": "extrude_foot", "label": "toes", "check": "foot_ring"},
    {"id": "S06", "name": "close_sole_and_toes", "runner": "blender", "action": "close_foot", "check": "foot_closed"},
    {"id": "S07", "name": "final_review", "runner": "blender", "action": "final_review", "check": "foot_final"},
]

PIPELINES = {"leg": LEG, "pelvis": PELVIS, "torso": TORSO, "arm": ARM, "foot": FOOT}


def steps_for(case):
    return PIPELINES[case.get("part", "leg")]


def step_by_id(steps, step_id):
    for step in steps:
        if step["id"] == step_id:
            return step
    raise KeyError(f"unknown step {step_id}")


def previous_step(steps, step_id):
    ids = [step["id"] for step in steps]
    position = ids.index(step_id)
    return steps[position - 1] if position > 0 else None
