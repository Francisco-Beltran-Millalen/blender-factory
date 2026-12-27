class_name LabTuning
extends Resource

@export_group("Playback")
@export var animation_speed: float = 1.2
@export var locomotion_pace: float = 1.0
@export var locomotion_pace_step: float = 0.05

@export_group("Turning")
@export var turn_rate_deg_s: float = 360.0
@export var start_turn_rate_deg_s: float = 720.0
@export var lock_turn_rate_deg_s: float = 360.0

@export_group("Crossfades")
@export var start_xfade_s: float = 0.08
@export var loop_entry_xfade_s: float = 0.0
@export var stop_xfade_s: float = 0.1
@export var pivot_xfade_s: float = 0.08
@export var cancel_xfade_s: float = 0.1
@export var strafe_xfade_s: float = 0.2
@export var takeoff_xfade_s: float = 0.12
@export var fall_xfade_s: float = 0.15
@export var land_xfade_s: float = 0.12
@export var settle_xfade_s: float = 0.25
@export var leap_land_xfade_s: float = 0.04

@export_group("Jump")
@export var jump_height_m: float = 0.6
@export var jump_gravity_scale: float = 1.6
@export var jump_takeoff_s: float = 0.2
@export var air_accel_m_s2: float = 6.0
@export var air_turn_rate_deg_s: float = 360.0
@export var min_air_s: float = 0.1
@export var fall_pose_delay_s: float = 0.1

@export_group("Roll")
@export var roll_xfade_s: float = 0.08
@export var roll_recovered_s: float = 0.85

@export_group("Climb")
@export var climb_up_m_s: float = 0.9
@export var climb_side_m_s: float = 0.8
@export var climb_blend_per_s: float = 6.0
@export var climb_attach_dot: float = 0.7
@export var climb_reach_m: float = 0.6
@export var climb_gap_m: float = 0.3
@export var climb_settle_m_s: float = 1.5
@export var climb_chest_m: float = 1.0
@export var climb_head_m: float = 1.45
@export var climb_max_normal_y: float = 0.3
@export var climb_top_s: float = 0.5
@export var climb_top_forward_m: float = 0.6
@export var climb_xfade_s: float = 0.3
@export var climb_push_off_m_s: float = 2.0
@export var climb_regrab_s: float = 0.4

@export_group("Ground velocity")
@export var ground_accel_m_s2: float = 25.0
@export var ground_decel_m_s2: float = 40.0
@export var gait_change_m_s2: float = 7.0
@export var accel_ease: float = 0.6
@export var grip_m_s2: float = 26.0
@export var slide_skid_deg: float = 15.0
@export var skid_angle_deg: float = 120.0
@export var brake_skid_m_s: float = 1.5
@export var lock_speed_m_s: float = 3.0
@export var idle_speed_m_s: float = 0.15
@export var start_max_speed_m_s: float = 1.0
@export var strafe_blend_per_s: float = 12.0
@export var min_clip_rate: float = 0.35
@export var max_clip_rate: float = 1.8

@export_group("Pivots")
@export var pivot_dot: float = -0.6
@export var turn_abort_dot: float = 0.0
@export var pivot_window_cycles: float = 0.25
@export var max_turn_warp: float = 1.5

@export_group("Input")
@export var input_dead_zone: float = 0.2

@export_group("Layers")
@export var layer_blend_per_s: float = 6.0

@export_group("Foot on the floor")
@export var plant_height_m: float = 0.012
@export var foot_ik_influence: float = 1.0
@export var foot_ray_reach_m: float = 0.5
@export var foot_align_fade_m: float = 0.08
@export var heel_lift_range_m: float = 0.03
@export var hips_max_drop_m: float = 0.25

@export_group("Foot lock")
@export var foot_lock_max_m: float = 0.25
@export var foot_swing_min_s: float = 0.08
@export var foot_swing_max_s: float = 0.45
@export var foot_swing_initial_s: float = 0.15
@export var foot_swing_share: float = 0.7

@export_group("Settle step")
@export var settle_lock_m: float = 0.03
@export var settle_speed_m_s: float = 0.3
@export var settle_delay_s: float = 0.02
@export var settle_step_s: float = 0.15
@export var settle_lift_m: float = 0.05

@export_group("Body")
@export var max_angular_velocity_rad_s: float = 30.0

@export_group("Ears")
@export var ear_spring_influence: float = 1.0
@export var ear_tip_length_m: float = 0.1
@export var ear_stiffness: float = 2.5
@export var ear_drag: float = 0.4
@export var ear_gravity: float = 0.0

func locomotion_rate() -> float:
	return locomotion_pace


func pace_scale() -> float:
	return locomotion_pace / animation_speed
