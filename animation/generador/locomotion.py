"""Genera las animaciones de locomoción de un personaje sobre su esqueleto.

Se ejecuta dentro de Blender con el .blend del personaje abierto, o sin ventana:
    blender -b personajes/goblin/goblin_v11.blend --python generador/locomotion.py

El .blend vive en `personajes/<nombre>/` y a su lado está `personaje.json`, que
dice cómo se llama el esqueleto, las medidas del pie y qué cadenas de huesos van
con resorte (orejas, cola...). El esqueleto usa los nombres de hueso de Godot
(Hips, Spine, Chest, Neck, Head, y Left/Right + Shoulder, UpperArm, LowerArm,
Hand, UpperLeg, LowerLeg, Foot, Toes). Los huesos que el generador no conoce
siguen a su padre.

Cómo funciona
- Cada pose sale de una "ficha" de números (altura de cadera, giro, posición de
  cada pie, ángulo de brazos...). `gait()` da la ficha de un ciclo de marcha en
  la fase u (0..1) e `idle()` la del reposo.
- Los pies se colocan en el suelo y las piernas se resuelven con cinemática
  inversa de dos huesos: durante el apoyo el pie retrocede a la velocidad del
  suelo, así que no resbala. El pie rueda talón -> planta -> punta.
- Arranque y frenada mezclan la ficha de reposo con la de marcha mientras la
  fase acelera o frena; terminan justo en el cuadro 0 del ciclo o del reposo.
- Las cadenas con resorte (las orejas del goblin) se hornean con un resorte
  amortiguado que sigue al hueso del que cuelgan.

Todo es en el sitio (sin root motion). Adelante es -Y. 30 fps.

Los números de cada marcha no se escriben a mano: los deduce `gait_model.py`
a partir de la velocidad de cada marcha y unos pocos controles de estilo,
guardados en el `gait_setup.json` del personaje. Se ajustan con el panel
(`panel.py`) o editando ese archivo y volviendo a ejecutar este script.
`PARAMS` (más abajo) documenta los números deducidos.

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

FPS = 60
# Cuadros de ahora por cada cuadro de antes. Hasta el 11-dic todo se hacía a 30 fps y las frenadas y los giros tienen
# mínimos y márgenes contados en esos cuadros; multiplicados por F30 duran lo mismo en segundos. Se pasó a 60 porque
# con el ritmo horneado la carrera dura 13 cuadros a 30 fps y el despegue saltaba 5 cm entre dos muestras.
F30 = FPS // 30


def character_path(name):
    """Los archivos del personaje (personaje.json, gait_setup.json, export/) viven junto a su .blend."""
    return os.path.join(os.path.dirname(bpy.data.filepath), name)


def generator_path(name):
    """El generador es común a todos: personajes/<nombre>/x.blend -> generador/."""
    return os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador", name))


with open(character_path("personaje.json"), encoding="utf-8") as _fh:
    CHARACTER = json.load(_fh)
RIG_NAME = CHARACTER["rig"]

# Geometría del pie respecto al tobillo (metros), medida en la malla.
HEEL_BACK = CHARACTER["foot"]["heel_back"]   # del tobillo al talón, hacia atrás
BALL_FWD = CHARACTER["foot"]["ball_fwd"]     # del tobillo a la base de los dedos, hacia adelante

# El modelo de marcha es un archivo aparte, sin Blender; se carga aquí con el nombre MODEL.
MODEL = {}
with open(generator_path("gait_model.py"), encoding="utf-8") as _fh:
    exec(compile(_fh.read(), "gait_model.py", "exec"), MODEL)


# Tobillo de la carrera humana medida (Reznick et al. 2021, 2,4 m/s; ver datos/marcha_reznick.json):
# grados de flexión dorsal (+) o plantar (−) a lo largo del ciclo, desde que pisa.
with open(generator_path(os.path.join("datos", "marcha_reznick.json")), encoding="utf-8") as _fh:
    _RUN = json.load(_fh)["conditions"]["run_s2x4"]
RUN_ANKLE, RUN_TOE_OFF = _RUN["ankle_dorsi"], _RUN["toe_off"]
RUN_FWD, RUN_LEG = _RUN["pelvis_fwd_m"], _RUN["leg_length_m"]


def run_surge(phase):
    """Metros que la pelvis humana va adelante (+) o atrás (−) de su avance parejo, corriendo, en esa fase."""
    x = (phase % 1.0) * (len(RUN_FWD) - 1)
    i = min(int(x), len(RUN_FWD) - 2)
    return RUN_FWD[i] + (RUN_FWD[i + 1] - RUN_FWD[i]) * (x - i)


def run_ankle(phase):
    """Flexión dorsal del tobillo humano corriendo en esa fase del ciclo (0 = pisa), interpolada."""
    x = (phase % 1.0) * (len(RUN_ANKLE) - 1)
    i = min(int(x), len(RUN_ANKLE) - 2)
    return RUN_ANKLE[i] + (RUN_ANKLE[i + 1] - RUN_ANKLE[i]) * (x - i)


def load_setup():
    return MODEL["load_setup"](character_path("gait_setup.json"))


def save_setup(setup):
    MODEL["save_setup"](character_path("gait_setup.json"), setup)


# Ajustes para una sola marcha, encima de lo que deduce el modelo.
# jog (11-dic): el pie en el aire sigue a la canilla («jog-pies» fue lejos el mejor) y pisa con el talón
# 15° arriba, rodando a la planta en el primer 35 % del apoyo («jog-talon», el que mejor se ve), y la cadera
# avanza y se frena con la carrera medida ×1,5 («jog-s15»: con ×3 el ir y volver del cuerpo le quitaba fluidez).
# run (11-dic, «run-x1»): pie en el aire y cadera como el trote, y el pie apoyado recorre más (pisa más adelante y
# empuja más atrás, la rodilla recibe más doblada): con el tope de recorrido la carrera se veía corta y ordenada.
# Sin talón: con 8° la punta tarda un cuadro más en tocar, el juego detecta la pisada tarde y la frenada desde
# el pie derecho deslizaba 0,31 m/s (la prueba pide ≤ 0,30); sin talón, 0,15.
# Después «run-carga»: el talón sube desde el 30 % del apoyo, el pie termina más atrás y la pierna se estira entera
# al soltarse (rodilla 23°, tobillo −17°; antes 38° y −2°), con más rebote para cargar y soltar. Y «run-pie15»:
# en el aire el tobillo hace la curva medida ×1,5 (−27° a +11°), el pie se movía muy poco.
# 11-dic, «jog-22e» y un poco más rápido: 2,5 m/s (gait_setup), pasos más cortos y más seguidos (20 cuadros, 1,67 m),
# el cuerpo sube y baja 8 cm (eran 10) y va y viene 2,3 cm, y va más erguido (15° en total; eran 23,7). Con pasos
# largos (+10 a +30 %) y 6 cm se veía peor.
# «tempo» (11-dic): el ciclo dura menos y todo lo demás queda igual (paso, rebote, vaivén, inclinación), como si el
# clip se reprodujera más rápido. Son los ritmos ajustados jugando en el laboratorio de Godot, que
# reproducía todo a 1,2× y la locomoción además a su propio ritmo: caminar 1,0, trotar 1,15 y correr 1,25. Ahora
# vienen horneados en el clip y el juego los reproduce tal cual. Ver `retime`.
GAIT_TWEAKS = {"walk": {"tempo": 1.2},
               "jog": {"shank_follow": 1.0, "strike_up": 15.0, "strike_in": 0.35, "surge": 1.4375,
                       "stride_gain": 0.87, "stride_reach": 1.2, "bounce_gain": 1.176 * 0.8, "lean": 17.0, "tempo": 1.2 * 1.05,
                       # 12-dic (jog-h): más lento, braceo al 70 % en la misma posición, rebote al 80 % y orejas firmes
                       "arms_gain": 0.7, "ears": {"freq1": 15.0, "freq2": 11.0, "zeta": 1.0, "max_deg": 15},
                       # 12-dic (jog-n, brazos arms-04): zancada +20 %, la cadera gira ±9° sin irse de lado, el cuerpo
                       # se balancea apenas (la cabeza más que la cadera), hombros y pecho más quietos, la mano cruza
                       # menos por delante y el codo va más abierto: la mano va y viene en vez de dibujar un círculo
                       "yaw": 9.0, "sway": 0.012, "head_sway": 3.5, "shoulder_yaw": 3.3, "chest_yaw": 5.6,
                       "arm_cross": 16.8, "elbow": 60.0,
                       # 12-dic (jog-stop-b): frena a 15,5 m/s², 0,47 m en 0,25 s; antes ~7,8 m/s² en 0,91 m se sentía lenta
                       "stop_decel": 15.5},
               "run": {"shank_follow": 1.0, "surge": 1.5, "lift": 0.14, "duty": 0.28, "front": 0.32,
                       "off_start": 0.3, "off_down": 70.0, "back_reach": 0.99, "bounce_gain": 1.65 / 1.265,
                       "ankle_gain": 1.5, "tempo": 1.2 * 1.25}}



def derive_gait(gname, setup, rig):
    """Los números de una marcha y sus cifras legibles, deducidos de su velocidad y del estilo."""
    tweak = dict(GAIT_TWEAKS.get(gname, {}))
    style = dict(setup["style"], stride=setup["style"]["stride"] * tweak.pop("stride_gain", 1.0))
    g, info = MODEL["derive"](setup["speeds"][gname], style, rig.L1 + rig.L2, rig.hips_z, rig.hip_half_width)
    g["bounce"] *= tweak.pop("bounce_gain", 1.0)
    arms = tweak.pop("arms_gain", 1.0)          # braceo de esta marcha sola: hombro, brazo y codo (12-dic)
    for key in ("arm", "elbow_swing", "shoulder_yaw"):
        g[key] *= arms
    tempo = tweak.pop("tempo", 1.0)
    reach = tweak.pop("stride_reach", 1.0)       # pasos más largos en el mismo ciclo: va más rápido (12-dic, jog-n)
    g.update(tweak)
    if reach != 1.0:
        g["stride"] *= reach
        seconds = g["frames"] / FPS
        info.update(stride_m=round(g["stride"], 4), speed_m_s=round(g["stride"] / seconds, 3),
                    foot_travel_m=round(g["duty"] * g["stride"], 3))
    if tempo != 1.0:
        retime(g, info, tempo)
    return g, info


def retime(g, info, tempo):
    """Acorta el ciclo `tempo` veces sin tocar el paso: la marcha avanza `tempo` veces más rápido.

    Los cuadros son enteros, así que el ritmo real es el más cercano posible. Un ciclo de cuadros pares sigue par:
    caminando, la otra pierna repite el ciclo medio ciclo después, y con el objetivo fijado el paso lateral derecho
    es el izquierdo corrido medio ciclo (ver `strafe_plan`)."""
    n = g["frames"] / tempo
    n = 2 * round(n / 2) if g["frames"] % 2 == 0 else round(n)
    seconds = n / FPS
    info.update(frames=n, cycle_seconds=round(seconds, 4), speed_m_s=round(g["stride"] / seconds, 3),
                steps_per_minute=round(120 / seconds), tempo=round(g["frames"] / n, 4))
    g["frames"] = n


# Qué es cada número deducido de una marcha: (clave, grupo, nombre, mínimo, máximo, explicación).
PARAMS = [
    ("frames", "Ritmo", "Cuadros del ciclo", 20, 120, "Duración del ciclo completo (dos pasos) en cuadros a 60 fps. Menos cuadros = pasos más rápidos"),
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
    ("trail", "Pies", "Pie sigue atrás al despegar (m)", 0.0, 0.3, "Recién despegado, el pie continúa hacia atrás antes de venir adelante: la pierna de atrás queda más extendida en el aire"),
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

IDLE_FRAMES = 5 * FPS
# Cadenas de dos huesos que van con resorte (orejas, cola...) y sus constantes; un personaje puede no tener.
EARS = CHARACTER.get("springs") or dict(chains=[], freq1=6.0, freq2=4.5, zeta=0.5, max_deg=40)
EAR_CHAINS = [tuple(chain) for chain in EARS["chains"]]


# ---------------------------------------------------------------- utilidades
def sstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def cos2(x):
    return math.cos(2 * math.pi * x)


def held(c, k):
    """Un vaivén entre -1 y 1 que se demora en los extremos: k 0 lo deja igual, 0,5 es lo más que admite sin pasarse."""
    return c * (1 + k * (1 - c * c))


ROOT = "Root"


class Rig:
    def __init__(self, ob):
        self.ob = ob
        bones = ob.data.bones
        # `Root` (desde la v13) no entra en las fichas: las piernas se resuelven en el marco del cuerpo, con
        # la cadera como raíz, y `Root` lleva aparte el desplazamiento del cuerpo (root motion, `root_keys`).
        self.root = ROOT if ROOT in bones else None
        self.order = [b.name for b in bones if b.name != ROOT]      # padres antes que hijos
        self.par = {b.name: (b.parent.name if b.parent and b.parent.name != ROOT else None) for b in bones if b.name != ROOT}
        self.R = {b.name: b.matrix_local.to_3x3() for b in bones}
        self.H = {b.name: b.head_local.copy() for b in bones}
        self.T = {b.name: b.tail_local.copy() for b in bones}
        self.L1 = (self.H["LeftLowerLeg"] - self.H["LeftUpperLeg"]).length
        self.L2 = (self.H["LeftFoot"] - self.H["LeftLowerLeg"]).length
        self.ankle_z = self.H["LeftFoot"].z
        self.ankle_y = self.H["LeftFoot"].y
        self.rest_foot_x = self.H["LeftFoot"].x
        self.hips_z = self.H["Hips"].z
        self.hip_half_width = self.H["LeftUpperLeg"].x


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
        # strike_in: parte del apoyo en que el pie rueda del talón a la planta (11-dic: al trotar con 0,15 el
        # pie caía plano en un cuadro; tiene que recibir con el talón y rodar hacia los dedos)
        s1, s2 = g.get("strike_in", 0.15), g["off_start"]
        if s < s1 and g["strike_up"] > 0:                       # apoyo de talón
            a = math.radians(g["strike_up"] * (1 - sstep(s / s1)))
            f = (p - HEEL_BACK) + HEEL_BACK * math.cos(a) - az * math.sin(a)
            z = HEEL_BACK * math.sin(a) + az * math.cos(a)
            return f, z, -math.degrees(a), 0.0
        if s > 0.3:                                             # la pierna queda atrás y despega sobre la punta
            # ball_pivot 0: el pie gira alrededor del suelo bajo la base de los dedos, y esa articulación baja al
            # subir el talón (12 mm con 60°: los dedos se hunden en el suelo); 1: gira alrededor de la articulación
            # de los dedos, que queda a su altura y los dedos planos sobre el suelo (11-dic)
            zb = g.get("ball_pivot", 0.0) * rig.H["LeftToes"].z

            def ankle(gd):
                a = math.radians(gd)
                return ((p + BALL_FWD) - BALL_FWD * math.cos(a) + (az - zb) * math.sin(a),
                        zb + BALL_FWD * math.sin(a) + (az - zb) * math.cos(a))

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
            # off_push 0: el talón sube con sstep y llega quieto al despegue (el pie se frena justo al soltarse);
            # 1: sube cada vez más rápido hasta despegar (x²), como el tobillo que empuja (PLAYBOOK M2)
            x = (s - s2) / (1 - s2)
            push = g.get("off_push", 0.0)
            off = g["off_down"] * (sstep(x) + (x * x - sstep(x)) * push) if s > s2 else 0.0
            # Con max() la rodilla, casi estirada, se doblaba 20° en un cuadro cuando el despegue alcanzaba al
            # talón que ya subía; fundidos en off_soft grados el cambio se reparte en varios cuadros.
            k = g.get("off_soft", 0.0)
            gd = max(need, off)
            if k > 0:
                gd += (math.sqrt((need - off) ** 2 + k * k) - abs(need - off)) / 2 * min(1.0, gd / k)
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
    # land_ease: el pie llega frenando (sólo el final del vuelo); la rodilla termina de estirarse antes de pisar
    # (e + e² - e³ sale a la misma velocidad que e y llega con velocidad 0)
    e += (e * e - e ** 3) * g.get("land_ease", 0.0)
    # overshoot: el pie se pasa del punto de apoyo y vuelve hacia atrás al bajar (máximo hacia el 80 % del vuelo)
    # trail: recién despegado, el pie sigue yéndose hacia atrás antes de volver (máximo hacia el 20 % del vuelo)
    f = (f_a + (f_b - f_a) * e + g.get("overshoot", 0.0) * math.sin(math.pi * s ** 3)
         - g.get("trail", 0.0) * math.sin(math.pi * (1 - s) ** 3))
    # carry: el pie sigue alto en la segunda mitad del vuelo, lo que sube la rodilla adelante
    # lift_end < 1: el pie termina de bajar antes de pisar y llega rasante; la rodilla se estira mientras avanza
    # y no de golpe en el último cuadro
    # hover: a cuánto del suelo llega el talón a lift_end, para no rasparlo mientras termina de avanzar
    lift_end = g.get("lift_end", 1.0)
    sl = min(1.0, s / lift_end)
    hover = g.get("hover", 0.0) * (sl if s < lift_end else 1 - sstep((s - lift_end) / (1 - lift_end)))
    z = (z_a + (z_b - z_a) * sl + g["lift"] * math.sin(math.pi * sl ** g["lift_skew"]) + hover
         + g.get("carry", 0.0) * math.sin(math.pi * s ** 2.2))
    # early_flex 1 = la punta se endereza en la primera mitad del vuelo (caminar); 0 = pareja todo el vuelo
    flex = g.get("early_flex", 0.0)
    pitch = p_a + (p_b - p_a) * (s + (sstep(min(1.0, s / 0.5)) - s) * flex)
    # Los dedos se enderezan junto con el pie: si se enderezan antes, la punta baja y raspa el suelo
    toe = MODEL["mix"](-p_a * (1 - sstep(s / 0.4)), -max(0.0, pitch), flex)
    hold = g.get("swing_hold", 0.0)
    if hold > 0:
        # el pie sigue apuntando abajo hasta el 25 % del vuelo y se endereza hasta el 85 %; los dedos se
        # alinean con el pie en el primer cuarto; el tobillo sube si la punta quedaría cerca del suelo
        pitch = MODEL["mix"](pitch, p_a + (p_b - p_a) * sstep((s - 0.25) / 0.6), hold)
        toe = MODEL["mix"](toe, -p_a * (1 - sstep(s / 0.25)), hold)
        a, t = math.radians(pitch), math.radians(pitch + toe)
        toe_len = (rig.T["LeftToes"] - rig.H["LeftToes"]).length
        # clear_in: en qué fracción del vuelo la punta llega a toe_clear; desde 0, para que el tobillo no salte al
        # soltarse (con 5 cm de golpe subía 58 mm y la rodilla 24° en un cuadro, 11-dic)
        rise = g.get("clear_in", 0.0)
        clear = g["toe_clear"] * (min(1.0, s / rise) if rise > 0 else 1.0)
        zb = g.get("ball_pivot", 0.0) * rig.H["LeftToes"].z
        need = clear + zb + BALL_FWD * math.sin(a) + (az - zb) * math.cos(a) + max(0.0, toe_len * math.sin(t))
        z = max(z, MODEL["mix"](z, need, hold))
    return f, z, pitch, toe


def gait(u, g, rig, z0):
    d = g["duty"]
    lean = g["lean"]
    # Fase en que la pierna izquierda está más adelante. Brazos y pecho se mueven con esta fase, así
    # cada brazo va atrás justo cuando la pierna de su lado va adelante (ver `leg_phase`).
    ap = g.get("arm_phase", 0.03)

    def body(u):
        hb = cos2(2 * (u - d / 2))
        if g["flight"]:
            hb = -hb                                           # al correr, lo más bajo es el apoyo
        # surge: al correr la cadera se frena al pisar y se adelanta al empujar, mientras sube; el rebote queda
        # en diagonal hacia adelante (11-dic). Curva de la carrera medida, escalada a la altura de cadera, por surge.
        # Las dos piernas hacen lo mismo medio ciclo después: la curva medida ya trae los dos pasos.
        # surge_back < 1 achica sólo el tramo en que la cadera queda atrás (con ×3 el cuerpo se veía ir y volver)
        ahead = g.get("surge", 0.0) * run_surge(u) * rig.hips_z / RUN_LEG
        if ahead < 0:
            ahead *= g.get("surge_back", 1.0)
        return dict(
            hips_x=g["sway"] * cos2(u - d / 2), hips_z=z0 + g["bounce"] * hb, hips_f=g["hips_fwd"] + ahead,
            # roll_hold: el ladeo pasa rápido por el medio y se queda en cada lado, así la cadera se apoya en vez de mecerse;
            # roll_early: cuánto antes de la mitad del apoyo llega. arch: la pelvis se inclina y el pecho lo deshace, erguido (27-dic, la orca)
            yaw=-g["yaw"] * cos2(u), roll=-g["roll"] * held(cos2(u - d / 2 + g.get("roll_early", 0.0)), g.get("roll_hold", 0.0)),
            lean_h=0.4 * lean + g.get("arch", 0.0),
            # el torso cede un poco hacia adelante en cada apoyo y se recupera (dos veces por ciclo)
            sp_pitch=0.3 * lean - 0.5 * g["torso_bob"] * hb - 0.6 * g.get("arch", 0.0),
            ch_pitch=0.3 * lean - 0.5 * g["torso_bob"] * hb - 0.6 * g.get("arch", 0.0),
            head_yaw=0.25 * g["chest_yaw"] * cos2(u - ap),
            head_pitch=0.3 * lean + 0.5 * g["torso_bob"] * cos2(2 * (u - d / 2 - 0.06)),
        )

    def hip_joint(b, S):
        hips = Vector((b["hips_x"], rig.H["Hips"].y - b["hips_f"], b["hips_z"]))
        Dh = rot("Z", b["yaw"]) @ rot("Y", b["roll"]) @ rot("X", b["lean_h"])
        return hips + Dh @ (rig.H[S + "UpperLeg"] - rig.H["Hips"])

    sp = body(u)
    rel = (g["chest_yaw"] + g["yaw"]) * cos2(u - ap)
    sp["sp_yaw"] = sp["ch_yaw"] = rel / 2
    # la cabeza va de lado a lado sin que se mueva la cadera: columna y pecho se ladean un poco en cada paso (12-dic)
    sp["sp_roll"] = sp["ch_roll"] = -0.6 * sp["roll"] + 0.5 * g.get("head_sway", 0.0) * cos2(u - d / 2)
    for side, S, sg, ph in (("L", "Left", 1.0, 0.0), ("R", "Right", -1.0, 0.5)):
        f, z, pitch, toe = foot_state(u + ph, g, rig, sg, lambda phi, S=S, ph=ph: hip_joint(body(phi - ph), S))
        # Al correr, en el aire el pie sigue a la canilla con el tobillo de la carrera medida (11-dic). Antes
        # quedaba paralelo al suelo mientras la canilla apuntaba atrás: el tobillo doblado hacia arriba ~35°
        # en medio del vuelo, y los pies se veían tiesos. Entra después de soltarse y sale antes de pisar.
        follow, phi = g.get("shank_follow", 0.0), (u + ph) % 1.0
        if follow > 0 and phi > g["duty"]:
            s = (phi - g["duty"]) / (1 - g["duty"])
            w = follow * sstep(s / 0.15) * (1 - sstep((s - 0.75) / 0.25))
            ankle = Vector((sg * g["foot_x"], rig.ankle_y - f, z))
            knee, ankle2, _ = two_bone_ik(hip_joint(sp, S), ankle, rig.L1, rig.L2, Vector((0.0, -1.0, 0.0)))
            rest, now = rig.H[S + "Foot"] - rig.H[S + "LowerLeg"], ankle2 - knee
            shank = math.degrees(math.atan2(rest.y * now.z - rest.z * now.y, rest.y * now.y + rest.z * now.z))
            # ankle_gain exagera la curva medida (más movimiento del pie en el aire)
            human = run_ankle(RUN_TOE_OFF + s * (1 - RUN_TOE_OFF)) * g.get("ankle_gain", 1.0)
            pitch += (shank - human - pitch) * w
            # toe_flick: los dedos se levantan antes de pisar y vuelven a quedar rectos al tocar el suelo
            flick = g.get("toe_flick", 0.0)
            if flick > 0:
                toe -= flick * math.sin(math.pi * min(1.0, max(0.0, (s - 0.5) / 0.45))) ** 2
            # con la punta hacia abajo, el tobillo sube lo justo para que los dedos no atraviesen el suelo
            a, t = math.radians(pitch), math.radians(pitch + toe)
            toe_len = (rig.T["LeftToes"] - rig.H["LeftToes"]).length
            need = g["toe_clear"] + BALL_FWD * math.sin(a) + rig.ankle_z * math.cos(a) + max(0.0, toe_len * math.sin(t))
            z = max(z, need)
        sp[side + "_f"], sp[side + "_z"], sp[side + "_pitch"], sp[side + "_toe"] = f, z, pitch, toe
        # swing_out: con los pies juntos, el que pasa por el aire rodea al apoyado
        air = max(0.0, ((u + ph) % 1.0 - d) / (1 - d))
        sp[side + "_x"] = g["foot_x"] + g.get("swing_out", 0.0) * math.sin(math.pi * air) ** 2
        sp[side + "_toe_in"] = g.get("toe_in", 0.0)
        # el brazo se mueve desde el hombro: la clavícula acompaña, el codo llega tarde y la mano se arrastra
        sp[side + "_sh"] = g["shoulder_yaw"] * cos2(u - ph - ap)
        sp[side + "_arm"] = g["arm_bias"] + g["arm"] * cos2(u - ph - ap) - 0.7 * lean
        sp[side + "_in"] = g["arm_in"]
        # el brazo gira sobre su eje hacia adentro sólo en la mitad delantera del braceo
        sp[side + "_cross"] = g.get("arm_cross", 0.0) * (0.5 - 0.5 * cos2(u - ph - ap))
        sp[side + "_elbow"] = g["elbow"] - g["elbow_swing"] * cos2(u - ph - ap - g["elbow_lag"])
        sp[side + "_hand"] = 5 - g["hand_lag"] * math.sin(2 * math.pi * (u - ph - ap))
    return sp


def leg_phase(g, rig, z0):
    """En qué fase del ciclo la pierna izquierda está más adelante, tomando su vaivén completo.

    El pie no va y viene parejo: al correr llega adelante antes de pisar y sigue atrás después de
    despegar. Se toma la oscilación principal de su posición adelante-atrás (primer armónico), que
    es la que un braceo parejo puede acompañar de punta a punta.
    """
    a = b = 0.0
    samples = 64
    for i in range(samples):
        u = i / samples
        f = gait(u, g, rig, z0)["L_f"]
        a += f * math.cos(2 * math.pi * u)
        b += f * math.sin(2 * math.pi * u)
    return math.atan2(b, a) / (2 * math.pi)


def idle(t, rig):
    """Reposo en la fase t (0..1 = todo el ciclo de IDLE_FRAMES).

    Dos ritmos: el peso pasa despacio de una pierna a la otra (una vez por ciclo) y respira (dos
    veces). Todo parte de 0 en t = 0, que es la pose de la que salen y a la que llegan las demás.
    """
    shift = math.sin(2 * math.pi * t)                # peso hacia la pierna izquierda (+) o derecha (-)
    breath = math.sin(4 * math.pi * t)
    look = math.sin(2 * math.pi * t) * math.sin(math.pi * t) ** 2     # mira a un lado y vuelve, una vez por ciclo
    sp = dict(
        hips_x=0.014 * shift, hips_z=rig.hips_z - 0.012 - 0.004 * shift * shift + 0.003 * breath, hips_f=0.0,
        yaw=1.5 * shift, roll=1.8 * shift, lean_h=0.0, sp_pitch=1.0 + 0.8 * breath, ch_pitch=1.0 + 1.6 * breath,
        sp_yaw=-1.0 * shift, ch_yaw=-1.5 * shift, sp_roll=-1.2 * shift, ch_roll=-1.0 * shift,
        head_yaw=9.0 * look, head_pitch=-1.0 - 1.2 * breath,
    )
    for side, sg in (("L", 1.0), ("R", -1.0)):
        sp[side + "_f"], sp[side + "_z"], sp[side + "_pitch"], sp[side + "_toe"] = 0.0, rig.ankle_z, 0.0, 0.0
        sp[side + "_x"] = rig.rest_foot_x
        sp[side + "_toe_in"] = 0.0
        sp[side + "_sh"] = 1.5 * breath
        sp[side + "_arm"] = 2 + 2.0 * breath + 1.5 * sg * shift
        sp[side + "_in"] = 3.0 - 1.0 * breath
        sp[side + "_cross"] = 0.0
        sp[side + "_elbow"] = 14 + 3 * breath
        sp[side + "_hand"] = 5.0 + 2.0 * breath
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
        # una acción con el cuerpo dado vuelta (la rodada, acciones.py) pide "free_legs": el pie puede pasar por encima de la cadera
        ankle_z = sp[side + "_z"] if sp.get("free_legs") else smooth_min(sp[side + "_z"], hip.z - ANKLE_BELOW_HIP, 0.08)
        ankle = Vector((sg * sp[side + "_x"], rig.ankle_y - sp[side + "_f"], ankle_z))
        pole = Vector((0.0, -1.0, 0.0))        # la rodilla siempre apunta al frente: no se abre ni se cierra al pisar
        if side + "_knee_in" in sp:            # salvo el paso lateral, con la cadera girada: hacia donde apunta el pie
            pole = rot("Z", -sg * sp[side + "_knee_in"]) @ pole
        if sp.get("free_legs"):
            pole = Dh @ pole                   # con el cuerpo dado vuelta, al frente del cuerpo y no del mundo
        knee, ankle2, c = two_bone_ik(hip, ankle, rig.L1, rig.L2, pole)
        clamped = clamped or c
        d_th = (rig.H[S + "LowerLeg"] - rig.H[S + "UpperLeg"]).normalized()
        d_sh = (rig.H[S + "Foot"] - rig.H[S + "LowerLeg"]).normalized()
        D[S + "UpperLeg"] = d_th.rotation_difference((knee - hip).normalized()).to_matrix()
        D[S + "LowerLeg"] = d_sh.rotation_difference((ankle2 - knee).normalized()).to_matrix()
        Dft = rot("Z", -sg * sp[side + "_toe_in"]) @ rot("X", sp[side + "_pitch"])
        D[S + "Foot"], D[S + "Toes"] = Dft, Dft @ rot("X", sp[side + "_toe"])
    for b in rig.order:
        p = rig.par[b]
        if b not in D:                         # hueso que el generador no anima (orejas, dedos...): sigue a su padre
            D[b] = D[p]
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


# ------------------------------------------------- frenadas y giros: pisadas planificadas
# Un ciclo se repite, así que basta una fórmula por fase. Una frenada o un giro no: el cuerpo
# recorre una distancia conocida mientras frena, y cada pie tiene que quedar clavado en el suelo
# mientras apoya. Aquí se decide dónde y cuándo pisa cada pie (en el suelo, no respecto al cuerpo)
# y de ahí sale la pose. El juego mueve al personaje con el mismo perfil (va en el .json).
BRAKE_LIMIT = 9.0        # m/s²: si frenar así cabe en el paso que ya está apoyado, no hace falta otro paso
TURN_SECONDS = 0.3       # arranque con media vuelta: lo que tarda en dar la vuelta
TURN_HOLD_SHARE = 0.6    # y la parte de la vuelta que da en el lugar antes de que el cuerpo salga
STOP_LAND_SHARE = 0.7    # con `stop_decel`, el pie de freno no pisa antes de esta parte de la frenada: el juego entra a la frenada ~4 cuadros adentro, y con 4 cuadros de vuelo la punta saltaba 53 cm por cuadro
MIRROR_NEGATE = ("hips_x", "yaw", "roll", "sp_yaw", "ch_yaw", "sp_roll", "ch_roll", "head_yaw")


def mirror_spec(sp):
    """La misma pose con izquierda y derecha cambiadas."""
    out = {}
    for k, v in sp.items():
        if k.startswith("L_"):
            out["R_" + k[2:]] = v
        elif k.startswith("R_"):
            out["L_" + k[2:]] = v
        else:
            out[k] = -v if k in MIRROR_NEGATE else v
    return out


LAND_SHARE = 0.8        # parte del vuelo en que el pie que va a apoyarse termina de avanzar; el resto baja en vertical
START_RATE = 0.5        # velocidad del primer cuadro del arranque, como parte de la del ciclo (12-dic)
START_BLEND = 0.5       # parte del arranque en que la pose sale del reposo
START_KICK = 0.0        # inclinación extra a mitad del arranque, como parte de la de la marcha (era 0.3; 12-dic: sin ella el toque corto no se ve como solo inclinarse)
START_LEAD = 0.04       # el arranque al caminar empieza este tanto del ciclo después del despegue: el pie ya va subiendo
LIFT_SHARE = 0.2        # parte del primer paso del arranque en que el pie sólo sube, antes de avanzar
STEP_CLEAR = 0.03       # metros que sube como mínimo un paso de frenada o de giro (12-dic: el paso con que el pie
                        # se acomoda al ancho de reposo subía 11 mm y el juego lo seguía viendo apoyado)


def pin_feet(specs, path, rig, g):
    """Deja quieto en el suelo el pie que el clip arrastra apoyado (12-dic). El arranque mezcla la pose de reposo con
    la del ciclo, y en la mezcla el pie apoyado se deslizaba hasta 31 cm: el juego lo retenía y quedaba atrás.

    Por cada pie se mira dónde queda en el suelo (el avance de `path` más el del pie). Mientras el tobillo está
    abajo, el pie se queda en un punto: donde termina ese apoyo si el clip termina apoyado o si el apoyo empieza en el
    cuadro 0 (entonces el pie sale del reposo con un paso de verdad hasta ese punto), y si no donde empezó. Lo que
    cambia la posición se reparte en el vuelo siguiente o en el anterior, donde no se nota."""
    last = len(specs) - 1
    az, zb = rig.ankle_z, g.get("ball_pivot", 0.0) * rig.H["LeftToes"].z

    def touch(sp, side):
        """Cuánto más adelante que con el pie plano está el punto que toca el suelo (el talón al pisar, la base de
        los dedos al despegar) y a qué altura tendría que estar el tobillo para que lo toque (ver `foot_state`)."""
        a = math.radians(sp[side + "_pitch"])
        if a > 0:
            return (BALL_FWD * math.cos(a) - (az - zb) * math.sin(a) - BALL_FWD,
                    zb + BALL_FWD * math.sin(a) + (az - zb) * math.cos(a))
        a = -a
        return HEEL_BACK - HEEL_BACK * math.cos(a) + az * math.sin(a), HEEL_BACK * math.sin(a) + az * math.cos(a)

    for side in ("L", "R"):
        contact = [touch(sp, side) for sp in specs]
        fwd = [path[i][1] + specs[i][side + "_f"] + contact[i][0] for i in range(last + 1)]
        lat = [path[i][0] + specs[i][side + "_x"] for i in range(last + 1)]
        down = [specs[i][side + "_z"] < contact[i][1] + 0.004 for i in range(last + 1)]
        segments = []
        for i in range(last + 1):
            if down[i] and (i == 0 or not down[i - 1]):
                segments.append([i, i])
            elif down[i]:
                segments[-1][1] = i
        pinned = [None] * (last + 1)
        stepped = []
        for a, b in segments:
            far = math.hypot(fwd[b] - fwd[a], lat[b] - lat[a]) > 0.03
            anchor = b if b == last or (a == 0 and far) else a
            k = a
            if a == 0 and far:                     # sale del reposo: un paso de verdad hasta donde apoya
                k = min(b, max(round(0.45 * (b - a)), 6 * F30))
                stepped.append((0, k, fwd[0], lat[0], fwd[anchor], lat[anchor]))
            for j in range(k, b + 1):
                pinned[j] = (fwd[anchor], lat[anchor])
        offset = [None] * (last + 1)
        for j in range(last + 1):
            if pinned[j] is not None:
                offset[j] = (pinned[j][0] - fwd[j], pinned[j][1] - lat[j])
        known = [j for j in range(last + 1) if offset[j] is not None]
        for j in range(last + 1):
            if offset[j] is not None:
                continue
            before = max((k for k in known if k < j), default=None)
            after = min((k for k in known if k > j), default=None)
            if before is None and after is None:
                offset[j] = (0.0, 0.0)
            elif before is None:
                offset[j] = offset[after]
            elif after is None:
                offset[j] = offset[before]
            else:
                w = sstep((j - before) / (after - before))
                offset[j] = tuple(offset[before][t] + (offset[after][t] - offset[before][t]) * w for t in (0, 1))
        for a, k, f0, l0, f1, l1 in stepped:     # el paso: sube en vertical, avanza y baja en vertical
            for j in range(a, k):
                s_ = (j - a) / (k - a)
                e = sstep(min(1.0, max(0.0, (s_ - LIFT_SHARE) / (LAND_SHARE - LIFT_SHARE))))
                offset[j] = (f0 + (f1 - f0) * e - fwd[j], l0 + (l1 - l0) * e - lat[j])
                specs[j][side + "_z"] = max(specs[j][side + "_z"], rig.ankle_z + STEP_CLEAR * math.sin(math.pi * s_) ** 2)
        for j in range(last + 1):
            specs[j][side + "_f"] += offset[j][0]
            specs[j][side + "_x"] += offset[j][1]
    return specs


def stop_plan(g):
    """Tiempos de la frenada, en cuadros. Sólo cuentas (lo usa también el exportador).

    Caminando, el pie de atrás se junta con el que ya está apoyado. Trotando o corriendo eso no
    alcanza: hay un paso de freno (el otro pie se clava adelante) y después se juntan.
    """
    T = g["frames"] / FPS
    v0 = g["stride"] / T
    p0 = g["duty"] * g["stride"] * g["front"]
    if "stop_m" in g and g["stop_m"] <= p0:
        # 17-dic: frenada en seco: el cuerpo se detiene antes de llegar al pie que ya está apoyado adelante, sin paso
        # de freno; los pies se juntan después
        brake = max(3 * F30, round(2 * g["stop_m"] / v0 * FPS))
        return dict(step=False, v0=v0, land=0, brake=brake, distance=g["stop_m"])
    if "stop_m" in g:
        g = dict(g, stop_decel=v0 * v0 / (2 * g["stop_m"]))
    if g["duty"] > 0.5 or v0 * v0 / (2 * BRAKE_LIMIT) <= 1.3 * p0:
        brake = max(3 * F30, round(2 * p0 / v0 * FPS))
        return dict(step=False, v0=v0, land=0, brake=brake, distance=p0)
    land = max(2 * F30, round(0.4 * T * FPS))                     # cuadro en que pisa el pie de freno
    t1 = land / FPS
    front = max(0.15, min(0.32, 0.075 * v0))                  # cuánto por delante del cuerpo pisa
    b = 2 * t1 + 2 * front / v0
    brake = max(land + 3 * F30, round((b + math.sqrt(b * b - 4 * t1 * t1)) / 2 * FPS))
    if "stop_decel" in g:
        # frenada más seca (m/s²): el pie de freno pisa antes, para que igual caiga `front` por delante del cuerpo
        brake = round(v0 / g["stop_decel"] * FPS)
        ahead = 1 - math.sqrt(min(1.0, front / (v0 * brake / FPS / 2)))
        land = max(2 * F30, round(STOP_LAND_SHARE * brake), min(land, round(brake * ahead)))
        brake = max(brake, land + 3 * F30)
    return dict(step=True, v0=v0, land=land, brake=brake, distance=v0 * brake / FPS / 2)


# 12-dic: variantes del giro en redondo al trote para el visor. Regla: el ombligo es el centro de gravedad; al
# avanzar va adelante, y al frenar, aunque las piernas hagan la fuerza, es él el que cambia el movimiento: se yergue
# (se echa atrás contra el impulso) y a la vez baja. Antes el torso pasaba de inclinado adelante a inclinado hacia la
# salida sin echarse atrás, y la cadera apenas bajaba. `cog_back` en grados, `cog_drop` en metros.
# Se usa p5 (echado atrás 14°, 5 cm más bajo, poco inclinado al girar) y luego q3: gira en la punta del pie, con el
# talón 25° arriba (`pivot_ball`) que sube hasta 60° al soltarse (`pivot_push`). Con el pie plano hasta el final la
# pierna quedaba recta y al despegar la rodilla saltaba 15° por cuadro. Se aplica al trote y a la carrera.
PIVOT_BODY = dict(cog_back=14.0, cog_drop=0.05, turn_lean=0.3, pivot_ball=25.0, pivot_push=60.0, pivot_skid_out=0.10,
                  # 16-dic, la salida (n5): el cuerpo sale disparado (`pivot_burst`, `pivot_burst_time`) al 100 % de
                  # la velocidad (`pivot_exit`), tirado hacia adelante (`pivot_drive`, grados) y subiendo la cadera
                  # (`pivot_extend`, m) para que la pierna de apoyo se estire del todo; al soltarse el pie despega
                  # (`pivot_peel`, m) y sube en arco hacia atrás con la pierna recta (`pivot_kick_back`, m;
                  # `pivot_f_hold`) y recién después se recoge, suave.
                  pivot_rise=True, pivot_accel=0.30, pivot_burst=3.0, pivot_burst_time=0.12, pivot_exit=1.0,
                  pivot_drive=8.0, pivot_lift_late=0, pivot_extend=0.03, pivot_peel=0.04, pivot_f_hold=0.3,
                  pivot_kick_back=0.05)
# Regla: el pie de apoyo, al cambiar de dirección, tiene que quedar lejos del centro; la pierna en el aire como
# estaba. Descartados: abrir la pierna libre al dar la vuelta y alejar el cuerpo del pie (es el pie el que pisa más
# lejos). El pie ya pisó al empezar (viene del trote): derrapa hacia afuera mientras frena,
# junto con el derrape hacia adelante que ya tenía. `pivot_skid_out`, en metros: 0,10 (c2).
# 16-dic, la salida: recoger menos la pierna al soltarse no cambió nada; el problema era que el cuerpo no avanzaba.
# Con el cuerpo acelerando parejo desde cero el pie se soltaba con el cuerpo quieto y la rodilla «se rompía»; con la
# pierna sin estirarse del todo no se veía bien; con la pierna trabada en su largo la punta se despegaba de un tirón;
# con 0,44 s de salida la aceleración era larga. Se usa n5 al trote.
# La carrera (más rápida, frena más) con n5 tal cual: la pierna de apoyo quedaba trabada recta y el pie mucho tiempo
# en el aire. Se usa v3: salida más corta (`pivot_accel`), arrancada menos violenta (`pivot_burst` 2) y el pie de
# apoyo soltándose un cuadro antes; el pie que da la vuelta en el aire termina el giro ya levantado y con la punta
# arriba (`pivot_land_heel` grados, `pivot_free_lift` m) y después sólo la pierna se estira
# hacia adelante (`pivot_free_reach` m) para caer con el talón. Descartados: llevar el pie adelante sin estirar la
# pierna (casi no cambiaba la rodilla), bajar la cadera al salir y alargar la arrancada (perdían dinamismo), y mover
# pie y rodilla juntos después del giro (la pierna parecía un látigo; con 22 cm o más de estirón se trababa recta).
PIVOT_GAIT = dict(run=dict(pivot_accel=0.22, pivot_burst=2.0, pivot_lift_late=-1, pivot_land_heel=55.0,
                           pivot_free_lift=0.03, pivot_free_reach=0.15, pivot_free_fwd=0.06))


def pivot_knobs(gname, g):
    """La marcha con los ajustes del giro en redondo: los comunes y los de esa marcha."""
    return {**g, **PIVOT_BODY, **PIVOT_GAIT.get(gname, {})}


def pivot_plan(g):
    """Tiempos del giro en redondo (frena, gira sobre el pie de freno y sale hacia el otro lado). None si la marcha no lo tiene."""
    if not stop_plan(g)["step"]:
        return None
    # Regla: manda el pie que acaba de tocar el suelo cuando se pide la vuelta.
    # Si es el izquierdo se gira en el sentido del reloj (a la derecha); si es el derecho, al revés.
    # Para que eso no cruce las piernas, ese mismo pie es el que frena y sobre el que se gira: no hay
    # un paso de freno aparte. Frenar en un solo paso desde la carrera no alcanza con el pie clavado,
    # así que el pie DERRAPA hacia adelante mientras el cuerpo frena (`skid`), y queda un poco por
    # delante del cuerpo para empujar de vuelta. El otro pie da la vuelta en el aire, recogido, y es
    # el primero en pisar hacia el otro lado.
    # El clip normal sale con el izquierdo recién apoyado (fase 0), gira a la derecha (turn_sign -1) y
    # termina cuando pisa el derecho (fase 0,5 del ciclo); el espejo, todo al revés.
    # Después de girar el pie de apoyo tiene que seguir de su lado: el cuerpo se corre hacia ese pie
    # dos anchos de pisada mientras gira (el juego aplica ese corrimiento).
    T = g["frames"] / FPS
    v0 = g["stride"] / T
    p0 = g["duty"] * g["stride"] * g["front"]
    # Ritmo: con 21 m/s² y 0,23 s de salida quedaba un poco rápido.
    brake = max(5 * F30, round(v0 / 16.0 * FPS))                 # frena a unos 16 m/s²: 0,27 s desde la carrera
    distance = v0 * brake / FPS / 2
    accel = round(g.get("pivot_accel", 0.30) * FPS)
    # El pie de apoyo no se levanta antes de que el cuerpo avance; `pivot_lift_late`: cuadros
    # más que se queda empujando mientras el cuerpo sale
    return dict(step=True, v0=v0, land=0, brake=brake, distance=distance, skid=max(0.0, distance + 0.10 - p0),
                turn_sign=-1.0, turn_start=F30, turn_end=brake + 2 * F30, side_shift=2 * g["foot_x"],
                lift=brake + 3 * F30 + g.get("pivot_lift_late", 0), end=brake + accel, accel=accel, exit_speed=g.get("pivot_exit", 0.75) * v0, exit_phase=0.5)


def mirror_path(path):
    """El recorrido de `Root` de la versión en espejo: izquierda y derecha cambiadas, el giro al revés."""
    return [(-left, forward, -theta) for left, forward, theta in path]


def turn_plan(g):
    """Arranque con media vuelta (12-dic): desde quieto o casi, gira 180° sobre el pie izquierdo en el lugar
    mientras el derecho da la vuelta en el aire, y sale hacia el otro lado como al terminar el giro en redondo.
    Sin él, pedir la dirección contraria al arrancar hacía avanzar y rotar a la vez (una «C»)."""
    T = g["frames"] / FPS
    v0 = g["stride"] / T
    turn_end = round(TURN_SECONDS * FPS)
    hold = round(TURN_HOLD_SHARE * turn_end)                  # el cuerpo no se mueve hasta llevar esta parte de la vuelta
    accel = round(0.30 * FPS)
    return dict(step=True, v0=v0, land=0, brake=hold, distance=0.0, skid=0.0, turn_sign=-1.0, turn_start=F30,
                turn_end=turn_end, lift=turn_end + F30, end=hold + accel, accel=accel, exit_speed=0.75 * v0, exit_phase=0.5)


def planned_clip(g, rig, z0, base, kind, path_out=None):
    """Fichas de una frenada ("stop") o un giro en redondo ("pivot"), saliendo del cuadro 0 del ciclo.

    Sale con el pie izquierdo recién apoyado adelante; la versión con el derecho es el espejo.
    Suelo: x hacia donde iba, y hacia su izquierda. El giro es hacia la izquierda.
    """
    turn = kind == "turn"
    pivot = kind == "pivot" or turn
    plan = turn_plan(g) if turn else pivot_plan(g) if pivot else stop_plan(g)
    if turn:
        plan["side_shift"] = 2 * rig.rest_foot_x
    n, T = int(g["frames"]), g["frames"] / FPS
    S, d, w, az, lean = g["stride"], g["duty"], g["foot_x"], rig.ankle_z, g["lean"]
    v0, dist = plan["v0"], plan["distance"]
    travel = d * S
    p0 = travel * g["front"]
    back_max = travel - p0
    brake_i, land_i = plan["brake"], plan["land"]
    D = brake_i / FPS
    loop0 = gait(0.0, g, rig, z0)

    def body_x(t):
        if t <= D:
            return dist * (1 - (1 - t / D) ** 2)
        if pivot and "pivot_burst" in g:
            # Si al salir el cuerpo no avanza, la rodilla parece romperse. Sale disparado: la
            # velocidad sube 1 − (1 − u)^p, casi toda en los primeros cuadros, mientras el pie empuja
            # `pivot_burst_time`: segundos que acelera el cuerpo; el clip puede durar más, para recoger la pierna suave
            ta, p = g.get("pivot_burst_time", plan["accel"] / FPS), g["pivot_burst"]
            u = min(1.0, (t - D) / ta)
            run = ta * (u - (1 - (1 - u) ** (p + 1)) / (p + 1)) + max(0.0, t - D - ta)
            return dist - plan["exit_speed"] * run
        if pivot:                                              # ya mira al otro lado: acelera de vuelta
            return dist - plan["exit_speed"] * (t - D) ** 2 / (2 * plan["accel"] / FPS)
        return dist

    def theta(i):
        if not pivot:
            return 0.0
        return plan["turn_sign"] * math.pi * turned(i)

    def turned(i):
        """Cuánto de la vuelta lleva (0..1)."""
        return sstep((i - plan["turn_start"]) / (plan["turn_end"] - plan["turn_start"])) if pivot else 0.0

    def body_y(i):
        return plan["side_shift"] * turned(i) if pivot else 0.0      # hacia el pie de apoyo (el izquierdo)

    # Las fichas miden "adelante" desde el tobillo en reposo, que no está justo bajo el origen del
    # personaje. El juego gira al personaje sobre su origen, así que el suelo se mide desde ahí.
    origin = rig.ankle_y

    def to_body(P, i):
        """Punto del suelo visto desde el cuerpo: (adelante, a la izquierda), como lo usan las fichas."""
        dx, dy = P[0] - body_x(i / FPS), P[1] - body_y(i)
        c, s = math.cos(theta(i)), math.sin(theta(i))
        return dx * c + dy * s + origin, -dx * s + dy * c

    def loop_pose(sp, side, lat):
        return dict(f=sp[side + "_f"], lat=lat, z=sp[side + "_z"], pitch=sp[side + "_pitch"], toe=sp[side + "_toe"], yaw=0.0)

    def plant(a, b, ankle, yaw=None, strike=0.0, slide=None):
        """Pie apoyado entre los cuadros a y b; `ankle` es dónde queda el tobillo con el pie plano.

        `slide(i)`: metros que el pie ha derrapado hacia adelante en el cuadro i (sólo el giro en redondo).
        """
        yaw0 = yaw(a) if yaw else 0.0
        ball = (ankle[0] - origin + BALL_FWD * math.cos(yaw0), ankle[1] + BALL_FWD * math.sin(yaw0))
        return dict(kind="plant", a=a, b=b, ball=ball, yaw=yaw or (lambda i: 0.0), strike=strike, slide=slide or (lambda i: 0.0))

    def ball_at(seg, i):
        # el pie de giro derrapa adelante y, al cambiar de dirección, también hacia afuera: queda lejos del centro
        # (el pie de apoyo tiene que pisar más lejos)
        out = g.get("pivot_skid_out", 0.0) * seg["slide"](i) / plan["skid"] if plan.get("skid") else 0.0
        return seg["ball"][0] + seg["slide"](i), seg["ball"][1] - out

    # --- plan de pisadas de cada pie
    left = [plant(0, 9999, (p0, w), strike=g["strike_up"])]
    if pivot:
        end = plan["end"]
        loop_end = gait(plan["exit_phase"], g, rig, z0)

        def foot_yaw(i):                 # el pie gira en el suelo con el cuerpo, un poco atrasado
            return theta(i) - plan["turn_sign"] * math.radians(30) * math.sin(math.pi * turned(i))

        def skid(i):
            return plan["skid"] * body_x(min(i / FPS, D)) / dist if dist > 0 else 0.0

        if turn:
            stand = (0.0, rig.rest_foot_x)
            free = loop_pose(base, "R", -rig.rest_foot_x)
        else:
            stand = (p0, w)
            free = loop_pose(loop0, "R", -w)
        left = [plant(0, plan["lift"], stand, yaw=foot_yaw, strike=0.0 if turn else g["strike_up"], slide=skid),
                dict(kind="swing", a=plan["lift"], b=end, lift=0.5, finish=loop_pose(loop_end, "L", w))]
        right = [dict(kind="swing", a=0, b=end, lift=0.0, start=free, finish=loop_pose(loop_end, "R", -w))]
    elif plan["step"]:
        lift_l = min(next(i for i in range(1, brake_i) if body_x(i / FPS) >= p0 + 0.9 * back_max or i >= land_i + F30), brake_i - 2 * F30)
        close = brake_i + 3 * F30
        end = close + 7 * F30
        left[0]["b"] = lift_l
        left += [dict(kind="swing", a=lift_l, b=close, lift=0.6), plant(close, end, (dist, rig.rest_foot_x))]
        right = [dict(kind="swing", a=0, b=land_i, lift=0.0, start=loop_pose(loop0, "R", -w)),
                 plant(land_i, end, (dist, -rig.rest_foot_x), strike=12.0)]
    else:
        lift_r = max(0, round((d - 0.5) * n))
        close = lift_r + max(4 * F30, round(0.85 * (1 - d) * n))
        settle = max(brake_i, close) + F30                     # el pie que ya estaba apoyado se acomoda al ancho de reposo
        end = settle + 10 * F30
        left[0]["b"] = settle
        left += [dict(kind="swing", a=settle, b=settle + 5 * F30, lift=0.4), plant(settle + 5 * F30, end, (dist, rig.rest_foot_x))]
        if d > 0.5:
            right = [plant(0, lift_r, (p0 - travel * 0.5 / d, -w)), dict(kind="swing", a=lift_r, b=close, lift=0.6)]
        else:
            right = [dict(kind="swing", a=0, b=close, lift=0.0, start=loop_pose(loop0, "R", -w))]
        right.append(plant(close, end, (dist, -rig.rest_foot_x)))

    # --- cuerpo: la parte de arriba sigue al ciclo y se va calmando; se suma el gesto de frenar
    specs = []
    for i in range(end + 1):
        t = i / FPS
        if pivot:
            if turn:                                           # sale del reposo y termina en el ciclo
                sp = blend(gait(plan["exit_phase"] * i / end, g, rig, z0), base, 1 - sstep(i / end))
            else:
                sp = blend(gait(plan["exit_phase"] * i / end, g, rig, z0), base, 0.6 * math.sin(math.pi * i / end) ** 2)
            turning = math.sin(theta(i))                       # 0 antes y después de la vuelta, ±1 a la mitad (signo = lado)
            # inclinación hacia donde va a salir, fija en el suelo; a media vuelta se tira todavía más.
            # El giro en redondo viene frenando (echado atrás); el arranque con media vuelta parte derecho.
            start_tilt = lean * sstep(t / D) if turn else -lean + 2 * lean * sstep(t / D)
            # el ombligo (centro de gravedad) es el que frena: se echa atrás contra el impulso y baja (12-dic)
            braking = 0.0 if turn else math.sin(math.pi * min(t / (1.3 * D), 1.0)) ** 2
            tilt = start_tilt + g.get("turn_lean", 0.7) * lean * abs(turning) + g.get("cog_back", 0.0) * braking
            if not turn and g.get("pivot_drive"):              # se tira hacia la salida mientras el pie empuja (16-dic)
                a0 = plan["turn_end"] - 3 * F30
                tilt += g["pivot_drive"] * math.sin(math.pi * max(0.0, min(1.0, (i - a0) / (end - a0)))) ** 2
            if not turn and g.get("pivot_extend"):
                # La pierna de apoyo tiene que estirarse del todo al despegar; la cadera sube al
                # soltarse el pie (en el trote la pierna llega al 98 % de su largo; acá quedaba en el 91 %)
                a0 = plan["turn_end"]
                sp["hips_z"] += g["pivot_extend"] * math.sin(math.pi * max(0.0, min(1.0, (i - a0) / (end - a0)))) ** 2
            sp["hips_z"] -= g.get("cog_drop", 0.0) * braking
            fwd, side = -tilt * math.cos(theta(i)), tilt * turning
            sp.update(lean_h=0.4 * fwd, sp_pitch=0.3 * fwd, ch_pitch=0.3 * fwd, head_pitch=0.3 * fwd)
            sp["roll"] += 0.5 * side
            sp["sp_roll"] += 0.25 * side
            sp["ch_roll"] += 0.25 * side
            # La cabeza y el pecho van primero: miran hacia donde va a girar desde el primer cuadro,
            # antes de que el cuerpo empiece la vuelta. Es lo que hace que responda de inmediato.
            ahead = plan["turn_sign"] * sstep(i / max(2.0 * F30, plan["turn_start"])) * (1 - turned(i))
            sp["head_yaw"] += 30.0 * turning + 35.0 * ahead
            sp["ch_yaw"] += 8.0 * turning + 12.0 * ahead
            sp["sp_yaw"] += 6.0 * ahead
            sp["hips_z"] -= (0.04 + 0.008 * v0) * math.sin(math.pi * max(0.0, min(1.0, (i - 0.3 * land_i) / (end - 0.3 * land_i)))) ** 2
        else:
            sp = blend(gait(body_x(t) / S, g, rig, z0), base, sstep(t / (D + 0.1)))
            lean_back = math.sin(math.pi * min(t / D, 1.0)) ** 2 * min(1.0, v0 / 3)
            sp["lean_h"] -= 0.45 * lean * lean_back            # el torso se echa atrás para frenar
            sp["ch_pitch"] -= 0.2 * lean * lean_back
            sp["ch_pitch"] += 2.0 * min(1.0, v0 / 3) * math.sin(math.pi * max(0.0, min(1.0, (t - D) / 0.3)))   # y cabecea al detenerse
            sp["hips_z"] -= (0.008 + 0.008 * v0) * math.sin(math.pi * min(t / (D + 0.15), 1.0)) ** 2
        specs.append(sp)

    def hip_joint(sp, S_):
        hips = Vector((sp["hips_x"], rig.H["Hips"].y - sp["hips_f"], sp["hips_z"]))
        Dh = rot("Z", sp["yaw"]) @ rot("Y", sp["roll"]) @ rot("X", sp["lean_h"])
        return hips + Dh @ (rig.H[S_ + "UpperLeg"] - rig.H["Hips"])

    def segment(segs, i, kind):
        return next((s for s in segs if s["kind"] == kind and s["a"] <= i <= s["b"]), None)

    # --- la cadera baja lo necesario para que el pie apoyado adelante alcance el suelo (suavizado)
    reach = (rig.L1 + rig.L2) * 0.994
    deficit = [0.0] * (end + 1)
    for i, sp in enumerate(specs):
        for segs, S_ in ((left, "Left"), (right, "Right")):
            seg = segment(segs, i, "plant")
            if seg is None:
                continue
            yaw = seg["yaw"](i)
            ball = ball_at(seg, i)
            f, lat = to_body((ball[0] - BALL_FWD * math.cos(yaw), ball[1] - BALL_FWD * math.sin(yaw)), i)
            if f < -0.05:
                continue                                       # el pie que queda atrás levanta el talón, no baja la cadera
            hip = hip_joint(sp, S_)
            flat = math.hypot(lat - hip.x, (rig.ankle_y - f) - hip.y)
            allowed = az + math.sqrt(max(reach * reach - flat * flat, 0.01)) + (sp["hips_z"] - hip.z)
            deficit[i] = max(deficit[i], sp["hips_z"] - allowed)
    for _ in range(2):
        w = 2 * F30
        spread = [max(deficit[max(0, i - w):i + w + 1]) for i in range(end + 1)]
        deficit = [sum(spread[max(0, i - w):i + w + 1]) / len(spread[max(0, i - w):i + w + 1]) for i in range(end + 1)]
    for i, sp in enumerate(specs):
        sp["hips_z"] -= deficit[i]

    # --- pies
    def planted_pose(seg, i, S_, sg):
        yaw = seg["yaw"](i)
        direction = (math.cos(yaw), math.sin(yaw))
        ball = ball_at(seg, i)
        hip = hip_joint(specs[i], S_)
        landed = (i - seg["a"]) / max(1.0 * F30, 0.15 * d * n)
        if seg["strike"] > 0 and landed < 1:
            a = math.radians(seg["strike"] * (1 - sstep(landed)))            # apoya el talón y baja la planta
            heel = (ball[0] - (BALL_FWD + HEEL_BACK) * direction[0], ball[1] - (BALL_FWD + HEEL_BACK) * direction[1])
            r = HEEL_BACK * math.cos(a) - az * math.sin(a)
            f, lat = to_body((heel[0] + r * direction[0], heel[1] + r * direction[1]), i)
            return dict(f=f, lat=lat, z=HEEL_BACK * math.sin(a) + az * math.cos(a), pitch=-math.degrees(a), toe=0.0,
                        yaw=math.degrees(yaw - theta(i)))

        def ankle(up):                                                       # gira sobre la base de los dedos
            a = math.radians(up)
            r = BALL_FWD * math.cos(a) - az * math.sin(a)
            f, lat = to_body((ball[0] - r * direction[0], ball[1] - r * direction[1]), i)
            return f, lat, BALL_FWD * math.sin(a) + az * math.cos(a)

        def too_far(up):
            f, lat, z = ankle(up)
            return (Vector((lat, rig.ankle_y - f, z)) - hip).length > (rig.L1 + rig.L2) * g.get("back_reach", 0.992)

        up = 0.0
        if pivot and not turn and seg is left[0]:
            # gira sobre la base de los dedos y el talón sigue subiendo hasta soltarse: plano hasta el final, la
            # pierna se estiraba a 152° y al despegar la rodilla se doblaba 15° por cuadro (12-dic)
            ramp = sstep((i - plan["turn_start"]) / 10.0)
            push = sstep((i - (plan["lift"] - 8)) / 8.0)
            up = g.get("pivot_ball", 0.0) * ramp + max(0.0, g.get("pivot_push", 0.0) - g.get("pivot_ball", 0.0)) * push
        if too_far(up):
            lo, hi = up, 70.0
            for _ in range(24):
                mid = (lo + hi) / 2
                if too_far(mid):
                    lo = mid
                else:
                    hi = mid
            up = hi
        f, lat, z = ankle(up)
        return dict(f=f, lat=lat, z=z, pitch=up, toe=-up, yaw=math.degrees(yaw - theta(i)))

    def foot_pose(segs, i, S_, sg):
        seg = segment(segs, i, "plant")
        if seg is not None:
            return planted_pose(seg, i, S_, sg)
        seg = segment(segs, i, "swing")
        a, b = seg["a"], seg["b"]
        first = seg.get("start") or planted_pose(segment(segs, a, "plant"), a, S_, sg)
        last = seg.get("finish") or planted_pose(segment(segs, b, "plant"), b, S_, sg)
        s = (i - a) / (b - a)
        # el pie que va a quedar apoyado llega frenado del todo (11-dic: con el swing_ease de la carrera
        # el último paso de la frenada pisaba avanzando 0,5 m/s); el que vuelve al ciclo sigue como el ciclo
        # y avanza sólo hasta el 80 % del vuelo: el resto baja en vertical (12-dic: en `walk-stop` la punta pasaba
        # a menos de 12 mm del suelo avanzando 2 m/s; el juego la daba por apoyada y la retenía donde tocó)
        e = s + (sstep(s) - s) * g["swing_ease"] if "finish" in seg else sstep(min(1.0, s / LAND_SHARE))
        out = {k: first[k] + (last[k] - first[k]) * e for k in ("f", "lat", "yaw")}
        if pivot and "start" not in seg:                       # en la vuelta la pierna libre se recoge, no va abierta
            out["lat"] *= 1 - 0.45 * math.sin(math.pi * e)
            if kind == "pivot" and g.get("pivot_f_hold"):        # el pie se queda atrás antes de venir (16-dic)
                h = g["pivot_f_hold"]
                out["f"] = first["f"] + (last["f"] - first["f"]) * sstep((s - h) / (1 - h))
                # al subir con la pierna estirada el pie va hacia atrás, en arco alrededor de la cadera
                out["f"] -= g.get("pivot_kick_back", 0.0) * sstep(s / 0.35) * (1 - sstep((s - 0.35) / 0.45))
            out["f"] *= 1 - 0.25 * math.sin(math.pi * e)
        if "start" in seg:                                     # ya venía en el aire: sólo baja
            out["z"] = last["z"] + (first["z"] - last["z"]) * (1 - s * s)
        elif kind == "pivot" and g.get("pivot_rise"):
            # 16-dic: al salir del pivote la punta subía 4 cm por cuadro, como en el trote, pero con el cuerpo casi
            # quieto: el pie subía en vertical y de golpe. Sube de a poco en todo el vuelo, sin el arco del trote.
            out["z"] = first["z"] + (last["z"] - first["z"]) * sstep(s)
            if g.get("pivot_peel"):
                # Para que el pie no se arrastre, tiene que subir un poco con la pierna estirada y después
                # recogerse. Despega `pivot_peel` metros en el primer tercio del vuelo y sube el resto después.
                peel = g["pivot_peel"]
                out["z"] = (first["z"] + peel * sstep(s / 0.35)
                            + (last["z"] - first["z"] - peel) * sstep((s - 0.25) / 0.75))
        else:
            # el pie sale del suelo desde quieto y acelera (11-dic): con la recta y sin(π·s^skew), cuya pendiente
            # al empezar es infinita, en el giro el tobillo subía 10 cm en un cuadro y la rodilla 42°. 2s² − s³
            # llega al final con la misma velocidad que la recta; el seno al cuadrado sale con pendiente 0.
            # En el giro el vuelo dura ~6 cuadros: el arco (adelantado por lift_skew) además entra de a poco.
            rise = 2 * s * s - s ** 3
            ramp = sstep(s / 0.4) if pivot else 1.0
            out["z"] = (first["z"] + (last["z"] - first["z"]) * rise
                        + seg["lift"] * (max(g["lift"], STEP_CLEAR / max(seg["lift"], 1e-6)) * ramp * math.sin(math.pi * s ** g["lift_skew"]) ** 2
                                         + g.get("carry", 0.0) * math.sin(math.pi * s ** 2.2)))
        turn = s if "finish" in seg else min(1.0, s / LAND_SHARE)
        out["pitch"] = first["pitch"] + (last["pitch"] - first["pitch"]) * turn
        if kind == "pivot" and "start" in seg:
            # El pie que da la vuelta en el aire no va tieso ni con la punta abajo, y pie y rodilla no se mueven
            # juntos tras girar (parecía un látigo). El pie termina el giro ya
            # levantado y con la punta arriba; después sólo la pierna se estira hacia adelante y cae con el talón.
            post = max(0.0, min(1.0, (i - plan["turn_end"]) / max(1, end - plan["turn_end"])))
            out["pitch"] -= g.get("pivot_land_heel", 0.0) * turned(i) * (1 - sstep((s - 0.88) / 0.12))
            out["z"] += g.get("pivot_free_lift", 0.0) * turned(i) * (1 - sstep((post - 0.3) / 0.7))
            out["f"] += g.get("pivot_free_reach", 0.0) * math.sin(math.pi * post)
            out["f"] += g.get("pivot_free_fwd", 0.0) * math.sin(math.pi * s) ** 2      # la rodilla va más adelante
        # en el giro el pie sale con los dedos doblados (gira en la punta): estirarlos en el primer 40 % del vuelo
        # hundía la punta 3,5 cm en el suelo al despegar (12-dic); se estiran después, ya con el pie arriba
        unbend = sstep((turn - 0.15) / 0.6) if pivot and "start" not in seg else sstep(turn / 0.4)
        out["toe"] = first["toe"] * (1 - unbend) + last["toe"] * sstep((turn - 0.6) / 0.4)
        return out

    for i, sp in enumerate(specs):
        toe_in = g.get("toe_in", 0.0) * (1.0 if pivot else 1 - sstep(i / (brake_i + 3 * F30)))
        for segs, side, S_, sg in ((left, "L", "Left", 1.0), (right, "R", "Right", -1.0)):
            pose = foot_pose(segs, i, S_, sg)
            sp[side + "_f"], sp[side + "_z"], sp[side + "_pitch"], sp[side + "_toe"] = pose["f"], pose["z"], pose["pitch"], pose["toe"]
            sp[side + "_x"] = sg * pose["lat"]
            sp[side + "_toe_in"] = toe_in - sg * pose["yaw"]

    # --- empalmes exactos: sale del ciclo y termina en el reposo (frenada) o de nuevo en el ciclo (giro)
    last_pose, tail = (loop_end, 3) if pivot else (base, 5)
    for i in range(end + 1):
        if i < 3:
            specs[i] = blend(base if turn else gait(i / n, g, rig, z0), specs[i], sstep(i / 3))
        if i > end - tail:
            specs[i] = blend(specs[i], last_pose, sstep((i - (end - tail)) / tail))
    if path_out is not None:                               # el recorrido del cuerpo en el suelo, para `Root`
        path_out.extend((body_y(i), body_x(i / FPS), theta(i)) for i in range(end + 1))
    return specs


# ------------------------------------------------- hacia atrás y de lado
BACK = dict(
    lean=-10.0,        # inclinación del cuerpo (el trote: 23,7° adelante), repartida como en el trote: 40 % la
                       # pelvis (el ombligo), 30 % la columna, 30 % el pecho
    hips_back=0.04,    # cuánto más atrás de los pies va la cadera que en el trote (m): el peso, detrás
)


def backward_gait(setup, rig, **over):
    """Hacia atrás con el objetivo fijado: el trote con el peso detrás (11-dic).

    Con el objetivo fijado todo va al trote, para que las diagonales mezclen clips del mismo ritmo y velocidad.
    Invertir el clip del trote dejaba el cuerpo echado hacia adelante; inclinar sólo el pecho hacia atrás no
    movía el peso (hay que inclinar desde el ombligo). Acá la pelvis se inclina hacia atrás y la cadera
    va detrás de los pies, y la IK deja los pies donde pisan."""
    knobs = dict(BACK, **over)
    g, info = derive_gait("jog", setup, rig)
    g.update(lean=knobs["lean"], hips_fwd=g["hips_fwd"] - knobs["hips_back"])
    return g, info


def backward_clip(name, setup, rig, **over):
    """El trote hacia atrás (`backward_gait`) recorrido al revés, corrido para que el pie izquierdo pise en la fase
    LOCK_LEFT_LANDS: pisa cuando la base de sus dedos baja a 12 mm de su altura de reposo, como lo detecta el juego."""
    g, _ = backward_gait(setup, rig, **over)
    n = int(g["frames"])
    z0 = solve_z0(g, rig) - g.get("crouch", 0.0)
    g["arm_phase"] = leg_phase(g, rig, z0)

    def specs(off):
        return [gait((off - i / n) % 1.0, g, rig, z0) for i in range(n + 1)]

    rest = rig.H["LeftToes"].z + 0.012
    down = [solve(sp, rig)[1]["LeftToes"].z < rest for sp in specs(0.0)[:n]]
    land = next(i for i in range(n) if down[i] and not down[i - 1])
    off = (round(LOCK_LEFT_LANDS * n) - land) / n
    return make_clip(name, specs(off), rig, True, root_path=straight(n, 0.0, -g["stride"]), ears=g.get("ears"))


# El juego mezcla adelante, atrás y los laterales sincronizados por fase (diagonales con fijación): en todos, el
# pie izquierdo tiene que pisar en la misma fase, o en la mezcla un pie apoyado se promedia con uno en el aire y
# resbala. Medido en los clips exportados (11-dic, a 30 cuadros por segundo: walk 0,06, jog 0,08; menos de un cuadro).
LOCK_LEFT_LANDS = 0.09       # fase en que pisa el pie izquierdo en jog-loop y walk-loop


# Desde el 11-dic el paso lateral va al trote: su velocidad y su ritmo, y
# la cadera girada hacia el avance para que la pierna de atrás cruce por delante de la otra; el pecho deshace
# ese giro y sigue mirando al frente. Antes iba al paso de caminar, con la cadera casi de frente.
STRAFE = dict(
    stride_share=0.50,     # parte de la zancada del trote que da de costado, en el mismo ciclo: más lento que de
                           # frente (con toda la zancada, 1,84 m, abría las piernas hasta deformar la malla)
    duty=0.33,             # parte del ciclo de referencia para el vaivén de la pelvis y los brazos
    lead_duty=0.28,        # parte del ciclo apoyado del pie que abre camino (el izquierdo hacia la izquierda)
    trail_duty=0.16,       # y del que sigue: apoya menos y queda cerca del centro
    lead_centre=0.17,      # dónde pisa, de lado, cada pie respecto del centro
    trail_centre=-0.13,
    lead_fwd=0.12,         # cuánto más adelante pisa el que abre camino; el otro, atrás: con 20 cm o menos entre
    trail_fwd=-0.12,       # los dos, el talón levantado de uno rozaba la punta del otro
    lead_swing_fwd=0.08,   # al pasar, el que abre camino hace una n por delante y el otro una U por detrás
    trail_swing_back=0.08,
    lift=0.05,             # alto del paso: de lado los pies casi no se levantan
    lift_power=0.5,        # forma de la subida (sin^p): con 2 la punta seguía a menos de 1,2 cm del suelo ya
                           # deslizándose de lado 9-11 cuadros por paso, y el juego la retenía apoyada hasta 5 cm
    ball=15.0,             # grados del talón levantado en todo el apoyo: el peso va en la base de los dedos
    reach=0.96,            # la pierna apoyada llega a lo sumo a esta parte de su largo (al 99 % deformaba la malla)
    hip_yaw=-12.0,         # giro medio de la cadera (grados): el hombro que abre camino va adelante
    hip_yaw_swing=4.0,     # cuánto más gira en cada paso
    counter=0.3,           # parte del giro de la cadera que el pecho deshace
    hips_sway=0.03,        # la pelvis se corre sobre el pie apoyado (m)
    torso_sway=4.0,        # el torso se mece sobre el pie apoyado (grados)
    bob_share=0.5,         # parte del rebote del trote
    heel_up=25.0,          # grados que sube el talón del pie que empuja al soltarse (gira sobre la base de los dedos)
    heel_from=0.45,        # parte del apoyo desde la que empieza a subir
    unstick=0.05,          # parte del vuelo en que el pie sube sin moverse sobre el suelo
    settle=0.05,           # parte final del vuelo en que baja sin moverse sobre el suelo
    arm_swing=18.0,        # grados que va y viene cada brazo
    lean_in=4.0,           # grados que el cuerpo se inclina hacia donde va
    lean_navel=4.0,        # grados que el ombligo se inclina hacia donde va
    roll_swing=2.0,        # grados que la cadera baja del lado de la pierna en el aire (el pecho lo compensa)
    arm_out=6.0,           # grados que cada brazo se abre para equilibrar cuando la pierna de su lado está en el aire
)


# Paso lateral: variante y08 del visor.
# Reglas, hacia la izquierda: la pierna izquierda es la que más se mueve, lejos a la izquierda y algo adelante;
# la derecha se mueve menos y busca el equilibrio hacia el centro; los pies no se tocan ni se cruzan casi; el ombligo
# y el torso apenas hacia donde va; rodillas casi estiradas pero sin estirar la pierna del todo; pies bajos; el peso en
# la base de los dedos; y sobre todo un ritmo parejo, como un tic-tac.


STRAFE_CENTRE = dict(stride_share=0.0, lead_duty=0.25, trail_duty=0.25, lead_centre=0.15, trail_centre=-0.15,
                     lead_fwd=0.06, trail_fwd=-0.06, lead_swing_fwd=0.0, trail_swing_back=0.0, lift=0.04,
                     hip_yaw=0.0, hip_yaw_swing=0.0, lean_in=0.0, lean_navel=0.0, hips_sway=0.02)


def strafe_plan(setup, rig, **over):
    """Paso lateral cruzado al ritmo del trote.

    Medido en `mount-and-blade-godot` (carrera lateral de Kevin Iglesias, `StrafeRun01_Left`): los pies
    se cruzan (0,27 alturas de cadera), la zancada es la misma que de frente y la cadera gira unos 10°
    hacia el avance con 19° de vaivén. Acá: el ritmo, la velocidad y el rebote salen del trote, el pie de
    atrás del avance cruza siempre por delante y el que abre camino sale por detrás, así no se chocan.
    """
    jog, _ = derive_gait("jog", setup, rig)
    frames = int(jog["frames"])                 # el mismo ciclo que el trote: Godot avanza los clips mezclados al
                                                # mismo tiempo, y con ciclos distintos los apoyos se desfasan
    knobs = dict(STRAFE, **over)
    stride = knobs["stride_share"] * jog["stride"]
    plan = dict(knobs, frames=frames, stride=stride, speed=stride * FPS / frames, bob=knobs["bob_share"] * jog["bounce"],
                ears=jog.get("ears"))
    plan["hips_z"] = strafe_hips_z(plan, rig)
    return plan


def strafe_body_yaw(u, plan):
    return plan["hip_yaw"] + plan["hip_yaw_swing"] * cos2(u - 0.5)


def strafe_layout(plan):
    """Por pie: (lado, fase en que pisa, adelante, centro lateral, parte del ciclo apoyado). Los pies pisan a medio
    ciclo uno del otro: con el derecho antes, el ritmo se volvía un galope."""
    return (("L", 0.0, plan["lead_fwd"], plan["lead_centre"], plan["lead_duty"]),
            ("R", 0.5, plan["trail_fwd"], plan["trail_centre"], plan["trail_duty"]))


def strafe_feet(u, plan, rig):
    """Dónde está cada pie en la fase u del paso lateral hacia la izquierda: (lateral, adelante, alto, cabeceo,
    dedos, giro), con lateral positivo hacia la izquierda del cuerpo. En la fase 0 acaba de pisar el pie izquierdo.

    Con lo aprendido al caminar y correr (11-dic): el pie apoyado no gira en el suelo (antes seguía el giro de la
    cadera y la punta se arrastraba), el que empuja levanta el talón y rueda sobre la base de los dedos, el pie
    sale del suelo desde quieto y llega frenado (antes pisaba a 1,5 m/s y la rodilla saltaba 22° al soltarse).
    """
    az, zb = rig.ankle_z, rig.H["LeftToes"].z

    def on_ball(gd):
        a = math.radians(gd)
        return BALL_FWD * (1 - math.cos(a)) - (az - zb) * math.sin(a), zb + BALL_FWD * math.sin(a) + (az - zb) * math.cos(a)

    top = plan["heel_up"]
    ball = plan["ball"]                                # el peso va en la base de los dedos: el talón nunca baja del todo
    back, z_off = on_ball(top)
    land_df, land_z = on_ball(ball)
    feet = {}
    for side, ph, fwd, centre, d in strafe_layout(plan):
        travel = plan["stride"] * d
        phi = (u + ph) % 1.0
        landed = strafe_body_yaw(u - phi, plan)
        if phi < d:
            x = phi / d
            up = ball + (top - ball) * sstep((x - plan["heel_from"]) / (1 - plan["heel_from"]))
            df, z = on_ball(up)
            feet[side] = (centre + travel / 2 - travel * x, fwd - df, z, up, -up, landed)
        else:
            s = (phi - d) / (1 - d)
            # quieto respecto del suelo al soltarse y al pisar: en el suelo avanza una zancada con sstep y el
            # cuerpo sigue andando de lado a velocidad pareja (con sstep sobre el cuerpo pisaba a 1,2 m/s)
            # y en el suelo no se mueve mientras despega ni mientras termina de bajar (los dedos rozaban a 1 m/s)
            ground = sstep((s - plan["unstick"]) / (1 - plan["unstick"] - plan["settle"]))
            lat = centre - travel / 2 + plan["stride"] * (ground - (1 - d) * s)
            arc = plan["lead_swing_fwd"] if side == "L" else -plan["trail_swing_back"]
            z = z_off + (land_z - z_off) * sstep(s) + plan["lift"] * math.sin(math.pi * s) ** plan["lift_power"]
            f = fwd - back * (1 - sstep(s)) - land_df * sstep(s) + arc * math.sin(math.pi * s)   # curvas U y n
            up = ball + (top - ball) * (1 - sstep((s - 0.1) / 0.5))
            toe = -up                       # los dedos bajan junto con el pie; antes, la punta raspaba el suelo
            yaw = landed + (strafe_body_yaw(u - phi + 1.0, plan) - landed) * sstep(s)
            feet[side] = (lat, f, z, up, toe, yaw)
    return feet


def strafe_hips_z(plan, rig):
    """La cadera más alta a la que la pierna apoyada sigue alcanzando el suelo en todo el ciclo.

    Sólo cuenta el pie apoyado (11-dic): al trote el pie en el aire se adelanta mucho al cuerpo antes de pisar, y
    contándolo la cadera bajaba a 0,25 m (de pie está a 0,66) y los pies no se despegaban nunca."""
    reach = (rig.L1 + rig.L2) * plan["reach"]
    joint_drop = rig.hips_z - rig.H["LeftUpperLeg"].z
    z = rig.hips_z - 0.012
    layout = {side: (ph, d) for side, ph, _, _, d in strafe_layout(plan)}
    for i in range(64):
        for side, (lat, fwd, *_) in strafe_feet(i / 64, plan, rig).items():
            ph, d = layout[side]
            if (i / 64 + ph) % 1.0 >= d:
                continue
            hip = rig.hip_half_width if side == "L" else -rig.hip_half_width
            flat = math.hypot(lat - hip, fwd)
            z = min(z, rig.ankle_z + math.sqrt(max(reach * reach - flat * flat, 0.0)) + joint_drop)
    return z - plan["bob"]


def strafe(u, plan, rig):
    """Ficha del paso lateral hacia la izquierda en la fase u. En la fase 0 acaba de pisar el pie izquierdo;
    el derecho termina de cruzar por delante en la fase 0,5."""
    d = plan["duty"]
    yaw = strafe_body_yaw(u, plan)
    sp = idle(0.0, rig)
    sp.update(hips_x=plan["hips_sway"] * cos2(u - d / 2), hips_z=plan["hips_z"] - plan["bob"] * cos2(2 * (u - d / 2)),
              yaw=yaw, roll=1.5 - plan["lean_in"] + plan["roll_swing"] * cos2(u - d / 2),
              sp_yaw=-0.5 * plan["counter"] * yaw, ch_yaw=-0.5 * plan["counter"] * yaw,
              sp_roll=-1.0 + 0.3 * plan["lean_in"] - 0.6 * (plan["roll_swing"] - 1.0) * cos2(u - d / 2),
              ch_roll=-1.0 + 0.3 * plan["lean_in"] - 0.6 * (plan["roll_swing"] - 1.0) * cos2(u - d / 2), head_yaw=0.0)
    # inclinación desde el ombligo hacia donde va, repartida como en `jog-back`. `lean_in` en realidad lo inclinaba
    # hacia el otro lado (la cabeza 1,6 cm hacia afuera, medido en el GLB): acá se descuenta y se va al revés
    navel = plan["lean_navel"]
    sp["roll"] += plan["lean_in"] + 0.4 * navel
    sp["sp_roll"] += -0.3 * plan["lean_in"] + 0.3 * navel
    sp["ch_roll"] += -0.3 * plan["lean_in"] + 0.3 * navel
    for side, (lat, fwd, z, pitch, toe, foot_yaw) in strafe_feet(u, plan, rig).items():
        sg = 1.0 if side == "L" else -1.0
        sp[side + "_x"], sp[side + "_f"], sp[side + "_z"] = sg * lat, fwd, z
        sp[side + "_pitch"], sp[side + "_toe"] = pitch, toe
        sp[side + "_toe_in"] = -sg * foot_yaw
        sp[side + "_knee_in"] = -sg * foot_yaw          # la rodilla apunta hacia donde apunta el pie
        sp[side + "_arm"] = 3.0 + plan["arm_swing"] * sg * cos2(u)
        sp[side + "_in"] = 6.0 - plan["arm_out"] * (0.5 - 0.5 * cos2(u - d / 2 - (0.0 if side == "L" else 0.5)))
        sp[side + "_elbow"] = 24.0
    sway = plan["torso_sway"]                          # vaivén del torso: se carga sobre el pie apoyado
    sp["sp_roll"] += 0.5 * sway * cos2(u - d / 2)
    sp["ch_roll"] += 0.5 * sway * cos2(u - d / 2)
    return sp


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


def bake_ears(frames, rig, periodic, ears=None):
    """ears: resortes de esta marcha, encima de los del personaje (`"ears"` en GAIT_TWEAKS, 12-dic)."""
    springs = dict(EARS, **(ears or {}))
    lim = math.radians(springs["max_deg"])

    def limited(a, b):
        q = a.rotation_difference(b)
        return Quaternion(q.axis, lim) if q.angle > lim else q

    worst = 0.0
    for e1, e2 in EAR_CHAINS:
        base = rig.par[e1]                     # el hueso del que cuelga la cadena (la cabeza, para las orejas)
        h1 = [f["pos"][e1] for f in frames]
        t1 = [f["pos"][e2] for f in frames]
        t2 = [f["pos"][e2] + f["D"][base] @ (rig.T[e2] - rig.H[e2]) for f in frames]
        x1 = spring(t1, springs["freq1"], springs["zeta"], periodic)
        q1, head2, tgt2 = [], [], []
        for i in range(len(frames)):
            d = t1[i] - h1[i]
            q = limited(d.normalized(), (x1[i] - h1[i]).normalized())
            q1.append(q)
            head2.append(h1[i] + q @ d)
            tgt2.append(head2[-1] + q @ (t2[i] - t1[i]))
        x2 = spring(tgt2, springs["freq2"], springs["zeta"], periodic)
        for i, f in enumerate(frames):
            d2 = (t2[i] - t1[i]).normalized()
            qa = limited(q1[i] @ d2, (x2[i] - head2[i]).normalized())
            q2 = qa @ q1[i]
            worst = max(worst, q1[i].angle, qa.angle)
            f["D"][e1] = q1[i].to_matrix() @ f["D"][base]
            f["D"][e2] = q2.to_matrix() @ f["D"][base]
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


def root_keys(bag, rig, path):
    """Claves de `Root`: el cuerpo en el suelo en cada cuadro, (izquierda, adelante, giro a la izquierda en radianes).

    Es el mismo marco que `planned_clip` llama suelo: x adelante, y a la izquierda, medido desde el cuadro 0.
    En Blender adelante es −Y e izquierda +X; el giro es sobre +Z. Las claves son relativas al reposo de
    `Root` (que apunta hacia arriba), así que se convierten con su matriz de reposo.
    """
    rest = rig.ob.data.bones[ROOT].matrix_local
    inverse = rest.inverted()
    locs, quats = [], []
    for left, forward, theta in path:
        world = Matrix.Translation((left, -forward, 0.0)) @ Matrix.Rotation(theta, 4, "Z")
        basis = inverse @ world @ rest
        q = basis.to_quaternion()
        if quats and quats[-1].dot(q) < 0:
            q.negate()
        locs.append(basis.translation.copy())
        quats.append(q)
    rig.ob.pose.bones[ROOT].rotation_mode = "QUATERNION"
    for i in range(3):
        set_keys(bag, 'pose.bones["%s"].location' % ROOT, i, ROOT, [v[i] for v in locs])
    for i in range(4):
        set_keys(bag, 'pose.bones["%s"].rotation_quaternion' % ROOT, i, ROOT, [q[i] for q in quats])


def write_action(name, frames, rig, root_path=None):
    """Escribe los cuadros en la acción `name`. Si ya existe se reescribe en el sitio: quien la use sigue apuntando a ella.

    root_path: el recorrido del cuerpo en el suelo, un (izquierda, adelante, giro) por cuadro (ver `root_keys`).
    Sin él, `Root` queda quieto (el clip se reproduce en el sitio).
    """
    ob = rig.ob
    if name in CHARACTER.get("a_mano", []) and name in bpy.data.actions:
        return bpy.data.actions[name]        # retocada a mano en el rig de control (ver a_mano.py): no se pisa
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
    if rig.root:
        root_keys(bag, rig, root_path or [(0.0, 0.0, 0.0)] * len(frames))
    act.use_frame_range = True
    act.frame_start, act.frame_end = 0, len(frames) - 1
    act.use_cyclic = name.endswith("-loop")
    return act


EAR_BONES = tuple(b for chain in EAR_CHAINS for b in chain)
EAR_POSE = {}     # orejas en el cuadro 0 de cada animación ya generada, para empalmar las siguientes con ella


def make_clip(name, specs, rig, periodic, ears_from=None, ears_to=None, root_path=None, ears=None):
    """ears_from / ears_to: nombre de la animación con la que empalma al principio / al final.
    root_path: recorrido del cuerpo para `Root` (ver `root_keys`). ears: resortes de la marcha (ver `bake_ears`).

    Las orejas van con resorte y cada animación las simula por su cuenta; sin esto darían un salto
    al pasar de una a otra. Se funden con las de la vecina en el primer y el último tercio.
    """
    frames, clamps = [], 0
    for sp in specs:
        D, pos, c = solve(sp, rig)
        clamps += c
        frames.append(dict(D=D, pos=pos))
    ear = bake_ears(frames, rig, periodic, ears)
    last = len(frames) - 1
    for i, f in enumerate(frames):
        tau = i / last
        for other, w in ((ears_from, 1 - sstep(tau / 0.35)), (ears_to, sstep((tau - 0.65) / 0.35))):
            if other and w > 0:
                for b in EAR_BONES:
                    f["D"][b] = f["D"][b].to_quaternion().slerp(EAR_POSE[other][b], w).to_matrix()
    EAR_POSE[name] = {b: frames[0]["D"][b].to_quaternion() for b in EAR_BONES}
    write_action(name, frames, rig, root_path)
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


def straight(n, left, forward):
    """Recorrido de `Root` de un ciclo de n cuadros que avanza parejo (izquierda, adelante) metros: en
    el ciclo el pie apoyado retrocede a la velocidad del suelo, así que con esto queda quieto en el mundo."""
    return [(left * i / n, forward * i / n, 0.0) for i in range(n + 1)]


def make_loop(gname, g, rig):
    """Escribe sólo el ciclo de una marcha. Devuelve el informe y la altura de cadera que resultó."""
    n = int(g["frames"])
    needed = solve_z0(g, rig)                    # lo más alto que puede ir la cadera alcanzando el suelo
    z0 = needed - g.get("crouch", 0.0)           # y lo que además se quiera agachar
    g["arm_phase"] = leg_phase(g, rig, z0)       # brazos y pecho, opuestos a las piernas y a tiempo con ellas
    rep = make_clip(gname + "-loop", [gait(i / n, g, rig, z0) for i in range(n + 1)], rig, True,
                    root_path=straight(n, 0.0, g["stride"]), ears=g.get("ears"))
    rep.update(hips_drop_cm=round((rig.hips_z - needed) * 100, 1), speed_m_s=round(g["stride"] / (n / FPS), 2))
    return rep, z0


def update_loop(gname, setup):
    """Para ajustar en vivo: regenera el ciclo de una marcha con esos controles y lo deja reproduciéndose."""
    ob = bpy.data.objects[RIG_NAME]
    rig = Rig(ob)
    g, info = derive_gait(gname, setup, rig)
    rep, _ = make_loop(gname, g, rig)
    rep.update(info)
    show_action(ob, gname + "-loop")
    return rep


def gait_table(setup=None):
    """Las cifras de cada marcha (velocidad, duración del ciclo, zancada...) con los controles guardados."""
    rig = Rig(bpy.data.objects[RIG_NAME])
    setup = setup or load_setup()
    return {gname: derive_gait(gname, setup, rig)[1] for gname in MODEL["GAIT_NAMES"]}


def generate(active="walk-loop", setup=None):
    ob = bpy.data.objects[RIG_NAME]
    rig = Rig(ob)
    setup = setup or load_setup()
    report = {}
    marchas = {}
    base = idle(0.0, rig)
    report["idle-loop"] = make_clip("idle-loop", [idle(i / IDLE_FRAMES, rig) for i in range(IDLE_FRAMES + 1)], rig, True)
    for gname in MODEL["GAIT_NAMES"]:
        g, info = derive_gait(gname, setup, rig)
        n = int(g["frames"])
        report[gname + "-loop"], z0 = make_loop(gname, g, rig)
        marchas[gname] = (g, z0)
        report[gname + "-loop"].update(info)
        # arranque: un paso, termina en el cuadro 0 del ciclo (12-dic). Empieza donde el pie de atrás despega
        # (al caminar) o donde pisa el derecho (al trotar y correr, que tienen vuelo), así el primer cuadro ya
        # levanta un pie. La fase avanza desde START_RATE de la velocidad del ciclo hasta la velocidad del ciclo,
        # en línea recta: no hay un rato quieto inclinándose antes de dar el paso.
        c = 1.0 - max(0.5, g["duty"] + START_LEAD)
        m = max(2, round(2 * c * n / (1 + START_RATE)))
        lead = m / n

        def start_phase(tau):
            return lead * (START_RATE * tau + (1 - START_RATE) * tau * tau / 2)

        specs = []
        for i in range(m + 1):
            tau = i / m
            sp = blend(base, gait(1 - c + start_phase(tau), g, rig, z0), sstep(tau / START_BLEND))
            kick = math.sin(math.pi * tau)
            sp["hips_z"] -= 0.012 * kick
            sp["lean_h"] += START_KICK * g["lean"] * kick
            specs.append(sp)
        # el cuerpo avanza lo que avanza la fase del ciclo (el pie apoyado retrocede a esa velocidad)
        start_path = [(0.0, g["stride"] * start_phase(i / m), 0.0) for i in range(m + 1)]
        pin_feet(specs, start_path, rig, g)
        report[gname + "-start"] = make_clip(gname + "-start", specs, rig, False, "idle-loop", gname + "-loop", start_path,
                                             ears=g.get("ears"))
        # frenada, con las pisadas planificadas (ver `planned_clip`). Hay dos: la que sale del cuadro 0 del
        # ciclo (pie izquierdo adelante) y su espejo "-r", que sale de la mitad del ciclo (pie derecho adelante).
        # El juego elige la que calza con el pie que viene pisando cuando el jugador suelta.
        path = []
        specs = planned_clip(g, rig, z0, base, "stop", path)
        report[gname + "-stop"] = make_clip(gname + "-stop", specs, rig, False, gname + "-loop", "idle-loop", path, ears=g.get("ears"))
        report[gname + "-stop-r"] = make_clip(gname + "-stop-r", [mirror_spec(sp) for sp in specs], rig, False, None, "idle-loop",
                                              mirror_path(path), ears=g.get("ears"))
        # arranque con media vuelta (ver `turn_plan`): desde quieto, y caminando, que no tiene giro en redondo
        path = []
        specs = planned_clip(g, rig, z0, base, "turn", path)
        report[gname + "-turn"] = make_clip(gname + "-turn", specs, rig, False, "idle-loop", gname + "-loop", path, ears=g.get("ears"))
        report[gname + "-turn-r"] = make_clip(gname + "-turn-r", [mirror_spec(sp) for sp in specs], rig, False, None, None,
                                              mirror_path(path), ears=g.get("ears"))
        # giro en redondo: frena sobre un pie, da la vuelta y sale en el cuadro 0 del ciclo. Sólo trotando y corriendo.
        if pivot_plan(g):
            path = []
            specs = planned_clip(pivot_knobs(gname, g), rig, z0, base, "pivot", path)
            report[gname + "-pivot"] = make_clip(gname + "-pivot", specs, rig, False, gname + "-loop", gname + "-loop", path,
                                                 ears=g.get("ears"))
            report[gname + "-pivot-r"] = make_clip(gname + "-pivot-r", [mirror_spec(sp) for sp in specs], rig, False, None, None,
                                                   mirror_path(path), ears=g.get("ears"))
    # hacia atrás: el trote al revés con el peso detrás. De lado: paso lateral; el de la derecha es el espejo,
    # medio ciclo corrido.
    report["jog-back-loop"] = backward_clip("jog-back-loop", setup, rig)
    plan = strafe_plan(setup, rig)
    n = plan["frames"]
    report["strafe-left-loop"] = make_clip("strafe-left-loop", [strafe(i / n - LOCK_LEFT_LANDS, plan, rig) for i in range(n + 1)], rig, True,
                                           root_path=straight(n, plan["stride"], 0.0), ears=plan["ears"])
    report["strafe-right-loop"] = make_clip("strafe-right-loop", [mirror_spec(strafe(i / n + 0.5 - LOCK_LEFT_LANDS, plan, rig)) for i in range(n + 1)], rig, True,
                                            root_path=straight(n, -plan["stride"], 0.0), ears=plan["ears"])
    # centro del paso lateral (16-dic): pisa en el sitio con el mismo ritmo, sin girar ni inclinarse. El juego mezcla
    # hacia acá al cambiar de lado, así apretar A y D seguido pasa por el centro sin un clip que espere al pie
    centre = strafe_plan(setup, rig, **STRAFE_CENTRE)
    report["strafe-center-loop"] = make_clip("strafe-center-loop", [strafe(i / n - LOCK_LEFT_LANDS, centre, rig) for i in range(n + 1)], rig, True,
                                             root_path=straight(n, 0.0, 0.0), ears=centre["ears"])
    # acciones que no son locomoción (guardia, escudo, rodada): viven en acciones.py y usan estas funciones
    acciones = dict(globals())
    with open(generator_path("acciones.py"), encoding="utf-8") as fh:
        exec(compile(fh.read(), "acciones.py", "exec"), acciones)
    report.update(acciones["generate_actions"](rig, base))
    report.update(acciones["generate_leaps"](rig, marchas))
    rebuild_nla(ob, list(report), active)
    return report


def transition_table(setup=None):
    """Lo que el juego necesita para mover al personaje igual que las animaciones: perfil de frenada y de giro
    de cada marcha, y velocidad y zancada de los ciclos hacia atrás y de lado."""
    rig = Rig(bpy.data.objects[RIG_NAME])
    setup = setup or load_setup()
    gaits = {}
    for gname in MODEL["GAIT_NAMES"]:
        g, _ = derive_gait(gname, setup, rig)
        stop, pivot = stop_plan(g), pivot_plan(pivot_knobs(gname, g))
        gaits[gname] = dict(stop_brake_seconds=round(stop["brake"] / FPS, 4))
        turn = turn_plan(g)
        gaits[gname]["turn"] = dict(
            # el normal gira a la derecha sobre el pie izquierdo; el espejo, a la izquierda sobre el derecho
            clip=gname + "-turn", clip_mirrored=gname + "-turn-r", turn_sign=turn["turn_sign"],
            exit_phase=turn["exit_phase"], seconds=round(turn["end"] / FPS, 4),
            turn_end_seconds=round(turn["turn_end"] / FPS, 4))
        if pivot:
            gaits[gname]["pivot"] = dict(
                # el normal (pie izquierdo recién apoyado) gira a la derecha; el espejo, a la izquierda
                clip=gname + "-pivot", clip_mirrored=gname + "-pivot-r", turn_sign=pivot["turn_sign"],
                brake_seconds=round(pivot["brake"] / FPS, 4), brake_distance_m=round(pivot["distance"], 4),
                skid_m=round(pivot["skid"], 4),                 # cuánto derrapa el pie de apoyo mientras frena
                exit_phase=pivot["exit_phase"],                 # fase del ciclo en que termina el clip normal (el espejo, medio ciclo más)
                turn_start_seconds=round(pivot["turn_start"] / FPS, 4), turn_end_seconds=round(pivot["turn_end"] / FPS, 4),
                side_shift_m=round(pivot["side_shift"], 4),     # corrimiento del cuerpo, hacia el lado contrario al giro

                seconds=round(pivot["end"] / FPS, 4), exit_speed_m_s=round(pivot["exit_speed"], 4))
    # salto en marcha (acciones.py): despega con el pie izquierdo y cae con el derecho, en la fase LEAP_LAND_PHASE
    leaps = dict(globals())
    with open(generator_path("acciones.py"), encoding="utf-8") as fh:
        exec(compile(fh.read(), "acciones.py", "exec"), leaps)
    for gname in leaps["LEAP"]:
        gaits[gname]["jump"] = dict(clip=gname + "-jump", clip_mirrored=gname + "-jump-r", exit_phase=leaps["LEAP_LAND_PHASE"],
                                    takeoff_seconds=round(leaps["leap_takeoff_frames"](derive_gait(gname, setup, rig)[0]) / FPS, 4),
                                    takeoff_phase=round(derive_gait(gname, setup, rig)[0]["duty"], 4),
                                    air_seconds=round(leaps["LEAP_AIR_FRAMES"] / FPS, 4))
    back, _ = backward_gait(setup, rig)
    side = strafe_plan(setup, rig)
    directions = dict(
        back=dict(loop="jog-back", stride_m=round(back["stride"], 4), speed_m_s=round(back["stride"] / (back["frames"] / FPS), 4)),
        left=dict(loop="strafe-left", stride_m=round(side["stride"], 4), speed_m_s=round(side["speed"], 4)),
        right=dict(loop="strafe-right", stride_m=round(side["stride"], 4), speed_m_s=round(side["speed"], 4)),
        centre=dict(loop="strafe-center", speed_m_s=0.0))
    return dict(gaits=gaits, directions=directions)


# Al ejecutar el archivo se regenera todo. El panel lo carga con LOCOMOTION_AUTORUN = False para usar sólo las funciones.
if globals().get("LOCOMOTION_AUTORUN", True):
    LOCOMOTION_REPORT = generate()
