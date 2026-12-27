"""Genera las animaciones de locomoción del goblin sobre GoblinRig.

Se ejecuta dentro de Blender con el .blend del goblin abierto:
    exec(open(".../goblin/tools/goblin_locomotion.py").read())

Cómo funciona
- Cada pose sale de una "ficha" de números (altura de cadera, giro, posición de
  cada pie, ángulo de brazos...). `gait()` da la ficha de un ciclo de marcha en
  la fase u (0..1) e `idle()` la del reposo.
- Los pies se colocan en el suelo y las piernas se resuelven con cinemática
  inversa de dos huesos: durante el apoyo el pie retrocede a la velocidad del
  suelo, así que no resbala. El pie rueda talón -> planta -> punta.
- Arranque y frenada mezclan la ficha de reposo con la de marcha mientras la
  fase acelera o frena; terminan justo en el cuadro 0 del ciclo o del reposo.
- Las orejas se hornean con un resorte amortiguado que sigue a la cabeza.

Todo es en el sitio (sin root motion). Adelante es -Y. 30 fps.

Los números de cada marcha están en `gaits.json`, al lado de este archivo. Se
ajustan de dos formas:
- con los deslizadores del panel (`goblin_locomotion_panel.py`), que regenera
  el ciclo mientras se reproduce y guarda en `gaits.json`;
- editando `gaits.json` a mano y volviendo a ejecutar este script.
`PARAMS` (más abajo) dice qué hace cada número.

Las acciones se reescriben en el sitio (misma acción, claves nuevas), así que
las pistas NLA no se rompen. Los retoques hechos a mano sobre una acción
generada se pierden al regenerar: hacerlos sobre una copia con otro nombre.
"""
import json
import math
import os

import bpy
from bpy_extras import anim_utils
from mathutils import Matrix, Quaternion, Vector

FPS = 30
RIG_NAME = "GoblinRig"

# Geometría del pie respecto al tobillo (metros), medida en la malla.
HEEL_BACK = 0.060   # del tobillo al talón, hacia atrás
BALL_FWD = 0.130    # del tobillo a la base de los dedos, hacia adelante


def gaits_path():
    """gaits.json vive en tools/, junto a este script; el .blend está una carpeta más arriba."""
    return os.path.join(os.path.dirname(bpy.data.filepath), "tools", "gaits.json")


def load_gaits():
    with open(gaits_path(), encoding="utf-8") as fh:
        return json.load(fh)


def save_gaits(gaits):
    """Una marcha por bloque y pocos números por línea, para que se pueda leer y editar a mano."""
    out = ["{"]
    names = list(gaits)
    for gi, name in enumerate(names):
        out.append('  "%s": {' % name)
        items = list(gaits[name].items())
        for i in range(0, len(items), 4):
            row = ", ".join('"%s": %s' % (k, json.dumps(v)) for k, v in items[i:i + 4])
            out.append("    " + row + ("," if i + 4 < len(items) else ""))
        out.append("  }" + ("," if gi + 1 < len(names) else ""))
    out.append("}")
    with open(gaits_path(), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")


# Qué hace cada número de una marcha: (clave, grupo, nombre, mínimo, máximo, explicación).
# El panel arma sus deslizadores con esta tabla.
PARAMS = [
    ("frames", "Ritmo", "Cuadros del ciclo", 10, 60, "Duración del ciclo completo (dos pasos) en cuadros a 30 fps. Menos cuadros = pasos más rápidos"),
    ("stride", "Ritmo", "Zancada (m)", 0.3, 4.0, "Metros que avanza en un ciclo completo. Con los cuadros define la velocidad"),
    ("duty", "Ritmo", "Tiempo en el suelo", 0.2, 0.7, "Fracción del ciclo que cada pie pasa apoyado. Sobre 0.5 siempre hay un pie en el suelo (caminar); bajo 0.5 hay un momento en el aire (correr)"),
    ("flight", "Ritmo", "Rebota como al correr", 0, 1, "Activado: el cuerpo está más bajo cuando el pie apoya y más alto en el aire. Desactivado: al revés, como al caminar"),
    ("bounce", "Ritmo", "Rebote de cadera (m)", 0.0, 0.10, "Cuánto sube y baja la cadera en cada paso"),

    ("front", "Pies", "Apoyo adelante", 0.1, 0.7, "Qué parte del recorrido del pie apoyado queda delante del cuerpo. Bajo = pisa casi debajo y empuja mucho hacia atrás"),
    ("foot_x", "Pies", "Separación de pies (m)", 0.0, 0.2, "Distancia de cada pie a la línea central"),
    ("toe_in", "Pies", "Puntas hacia adentro (°)", -20, 30, "Gira los pies sobre el suelo. 0 = como está modelado (puntas 7° hacia afuera); 7 = pies rectos al frente"),
    ("lift", "Pies", "Altura del pie (m)", 0.0, 0.5, "Cuánto se levanta el pie mientras va por el aire"),
    ("lift_skew", "Pies", "Talón arriba temprano", 0.3, 1.5, "1 = el pie sube y baja parejo. Menos de 1 = sube pronto, justo después de despegar (talón hacia el glúteo)"),
    ("carry", "Pies", "Rodilla arriba al final (m)", 0.0, 0.3, "Mantiene el pie alto en la segunda mitad del vuelo: la rodilla sube adelante antes de pisar"),
    ("overshoot", "Pies", "Pie se pasa y vuelve (m)", 0.0, 0.3, "El pie llega más adelante de donde pisa y vuelve hacia atrás al bajar, como arañando el suelo"),
    ("swing_ease", "Pies", "Vuelo con aceleración", 0.0, 1.0, "0 = el pie avanza parejo todo el vuelo. 1 = sale y llega lento y va rápido al medio"),
    ("strike_up", "Pies", "Punta arriba al pisar (°)", 0, 30, "Ángulo del pie al tocar el suelo con el talón. 0 = pisa plano"),
    ("off_down", "Pies", "Punta abajo al despegar (°)", 0, 80, "Cuánto se levanta el talón al final del apoyo"),
    ("off_start", "Pies", "Inicio del despegue", 0.4, 0.95, "En qué parte del apoyo empieza a levantarse el talón"),
    ("back_reach", "Pies", "Pierna de atrás estirada", 0.90, 0.999, "Cuánto se estira la pierna que queda atrás antes de levantar el talón. Cerca de 1 = casi recta"),

    ("lean", "Cuerpo", "Inclinación adelante (°)", -5, 45, "Inclinación total del torso, repartida entre cadera, columna y pecho"),
    ("crouch", "Cuerpo", "Agacharse (m)", 0.0, 0.20, "Baja la cadera más de lo que hace falta para alcanzar el suelo: se mueve con las rodillas más dobladas"),
    ("hips_fwd", "Cuerpo", "Cadera adelantada (m)", -0.05, 0.15, "Adelanta la cadera respecto a los pies"),
    ("chest_yaw", "Cuerpo", "Giro del pecho (°)", 0, 40, "Cuánto gira el pecho a cada lado acompañando a los brazos"),
    ("yaw", "Cuerpo", "Giro de cintura (°)", 0, 20, "Cuánto gira la cadera a cada lado con el paso"),
    ("roll", "Cuerpo", "Balanceo de cadera (°)", 0, 10, "Cuánto se ladea la cadera hacia la pierna de apoyo"),
    ("sway", "Cuerpo", "Vaivén lateral (m)", 0.0, 0.05, "Cuánto se mueve la cadera de lado a lado"),
    ("torso_bob", "Cuerpo", "Cabeceo del torso (°)", 0, 10, "El torso cede hacia adelante en cada apoyo y se recupera"),

    ("arm", "Brazos", "Braceo (°)", 0, 80, "Cuánto va el brazo hacia adelante y hacia atrás desde el hombro"),
    ("arm_bias", "Brazos", "Brazos hacia atrás (°)", -30, 40, "Corre todo el braceo hacia atrás (positivo) o hacia adelante (negativo)"),
    ("arm_in", "Brazos", "Brazos hacia adentro (°)", -10, 30, "Cierra los brazos hacia el cuerpo"),
    ("arm_cross", "Brazos", "Mano cruza al frente (°)", 0, 70, "Cuando el brazo va adelante, gira hacia adentro y la mano queda frente al torso; cuando va atrás vuelve al costado"),
    ("elbow", "Brazos", "Codo doblado (°)", 0, 130, "Flexión media del codo"),
    ("elbow_swing", "Brazos", "Codo que abre y cierra (°)", 0, 45, "El codo se dobla más cuando el brazo va adelante y se abre cuando va atrás"),
    ("elbow_lag", "Brazos", "Retraso del codo", 0.0, 0.3, "Cuánto tarda el codo en seguir al hombro (fracción del ciclo)"),
    ("shoulder_yaw", "Brazos", "Hombro acompaña (°)", 0, 20, "Cuánto se mueve la clavícula con el brazo"),
    ("hand_lag", "Brazos", "Mano que se arrastra (°)", 0, 20, "La muñeca queda atrás del antebrazo y lo sigue"),
]

IDLE_FRAMES = 75
EARS = dict(freq1=6.0, freq2=4.5, zeta=0.5, max_deg=40)


# ---------------------------------------------------------------- utilidades
def sstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def cos2(x):
    return math.cos(2 * math.pi * x)


class Rig:
    def __init__(self, ob):
        self.ob = ob
        bones = ob.data.bones
        self.order = [b.name for b in bones]              # padres antes que hijos
        self.par = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.R = {b.name: b.matrix_local.to_3x3() for b in bones}
        self.H = {b.name: b.head_local.copy() for b in bones}
        self.T = {b.name: b.tail_local.copy() for b in bones}
        self.L1 = (self.H["LeftLowerLeg"] - self.H["LeftUpperLeg"]).length
        self.L2 = (self.H["LeftFoot"] - self.H["LeftLowerLeg"]).length
        self.ankle_z = self.H["LeftFoot"].z
        self.ankle_y = self.H["LeftFoot"].y
        self.rest_foot_x = self.H["LeftFoot"].x
        self.hips_z = self.H["Hips"].z


# ------------------------------------------------------------------- fichas
def foot_state(phi, g, rig, sg, hip_at):
    """Tobillo (adelante, alto), cabeceo del pie y de los dedos en la fase phi de esa pierna.

    sg: +1 pierna izquierda, -1 derecha. hip_at(fase de la pierna) da la posición de su cadera.
    """
    az = rig.ankle_z
    travel = g["duty"] * g["stride"]
    p0 = travel * g["front"]

    def stance(s):
        p = p0 - travel * s
        s1, s2 = 0.15, g["off_start"]
        if s < s1 and g["strike_up"] > 0:                       # apoyo de talón
            a = math.radians(g["strike_up"] * (1 - sstep(s / s1)))
            f = (p - HEEL_BACK) + HEEL_BACK * math.cos(a) - az * math.sin(a)
            z = HEEL_BACK * math.sin(a) + az * math.cos(a)
            return f, z, -math.degrees(a), 0.0
        if s > 0.3:                                             # la pierna queda atrás y despega sobre la punta
            def ankle(gd):
                a = math.radians(gd)
                return (p + BALL_FWD) - BALL_FWD * math.cos(a) + az * math.sin(a), BALL_FWD * math.sin(a) + az * math.cos(a)

            # El talón se levanta lo justo para que la pierna de atrás siga estirada (no se dobla
            # antes de tiempo); al final del apoyo se suma la flexión del despegue.
            hip = hip_at(s * g["duty"])
            reach = (rig.L1 + rig.L2) * g.get("back_reach", 0.992)

            def too_far(gd):
                f, z = ankle(gd)
                return Vector((sg * g["foot_x"] - hip.x, (rig.ankle_y - f) - hip.y, z - hip.z)).length > reach

            need = 0.0
            if too_far(0.0):
                lo, hi = 0.0, 70.0
                for _ in range(24):
                    mid = (lo + hi) / 2
                    if too_far(mid):
                        lo = mid
                    else:
                        hi = mid
                need = hi
            gd = max(need, g["off_down"] * sstep((s - s2) / (1 - s2)) if s > s2 else 0.0)
            f, z = ankle(gd)
            return f, z, gd, -gd
        return p, az, 0.0, 0.0

    phi %= 1.0
    if phi < g["duty"]:
        return stance(phi / g["duty"])
    s = (phi - g["duty"]) / (1 - g["duty"])
    f_a, z_a, p_a, _ = stance(1.0)
    f_b, z_b, p_b, _ = stance(0.0)
    # swing_ease 0 = el pie avanza a velocidad pareja todo el vuelo; 1 = arranca y llega lento, rápido al medio
    e = s + (sstep(s) - s) * g["swing_ease"]
    # overshoot: el pie se pasa del punto de apoyo y vuelve hacia atrás al bajar (máximo hacia el 80 % del vuelo)
    f = f_a + (f_b - f_a) * e + g.get("overshoot", 0.0) * math.sin(math.pi * s ** 3)
    # carry: el pie sigue alto en la segunda mitad del vuelo, lo que sube la rodilla adelante
    z = (z_a + (z_b - z_a) * s + g["lift"] * math.sin(math.pi * s ** g["lift_skew"])
         + g.get("carry", 0.0) * math.sin(math.pi * s ** 2.2))
    pitch = p_a + (p_b - p_a) * s
    toe = -p_a * (1 - sstep(s / 0.4))
    return f, z, pitch, toe


def gait(u, g, rig, z0):
    d = g["duty"]
    lean = g["lean"]

    def body(u):
        hb = cos2(2 * (u - d / 2))
        if g["flight"]:
            hb = -hb                                           # al correr, lo más bajo es el apoyo
        return dict(
            hips_x=g["sway"] * cos2(u - d / 2), hips_z=z0 + g["bounce"] * hb, hips_f=g["hips_fwd"],
            yaw=-g["yaw"] * cos2(u), roll=-g["roll"] * cos2(u - d / 2), lean_h=0.4 * lean,
            # el torso cede un poco hacia adelante en cada apoyo y se recupera (dos veces por ciclo)
            sp_pitch=0.3 * lean - 0.5 * g["torso_bob"] * hb, ch_pitch=0.3 * lean - 0.5 * g["torso_bob"] * hb,
            head_yaw=0.25 * g["chest_yaw"] * cos2(u),
            head_pitch=0.3 * lean + 0.5 * g["torso_bob"] * cos2(2 * (u - d / 2 - 0.06)),
        )

    def hip_joint(b, S):
        hips = Vector((b["hips_x"], rig.H["Hips"].y - b["hips_f"], b["hips_z"]))
        Dh = rot("Z", b["yaw"]) @ rot("Y", b["roll"]) @ rot("X", b["lean_h"])
        return hips + Dh @ (rig.H[S + "UpperLeg"] - rig.H["Hips"])

    sp = body(u)
    rel = (g["chest_yaw"] + g["yaw"]) * cos2(u)
    sp["sp_yaw"] = sp["ch_yaw"] = rel / 2
    sp["sp_roll"] = sp["ch_roll"] = -0.6 * sp["roll"]
    for side, S, sg, ph in (("L", "Left", 1.0, 0.0), ("R", "Right", -1.0, 0.5)):
        f, z, pitch, toe = foot_state(u + ph, g, rig, sg, lambda phi, S=S, ph=ph: hip_joint(body(phi - ph), S))
        sp[side + "_f"], sp[side + "_z"], sp[side + "_pitch"], sp[side + "_toe"] = f, z, pitch, toe
        sp[side + "_x"] = g["foot_x"]
        sp[side + "_toe_in"] = g.get("toe_in", 0.0)
        # el brazo se mueve desde el hombro: la clavícula acompaña, el codo llega tarde y la mano se arrastra
        sp[side + "_sh"] = g["shoulder_yaw"] * cos2(u - ph - 0.03)
        sp[side + "_arm"] = g["arm_bias"] + g["arm"] * cos2(u - ph - 0.03) - 0.7 * lean
        sp[side + "_in"] = g["arm_in"]
        # el brazo gira sobre su eje hacia adentro sólo en la mitad delantera del braceo
        sp[side + "_cross"] = g.get("arm_cross", 0.0) * (0.5 - 0.5 * cos2(u - ph - 0.03))
        sp[side + "_elbow"] = g["elbow"] - g["elbow_swing"] * cos2(u - ph - g["elbow_lag"])
        sp[side + "_hand"] = 5 - g["hand_lag"] * math.sin(2 * math.pi * (u - ph - 0.03))
    return sp


def idle(t, rig):
    s = math.sin(2 * math.pi * t)
    sp = dict(
        hips_x=0.004 * s, hips_z=rig.hips_z - 0.012 + 0.003 * s, hips_f=0.0,
        yaw=0.0, roll=0.5 * s, lean_h=0.0, sp_pitch=1.0 + 0.6 * s, ch_pitch=1.0 + 0.8 * s,
        sp_yaw=0.0, ch_yaw=0.0, sp_roll=-0.3 * s, ch_roll=-0.3 * s,
        head_yaw=0.0, head_pitch=-1.0,
    )
    for side in "LR":
        sp[side + "_f"], sp[side + "_z"], sp[side + "_pitch"], sp[side + "_toe"] = 0.0, rig.ankle_z, 0.0, 0.0
        sp[side + "_x"] = rig.rest_foot_x
        sp[side + "_toe_in"] = 0.0
        sp[side + "_sh"] = 0.0
        sp[side + "_arm"] = 2 + 1.5 * s
        sp[side + "_in"] = 3.0
        sp[side + "_cross"] = 0.0
        sp[side + "_elbow"] = 14 + 2 * s
        sp[side + "_hand"] = 5.0
    return sp


def blend(a, b, w):
    return {k: a[k] * (1 - w) + b[k] * w for k in a}


# ----------------------------------------------------------------- resolver
MAX_KNEE_FLEX = 130     # grados: la rodilla no se dobla más que esto
ANKLE_BELOW_HIP = 0.22  # metros: el tobillo en el aire nunca sube más cerca que esto de la altura de la cadera
STANCE_CHECKED = 0.90   # parte del apoyo en que la pierna tiene que alcanzar el suelo sin estirarse de más


def smooth_min(a, b, k):
    """El menor de a y b, redondeando la esquina en una franja de ancho k (sin frenazo)."""
    h = max(0.0, min(1.0, 0.5 + 0.5 * (b - a) / k))
    return b + (a - b) * h - k * h * (1 - h)


def two_bone_ik(hip, ankle, l1, l2, pole):
    v = ankle - hip
    dist = v.length
    reach = (l1 + l2) * 0.998
    clamped = dist > reach
    fold = math.radians(180 - MAX_KNEE_FLEX)
    closest = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(fold))   # pierna doblada al máximo
    dist = max(min(dist, reach), closest)
    n = v.normalized()
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(l1 * l1 - a * a, 0.0))
    pp = pole - n * pole.dot(n)
    pp.normalize()
    return hip + n * a + pp * h, hip + n * dist, clamped


def solve(sp, rig):
    """Devuelve D (giro de cada hueso respecto al reposo, en espacio de armadura), posiciones y si la pierna no alcanzó."""
    D, pos = {}, {}
    Dh = rot("Z", sp["yaw"]) @ rot("Y", sp["roll"]) @ rot("X", sp["lean_h"])
    Dsp = Dh @ rot("Z", sp["sp_yaw"]) @ rot("Y", sp["sp_roll"]) @ rot("X", sp["sp_pitch"])
    Dch = Dsp @ rot("Z", sp["ch_yaw"]) @ rot("Y", sp["ch_roll"]) @ rot("X", sp["ch_pitch"])
    Dhd = rot("Z", sp["head_yaw"]) @ rot("X", sp["head_pitch"])
    Dnk = Dch.to_quaternion().slerp(Dhd.to_quaternion(), 0.5).to_matrix()
    D.update(Hips=Dh, Spine=Dsp, Chest=Dch, Neck=Dnk, Head=Dhd)
    hips = Vector((sp["hips_x"], rig.H["Hips"].y - sp["hips_f"], sp["hips_z"]))
    clamped = False
    for side, S, sg in (("L", "Left", 1.0), ("R", "Right", -1.0)):
        Dsh = Dch @ rot("Z", sg * sp[side + "_sh"])
        D[S + "Shoulder"] = Dsh
        # giro del brazo sobre su propio eje: lleva el antebrazo (y la mano) hacia el centro del cuerpo
        arm_axis = (rig.H[S + "LowerArm"] - rig.H[S + "UpperArm"]).normalized()
        twist = Matrix.Rotation(math.radians(sg * sp[side + "_cross"]), 3, arm_axis)
        Dua = Dsh @ rot("X", sp[side + "_arm"]) @ rot("Y", sg * sp[side + "_in"]) @ twist
        Dla = Dua @ rot("X", -sp[side + "_elbow"])
        D[S + "UpperArm"], D[S + "LowerArm"], D[S + "Hand"] = Dua, Dla, Dla @ rot("X", -sp[side + "_hand"])
        hip = hips + Dh @ (rig.H[S + "UpperLeg"] - rig.H["Hips"])
        # por mucho que se suban los deslizadores, el pie no llega a la altura de la cadera: la pierna no se pliega sobre sí misma
        ankle_z = smooth_min(sp[side + "_z"], hip.z - ANKLE_BELOW_HIP, 0.08)
        ankle = Vector((sg * sp[side + "_x"], rig.ankle_y - sp[side + "_f"], ankle_z))
        pole = Vector((0.0, -1.0, 0.0))        # la rodilla siempre apunta al frente: no se abre ni se cierra al pisar
        knee, ankle2, c = two_bone_ik(hip, ankle, rig.L1, rig.L2, pole)
        clamped = clamped or c
        d_th = (rig.H[S + "LowerLeg"] - rig.H[S + "UpperLeg"]).normalized()
        d_sh = (rig.H[S + "Foot"] - rig.H[S + "LowerLeg"]).normalized()
        D[S + "UpperLeg"] = d_th.rotation_difference((knee - hip).normalized()).to_matrix()
        D[S + "LowerLeg"] = d_sh.rotation_difference((ankle2 - knee).normalized()).to_matrix()
        Dft = rot("Z", -sg * sp[side + "_toe_in"]) @ rot("X", sp[side + "_pitch"])
        D[S + "Foot"], D[S + "Toes"] = Dft, Dft @ rot("X", sp[side + "_toe"])
        for e in ("Ear1", "Ear2"):
            D[S + e] = Dhd
    for b in rig.order:
        p = rig.par[b]
        pos[b] = hips if p is None else pos[p] + D[p] @ (rig.H[b] - rig.H[p])
    return D, pos, clamped


def solve_z0(g, rig):
    """La cadera más alta con la que la pierna apoyada alcanza el suelo durante todo su apoyo.

    El pie en el aire no cuenta: si queda fuera de alcance, la pierna simplemente se estira hacia él.
    """
    lo, hi = rig.hips_z - 0.30, rig.hips_z - 0.004
    reach = (rig.L1 + rig.L2) * 0.994        # cuánto se estira la pierna de apoyo: más cerca de 1 = rodilla más recta

    def ok(z0):
        # Se recorre el apoyo de cada pierna con pasos fijos dentro del propio apoyo, para que el resultado
        # no salte al mover un poco los deslizadores. El último tramo no cuenta: si ahí la pierna ya no
        # alcanza, el pie simplemente se despega un instante antes, que es lo que pasa al correr.
        for side, S, sg, ph in (("L", "Left", 1.0, 0.0), ("R", "Right", -1.0, 0.5)):
            for i in range(41):
                u = (i / 40) * STANCE_CHECKED * g["duty"] - ph
                sp = gait(u, g, rig, z0)
                hips = Vector((sp["hips_x"], rig.H["Hips"].y - sp["hips_f"], sp["hips_z"]))
                Dh = rot("Z", sp["yaw"]) @ rot("Y", sp["roll"]) @ rot("X", sp["lean_h"])
                hip = hips + Dh @ (rig.H[S + "UpperLeg"] - rig.H["Hips"])
                ankle = Vector((sg * sp[side + "_x"], rig.ankle_y - sp[side + "_f"], sp[side + "_z"]))
                if (ankle - hip).length > reach:
                    return False
        return True

    if ok(hi):
        return hi
    for _ in range(30):
        mid = (lo + hi) / 2
        if ok(mid):
            lo = mid
        else:
            hi = mid
    return lo


# ------------------------------------------------------------------- orejas
def spring(target, freq, zeta, periodic):
    """Punto con resorte que persigue a `target` (lista de Vector, un valor por cuadro)."""
    n = len(target)
    period = n - 1
    sub = 6
    w = 2 * math.pi * freq
    k, c, dt = w * w, 2 * zeta * w, 1.0 / (FPS * sub)

    def tg(t):
        if periodic:
            t %= period
        t = max(0.0, min(float(period), t))
        i = min(int(t), period - 1)
        return target[i].lerp(target[i + 1], t - i)

    loops = 6 if periodic else 1
    x, v = tg(0).copy(), Vector((0, 0, 0))
    out = [None] * n
    start = (loops - 1) * period * sub
    for step in range(loops * period * sub + 1):
        if step >= start and (step - start) % sub == 0:
            out[(step - start) // sub] = x.copy()
        a = k * (tg((step + 1) / sub) - x) - c * v
        v += a * dt
        x += v * dt
    return out


def bake_ears(frames, rig, periodic):
    lim = math.radians(EARS["max_deg"])

    def limited(a, b):
        q = a.rotation_difference(b)
        return Quaternion(q.axis, lim) if q.angle > lim else q

    worst = 0.0
    for S in ("Left", "Right"):
        e1, e2 = S + "Ear1", S + "Ear2"
        h1 = [f["pos"][e1] for f in frames]
        t1 = [f["pos"][e2] for f in frames]
        t2 = [f["pos"][e2] + f["D"]["Head"] @ (rig.T[e2] - rig.H[e2]) for f in frames]
        x1 = spring(t1, EARS["freq1"], EARS["zeta"], periodic)
        q1, head2, tgt2 = [], [], []
        for i in range(len(frames)):
            d = t1[i] - h1[i]
            q = limited(d.normalized(), (x1[i] - h1[i]).normalized())
            q1.append(q)
            head2.append(h1[i] + q @ d)
            tgt2.append(head2[-1] + q @ (t2[i] - t1[i]))
        x2 = spring(tgt2, EARS["freq2"], EARS["zeta"], periodic)
        for i, f in enumerate(frames):
            d2 = (t2[i] - t1[i]).normalized()
            qa = limited(q1[i] @ d2, (x2[i] - head2[i]).normalized())
            q2 = qa @ q1[i]
            worst = max(worst, q1[i].angle, qa.angle)
            f["D"][e1] = q1[i].to_matrix() @ f["D"]["Head"]
            f["D"][e2] = q2.to_matrix() @ f["D"]["Head"]
    return math.degrees(worst)


# ------------------------------------------------------------------ escribir
def set_keys(channelbag, path, index, group, values):
    """Deja la curva con una clave por cuadro (0, 1, 2...) con estos valores, creándola si falta."""
    fc = channelbag.fcurves.find(path, index=index)
    if fc is None:
        fc = channelbag.fcurves.new(path, index=index, group_name=group)
    kp = fc.keyframe_points
    if len(kp) != len(values):
        kp.clear()
        kp.add(len(values))
    co = []
    for i, v in enumerate(values):
        co.append(float(i))
        co.append(v)
    kp.foreach_set("co", co)
    for k in kp:
        k.interpolation = "BEZIER"
        k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
    fc.update()


def write_action(name, frames, rig):
    """Escribe los cuadros en la acción `name`. Si ya existe se reescribe en el sitio: quien la use sigue apuntando a ella."""
    ob = rig.ob
    act = bpy.data.actions.get(name) or bpy.data.actions.new(name)
    act.use_fake_user = True
    slot = act.slots[0] if len(act.slots) else act.slots.new(id_type="OBJECT", name=ob.name)
    bag = anim_utils.action_ensure_channelbag_for_slot(act, slot)
    quats = {b: [] for b in rig.order}
    for f in frames:
        D = f["D"]
        for b in rig.order:
            p = rig.par[b]
            pose = D[b] @ rig.R[b]
            if p:
                m = (rig.R[p].transposed() @ rig.R[b]).transposed() @ ((D[p] @ rig.R[p]).transposed() @ pose)
            else:
                m = rig.R[b].transposed() @ pose
            q = m.to_quaternion()
            if quats[b] and quats[b][-1].dot(q) < 0:
                q.negate()
            quats[b].append(q)
    for b in rig.order:
        ob.pose.bones[b].rotation_mode = "QUATERNION"
        path = 'pose.bones["%s"].rotation_quaternion' % b
        for i in range(4):
            set_keys(bag, path, i, b, [q[i] for q in quats[b]])
    locs = [rig.R["Hips"].transposed() @ (f["pos"]["Hips"] - rig.H["Hips"]) for f in frames]
    for i in range(3):
        set_keys(bag, 'pose.bones["Hips"].location', i, "Hips", [v[i] for v in locs])
    act.use_frame_range = True
    act.frame_start, act.frame_end = 0, len(frames) - 1
    act.use_cyclic = name.endswith("-loop")
    return act


EAR_BONES = ("LeftEar1", "LeftEar2", "RightEar1", "RightEar2")
EAR_POSE = {}     # orejas en el cuadro 0 de cada animación ya generada, para empalmar las siguientes con ella


def make_clip(name, specs, rig, periodic, ears_from=None, ears_to=None):
    """ears_from / ears_to: nombre de la animación con la que empalma al principio / al final.

    Las orejas van con resorte y cada animación las simula por su cuenta; sin esto darían un salto
    al pasar de una a otra. Se funden con las de la vecina en el primer y el último tercio.
    """
    frames, clamps = [], 0
    for sp in specs:
        D, pos, c = solve(sp, rig)
        clamps += c
        frames.append(dict(D=D, pos=pos))
    ear = bake_ears(frames, rig, periodic)
    last = len(frames) - 1
    for i, f in enumerate(frames):
        tau = i / last
        for other, w in ((ears_from, 1 - sstep(tau / 0.35)), (ears_to, sstep((tau - 0.65) / 0.35))):
            if other and w > 0:
                for b in EAR_BONES:
                    f["D"][b] = f["D"][b].to_quaternion().slerp(EAR_POSE[other][b], w).to_matrix()
    EAR_POSE[name] = {b: frames[0]["D"][b].to_quaternion() for b in EAR_BONES}
    write_action(name, frames, rig)
    return dict(frames=len(frames), seconds=round((len(frames) - 1) / FPS, 2), leg_out_of_reach=clamps, ear_max_deg=round(ear, 1))


def show_action(ob, name):
    """Pone la acción como activa en el rig y ajusta el rango de reproducción a su largo."""
    act = bpy.data.actions[name]
    ad = ob.animation_data or ob.animation_data_create()
    ad.action = act
    if ad.action_slot is None:
        ad.action_slot = act.slots[0]
    sc = bpy.context.scene
    sc.frame_start = 0
    sc.frame_end = int(act.frame_end) - 1 if act.use_cyclic else int(act.frame_end)   # el último cuadro de un ciclo repite el 0


def rebuild_nla(ob, names, active="walk-loop"):
    """Una pista NLA silenciada por acción (para exportar) y `active` como acción activa."""
    ad = ob.animation_data or ob.animation_data_create()
    for tr in list(ad.nla_tracks):
        ad.nla_tracks.remove(tr)
    ad.action = None
    for n in names:
        tr = ad.nla_tracks.new()
        tr.name = n
        tr.strips.new(n, 0, bpy.data.actions[n])
        tr.mute = True
    show_action(ob, active)


def make_loop(gname, g, rig):
    """Escribe sólo el ciclo de una marcha. Devuelve el informe y la altura de cadera que resultó."""
    n = int(g["frames"])
    needed = solve_z0(g, rig)                    # lo más alto que puede ir la cadera alcanzando el suelo
    z0 = needed - g.get("crouch", 0.0)           # y lo que además se quiera agachar
    rep = make_clip(gname + "-loop", [gait(i / n, g, rig, z0) for i in range(n + 1)], rig, True)
    rep.update(hips_drop_cm=round((rig.hips_z - needed) * 100, 1), speed_m_s=round(g["stride"] / (n / FPS), 2))
    return rep, z0


def update_loop(gname, g):
    """Para ajustar en vivo: regenera el ciclo de una marcha con los números `g` y lo deja reproduciéndose."""
    ob = bpy.data.objects[RIG_NAME]
    rep, _ = make_loop(gname, g, Rig(ob))
    show_action(ob, gname + "-loop")
    return rep


def generate(active="walk-loop"):
    ob = bpy.data.objects[RIG_NAME]
    rig = Rig(ob)
    report = {}
    base = idle(0.0, rig)
    report["idle-loop"] = make_clip("idle-loop", [idle(i / IDLE_FRAMES, rig) for i in range(IDLE_FRAMES + 1)], rig, True)
    for gname, g in load_gaits().items():
        n = int(g["frames"])
        report[gname + "-loop"], z0 = make_loop(gname, g, rig)
        # arranque: medio ciclo acelerando, termina en el cuadro 0 del ciclo
        c, p = 0.5, 1.5
        m = round(c * p * n)
        specs = []
        for i in range(m + 1):
            tau = i / m
            sp = blend(base, gait(1 - c + c * tau ** p, g, rig, z0), sstep(tau / 0.8))
            kick = math.sin(math.pi * tau)
            sp["hips_z"] -= 0.012 * kick
            sp["lean_h"] += 0.3 * g["lean"] * kick
            specs.append(sp)
        report[gname + "-start"] = make_clip(gname + "-start", specs, rig, False, "idle-loop", gname + "-loop")
        # frenada: sale del cuadro 0 del ciclo, medio ciclo frenando, termina en reposo
        specs = []
        for i in range(m + 1):
            tau = i / m
            sp = blend(gait(c * (1 - (1 - tau) ** p), g, rig, z0), base, sstep((tau - 0.15) / 0.85))
            settle = math.sin(math.pi * tau ** 2)
            sp["hips_z"] -= 0.015 * settle
            sp["lean_h"] -= 0.35 * g["lean"] * settle
            sp["ch_pitch"] -= 0.2 * g["lean"] * settle
            specs.append(sp)
        report[gname + "-stop"] = make_clip(gname + "-stop", specs, rig, False, gname + "-loop", "idle-loop")
    rebuild_nla(ob, list(report), active)
    return report


# Al ejecutar el archivo se regenera todo. El panel lo carga con LOCOMOTION_AUTORUN = False para usar sólo las funciones.
if globals().get("LOCOMOTION_AUTORUN", True):
    LOCOMOTION_REPORT = generate()
