"""Mide las frenadas y giros planificados: pie apoyado quieto en el suelo, piernas al alcance, empalmes.

blender -b personajes/goblin/goblin_v11.blend --python medir_transiciones.py -- generador/locomotion.py
No guarda nada.
"""
import math
import sys

import bpy

ruta = sys.argv[sys.argv.index("--") + 1]
L = {"LOCOMOTION_AUTORUN": False}
with open(ruta, encoding="utf-8") as fh:
    exec(compile(fh.read(), ruta, "exec"), L)

FPS = L["FPS"]
rig = L["Rig"](bpy.data.objects[L["RIG_NAME"]])
setup = L["load_setup"]()
base = L["idle"](0.0, rig)
az = rig.ankle_z


def world(pos, bx, th):
    fwd, lat = -pos.y, pos.x
    c, s = math.cos(th), math.sin(th)
    return bx + fwd * c - lat * s, fwd * s + lat * c


def diff(a, b):
    return max(abs(a[k] - b[k]) for k in a)


for gname in L["MODEL"]["GAIT_NAMES"]:
    g, info = L["derive_gait"](gname, setup, rig)
    z0 = L["solve_z0"](g, rig) - g.get("crouch", 0.0)
    g["arm_phase"] = L["leg_phase"](g, rig, z0)
    for kind in ("stop", "pivot"):
        plan = L["pivot_plan"](g) if kind == "pivot" else L["stop_plan"](g)
        if plan is None:
            continue
        specs = L["planned_clip"](g, rig, z0, base, kind)
        D = plan["brake"] / FPS

        def body_x(t):
            if t <= D:
                return plan["distance"] * (1 - (1 - t / D) ** 2)
            if kind == "pivot":
                return plan["distance"] - plan["exit_speed"] * (t - D) ** 2 / (2 * plan["accel"] / FPS)
            return plan["distance"]

        def theta(i):
            if kind != "pivot":
                return 0.0
            return plan["turn_sign"] * math.pi * L["sstep"]((i - plan["turn_start"]) / (plan["turn_end"] - plan["turn_start"]))

        def body_y(i):
            return plan["side_shift"] * abs(theta(i)) / math.pi if kind == "pivot" else 0.0

        slip = {"Left": 0.0, "Right": 0.0}
        prev = None
        clamps, hips, jump, jump_at = 0, [], 0.0, ""
        prev_pos = None
        knee_max = 0.0
        loose = []
        cross = []      # tobillo de cada pie respecto a la línea media, en cm (izquierda +): el izquierdo negativo o el derecho positivo = cruzado
        for i, sp in enumerate(specs):
            Dm, pos, c = L["solve"](sp, rig)
            clamps += c
            hips.append(sp["hips_z"])
            now = {}
            for S in ("Left", "Right"):
                a = pos[S + "Foot"]
                toes = pos[S + "Toes"]
                wx, wy = world(toes, body_x(i / FPS), theta(i))
                now[S] = ((wx, wy + body_y(i)), toes.z, a.z)
                if kind == "pivot":
                    cross.append(S[0] + "%+.0f" % (a.x * 100))
                th = (pos[S + "LowerLeg"] - pos[S + "UpperLeg"]).normalized()
                sh = (pos[S + "Foot"] - pos[S + "LowerLeg"]).normalized()
                knee_max = max(knee_max, math.degrees(th.angle(sh)))
            if prev:
                for S in ("Left", "Right"):
                    # el mismo criterio que el ensayo de Godot (dedos a su altura de reposo, talón levantado o no)
                    if kind == "pivot" and abs(now[S][1] - rig.H["LeftToes"].z) < 0.003 and abs(prev[S][1] - rig.H["LeftToes"].z) < 0.003:
                        d = math.hypot(now[S][0][0] - prev[S][0][0], now[S][0][1] - prev[S][0][1])
                        loose.append("%s%d:%.2f(tob %.3f)" % (S[0], i, d * FPS, now[S][2]))
                    # base de los dedos en el suelo en los dos cuadros = pie apoyado (plano o sobre la punta)
                    if abs(now[S][1] - rig.H["LeftToes"].z) < 0.002 and abs(prev[S][1] - rig.H["LeftToes"].z) < 0.002 and now[S][2] < az + 0.002:
                        d = math.hypot(now[S][0][0] - prev[S][0][0], now[S][0][1] - prev[S][0][1])
                        slip[S] = max(slip[S], d * FPS)
                        if d * FPS > 0.25:
                            print("  DET %s %s %s cuadro %d: %.2f m/s, dedos z %.3f->%.3f, tobillo z %.3f, mundo %.3f,%.3f" % (
                                gname, kind, S, i, d * FPS, prev[S][1], now[S][1], now[S][2], now[S][0][0], now[S][0][1]))
                for b in ("Hips", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot"):
                    v = (pos[b] - prev_pos[b]).length * FPS
                    if v > jump:
                        jump, jump_at = v, "%s@%d" % (b, i)
            prev, prev_pos = now, pos
        print("  CADERA %s %s z0=%.3f: %s" % (gname, kind, z0, " ".join("%.0f" % (h * 1000) for h in hips)))
        if cross:
            print("  LADO %s %s (cm por cuadro, L y R): %s" % (gname, kind, " ".join(cross)))
        if loose:
            print("  DEDOS %s %s (cuadro:m/s): %s" % (gname, kind, " ".join(loose)))
        first = diff(specs[0], L["gait"](0.0, g, rig, z0))
        last = diff(specs[-1], L["gait"](plan["exit_phase"], g, rig, z0) if kind == "pivot" else base)
        print("MED %-5s %-5s cuadros=%2d freno=%2d pisa=%2d dist=%.2fm v0=%.2f | resbalon max L %.2f R %.2f m/s | sin alcance %d | cadera %.3f..%.3f (reposo %.3f) | rodilla max %.0f | pico %.1f m/s %s | empalme ini %.4f fin %.4f" % (
            gname, kind, len(specs) - 1, plan["brake"], plan["land"], plan["distance"], plan["v0"],
            slip["Left"], slip["Right"], clamps, min(hips), max(hips), rig.hips_z, knee_max, jump, jump_at, first, last))

back, _ = L["backward_gait"](setup, rig)
side = L["strafe_plan"](setup, rig)
print("MED atras: cuadros %d zancada %.2f vel %.2f lean %.1f" % (back["frames"], back["stride"], back["stride"] / (back["frames"] / FPS), back["lean"]))
print("MED lado: ", {k: round(v, 3) for k, v in side.items()})
n = side["frames"]
clamps = 0
sep = []
for i in range(n):
    sp = L["strafe"](i / n, side, rig)
    Dm, pos, c = L["solve"](sp, rig)
    clamps += c
    sep.append(pos["LeftFoot"].x - pos["RightFoot"].x)
print("MED lado: sin alcance %d, separación de tobillos %.3f..%.3f, cadera %.3f" % (clamps, min(sep), max(sep), sp["hips_z"]))
rep = L["generate"]()
print("MED generado:", sorted(rep))
print("MED tabla:", L["transition_table"]())
