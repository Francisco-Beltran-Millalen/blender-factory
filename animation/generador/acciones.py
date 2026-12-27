"""Acciones del goblin que no son locomoción: las capas de guardia y escudo, la escalada y el salto en marcha.

Se carga desde `locomotion.py` (`generate()`) con sus funciones a mano (`idle`, `blend`, `make_clip`,
`sstep`, `rot`...), igual que `gait_model.py`. Cada acción es una lista de fichas como las de
`idle()`; el resolver de `locomotion.py` las convierte en giros de hueso.

- `guard-loop`: el tronco y los dos brazos en guardia, puños arriba delante de la cara, respirando.
  El juego lo pone encima de la locomoción sólo del `Spine` hacia arriba.
- `shield-loop`: el brazo izquierdo cruzado delante del pecho, como sosteniendo un escudo. El juego
  lo pone sólo en la cadena del brazo izquierdo.

El ataque y la rodada se quitaron (2026-12-16): estaban mal hechos y se rehacen desde cero cuando
toque (PLAYBOOK, antipatrones).

Convenciones de la ficha (ver `solve`): adelante es -Y; `_arm` negativo lleva el brazo adelante;
`_elbow` positivo dobla el codo hacia adelante; `lean_h`, `sp_pitch` y `ch_pitch` positivos inclinan
hacia adelante; `head_pitch` es absoluto (no suma el del pecho).
"""

GUARD_FRAMES = 2 * 60
SHIELD_FRAMES = 2 * 60


def guard(t, rig):
    sp = idle(t * 0.4, rig)
    breath = math.sin(2 * math.pi * t)
    sp.update(sp_pitch=4.0 + 0.6 * breath, ch_pitch=8.0 + 1.0 * breath, head_pitch=4.0 - 0.8 * breath,
              sp_yaw=-6.0, ch_yaw=-8.0, head_yaw=4.0)
    for side, sg in (("L", 1.0), ("R", -1.0)):
        sp[side + "_sh"] = 4.0 + 1.0 * breath
        sp[side + "_arm"] = -58.0 - 2.0 * breath
        sp[side + "_in"] = 34.0
        sp[side + "_cross"] = 28.0
        sp[side + "_elbow"] = 82.0 + 2.0 * breath
        sp[side + "_hand"] = 10.0
    sp["L_arm"] -= 8.0
    return sp


def shield(t, rig):
    sp = idle(t * 0.4, rig)
    breath = math.sin(2 * math.pi * t)
    sp["L_sh"] = 8.0 + 1.0 * breath
    sp["L_arm"] = -50.0 - 1.5 * breath
    sp["L_in"] = 16.0
    sp["L_cross"] = 72.0
    sp["L_elbow"] = 88.0 + 1.5 * breath
    sp["L_hand"] = 0.0
    return sp


def keyed(u, keys):
    """Los cambios sobre el reposo en la fase u, pasando suave de una pose clave (fase, cambios) a la siguiente."""
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if u <= t1:
            w = sstep((u - t0) / (t1 - t0))
            return {k: a.get(k, 0.0) * (1 - w) + b.get(k, 0.0) * w for k in set(a) | set(b)}
    return dict(keys[-1][1])


def posed(changes, rig, extra=None):
    sp = idle(0.0, rig)
    for k, v in changes.items():
        sp[k] = sp[k] + v
    for k, v in (extra or {}).items():
        sp[k] = sp[k] + v
    return sp


# Escalada (16-dic), estilo BotW: pegado a la pared con manos y pies. El juego mueve el cuerpo por la pared;
# los ciclos sólo alternan manos y pies (sin recorrido de `Root`). La pared queda CLIMB_GAP metros delante del
# origen del cuerpo; las puntas de los pies apuntan hacia arriba para no meterse en ella.
CLIMB_FRAMES = 48
CLIMB_TOP_FRAMES = 30
CLIMB_HANG = dict(hips_z=-0.04, lean_h=-4.0, sp_pitch=6.0, ch_pitch=6.0, head_pitch=-12.0,
                  L_f=0.14, R_f=0.14, L_z=0.26, R_z=0.26, L_pitch=-35.0, R_pitch=-35.0,
                  L_arm=-140.0, R_arm=-140.0, L_in=10.0, R_in=10.0, L_elbow=45.0, R_elbow=45.0, L_hand=-10.0, R_hand=-10.0)
CLIMB_REACH = dict(arm=24.0, elbow=-30.0, foot_z=0.14, side_x=0.10, side_in=-14.0)


def climb(u, rig, up, side):
    """Ficha del ciclo de escalada en la fase u. up: 1 sube, -1 baja, 0 de lado; side: 1 a la izquierda, -1 a la
    derecha, 0 vertical. La mano izquierda y el pie derecho estiran juntos en la primera mitad, y al revés."""
    w = math.sin(2 * math.pi * (u if up >= 0 else 1 - u))
    reach = dict(CLIMB_HANG)
    r = CLIMB_REACH
    for s, sg in (("L", 1.0), ("R", -1.0)):
        a = sg * w * abs(up)
        b = sg * w * abs(side)
        reach[s + "_arm"] = CLIMB_HANG[s + "_arm"] - r["arm"] * a
        reach[s + "_elbow"] = CLIMB_HANG[s + "_elbow"] + r["elbow"] * a
        reach[s + "_z"] = CLIMB_HANG[s + "_z"] - r["foot_z"] * a
        reach[s + "_in"] = CLIMB_HANG[s + "_in"] + r["side_in"] * b * side * sg
        reach[s + "_x"] = r["side_x"] * b * side * sg
    reach["hips_z"] += 0.02 * math.sin(4 * math.pi * u) * max(abs(up), abs(side))
    return posed(reach, rig)


def climb_idle(u, rig):
    breath = math.sin(2 * math.pi * u)
    return posed(CLIMB_HANG, rig, dict(hips_z=0.004 * breath, sp_pitch=0.8 * breath, L_elbow=2.0 * breath, R_elbow=2.0 * breath))


def climb_top(u, rig):
    """Trepa el borde: las manos empujan hacia abajo, sube una rodilla y termina de pie en el reposo."""
    push = dict(CLIMB_HANG, L_arm=-40.0, R_arm=-40.0, L_elbow=70.0, R_elbow=70.0, lean_h=18.0, sp_pitch=10.0,
                L_z=0.40, L_f=0.20, R_z=0.12, R_f=-0.05, R_pitch=0.0, head_pitch=-4.0)
    return posed(keyed(u, [(0.0, CLIMB_HANG), (0.45, push), (1.0, {})]), rig)


# Salto en marcha, con una pierna. Trotando y corriendo son
# distintos: trotando un saltito corto, corriendo una zancada larga con las piernas abiertas (como saltar un charco).
# Quieto sigue el salto de dos pies de la UAL. La altura la pone el juego y es la misma en los dos.
# Despega el pie izquierdo al final de su apoyo (fase `duty` del ciclo) y cae el derecho al pisar (fase 0,5): el
# vuelo del propio ciclo se alarga al tiempo en el aire y se exagera a la mitad. El espejo «-r» despega con el
# derecho y cae en el izquierdo. Termina en la pose del ciclo al pisar, así el juego sigue el ciclo desde esa fase.
#
# Preparación: el cuerpo baja y luego sube de golpe. El despegue es el último tramo del apoyo (LEAP_RUN_IN del ciclo, o el apoyo entero si es más
# corto) a la velocidad del ciclo, así el pie apoyado no resbala. En LEAP_LOAD de ese tramo la cadera baja `dip` y los
# brazos van atrás (carga); en el resto sube de golpe hasta `lift` sobre la del ciclo, la rodilla de adelante sube y los
# brazos tiran adelante (empuje). El juego despega al final del tramo (takeoff_seconds en la tabla).
LEAP_AIR_FRAMES = 32
LEAP_RUN_IN = 0.28
LEAP_LOAD = 0.6
LEAP_LIFT_FADE = 0.3             # parte del vuelo en que la cadera vuelve de `lift` a la del ciclo
LEAP_LAND_PHASE = 0.5
LEAP = {
    "jog": dict(lead_f=0.04, lead_z=0.16, trail_f=-0.02, trail_z=0.14, arm=15.0, lean=2.0,
                dip=0.05, lift=0.02, load_arm=18.0, load_lean=4.0),
    "run": dict(lead_f=0.16, lead_z=0.20, trail_f=-0.16, trail_z=0.12, arm=25.0, lean=4.0,
                dip=0.06, lift=0.02, load_arm=22.0, load_lean=5.0),
}


def leap_takeoff_frames(g):
    return max(4, round(min(g["duty"], LEAP_RUN_IN) * g["frames"]))


def leap_specs(g, rig, z0, knobs):
    takeoff = g["duty"]
    k = leap_takeoff_frames(g)
    run_in = k / g["frames"]
    specs = []
    for i in range(k + LEAP_AIR_FRAMES + 1):
        load = push = lift = 0.0
        if i <= k:
            s = i / k
            u = takeoff - run_in * (1 - s)
            w = 0.0
            load = sstep(s / LEAP_LOAD) if s < LEAP_LOAD else 1.0 - sstep((s - LEAP_LOAD) / (1 - LEAP_LOAD))
            push = sstep((s - LEAP_LOAD) / (1 - LEAP_LOAD))
            lift = push
        else:
            t = (i - k) / LEAP_AIR_FRAMES
            u = takeoff + (LEAP_LAND_PHASE - takeoff) * t
            w = math.sin(math.pi * t) ** 2
            lift = push = 1.0 - sstep(t / LEAP_LIFT_FADE)
        sp = gait(u, g, rig, z0)
        sp["hips_z"] += -knobs["dip"] * load + knobs["lift"] * lift
        sp["lean_h"] += knobs["load_lean"] * load
        for side in ("L", "R"):
            sp[side + "_arm"] += knobs["load_arm"] * load - knobs["load_arm"] * push * (1 - w)
        sp["R_z"] += knobs["lead_z"] * 0.5 * push * (1 - w)
        sp["R_f"] += knobs["lead_f"] * w
        sp["R_z"] += knobs["lead_z"] * w
        sp["L_f"] += knobs["trail_f"] * w
        sp["L_z"] += knobs["trail_z"] * w
        sp["L_arm"] -= knobs["arm"] * w
        sp["R_arm"] += knobs["arm"] * w
        sp["lean_h"] += knobs["lean"] * w
        specs.append(sp)
    return specs


def generate_leaps(rig, gaits):
    report = {}
    for gname, knobs in LEAP.items():
        g, z0 = gaits[gname]
        specs = leap_specs(g, rig, z0, knobs)
        loop = gname + "-loop"
        report[gname + "-jump"] = make_clip(gname + "-jump", specs, rig, False, loop, loop, ears=g.get("ears"))
        report[gname + "-jump-r"] = make_clip(gname + "-jump-r", [mirror_spec(sp) for sp in specs], rig, False, None, None,
                                              ears=g.get("ears"))
    return report


def generate_actions(rig, base):
    report = {}
    report["guard-loop"] = make_clip("guard-loop", [guard(i / GUARD_FRAMES, rig) for i in range(GUARD_FRAMES + 1)], rig, True)
    report["shield-loop"] = make_clip("shield-loop", [shield(i / SHIELD_FRAMES, rig) for i in range(SHIELD_FRAMES + 1)], rig, True)
    n = CLIMB_FRAMES
    report["climb-idle-loop"] = make_clip("climb-idle-loop", [climb_idle(i / n, rig) for i in range(n + 1)], rig, True)
    for name, up, side in (("climb-up", 1, 0), ("climb-down", -1, 0), ("climb-left", 0, 1), ("climb-right", 0, -1)):
        report[name + "-loop"] = make_clip(name + "-loop", [climb(i / n, rig, up, side) for i in range(n + 1)], rig, True)
    report["climb-top"] = make_clip("climb-top", [climb_top(i / CLIMB_TOP_FRAMES, rig) for i in range(CLIMB_TOP_FRAMES + 1)],
                                    rig, False, "climb-idle-loop", "idle-loop")
    return report
