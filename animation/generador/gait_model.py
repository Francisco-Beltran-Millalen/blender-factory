"""Modelo de marcha: de la velocidad (y unos pocos controles de estilo) deduce
todos los números que necesita `locomotion.py` para generar un ciclo.

La idea: en un cuerpo que camina o corre casi nada es independiente. La
velocidad y el largo de pierna fijan la zancada y la cadencia; la cadencia fija
cuánto rebota; la zancada y el alcance de la pierna fijan cuánto tiempo está el
pie en el suelo. Aquí esas dependencias están escritas una vez, así que mover
un control reacomoda lo demás y el movimiento no se rompe.

Todo se expresa con la velocidad relativa al tamaño del cuerpo,
    u = velocidad / sqrt(g * altura_de_cadera)
(dos cuerpos de distinto tamaño se mueven "igual" cuando tienen la misma u).
Caminar pasa a correr cerca de u = 0.7.

De dónde salen las constantes
- Zancada y tiempo de apoyo: relaciones medidas en bípedos y cuadrúpedos
  (Alexander, similitud dinámica), comprobadas contra cifras humanas típicas.
- Rebote: péndulo invertido al caminar; al correr, el que hace falta para
  despegar del suelo con esa cadencia.
- Postura (pies bajo la cadera y rectos, inclinación que crece con la
  velocidad, codo que se cierra al correr): medidas sobre las animaciones de
  referencia que trae el .blend del goblin (`ref_walk`, `ref_jog`, `ref_run`).
- Los rangos de velocidad de `CONTROLS` están pensados para el goblin (cadera
  a 0.66 m); un personaje de otro tamaño puede necesitar otros.
- Giro del pecho: más contenido que en las referencias, a pedido.

Este archivo no usa Blender: son sólo cuentas.
"""
import json
import math

G = 9.81
FPS = 60
WALK_RUN_U = 0.70          # velocidad relativa en que caminar pasa a correr
MAX_TRAVEL = 1.02          # recorrido máximo del pie apoyado, en largos de pierna
WALK_DUTY = 0.62           # caminando, fracción mínima del ciclo con cada pie apoyado

GAIT_NAMES = ("walk", "jog", "run")

# Controles del panel: (sección, clave, nombre, mínimo, máximo, explicación).
CONTROLS = [
    ("speeds", "walk", "Caminar (m/s)", 0.5, 1.6, "Velocidad a la que camina. La cadencia, la zancada y la postura se deducen de ella"),
    ("speeds", "jog", "Trotar (m/s)", 1.9, 3.2, "Velocidad a la que trota. La cadencia, la zancada y la postura se deducen de ella"),
    ("speeds", "run", "Correr (m/s)", 3.3, 6.0, "Velocidad a la que corre. La cadencia, la zancada y la postura se deducen de ella"),
    ("style", "stride", "Zancada", 0.8, 1.4, "Pasos más largos y lentos (más de 1) o más cortos y rápidos (menos de 1), a la misma velocidad. El rebote y el tiempo de apoyo se reacomodan"),
    ("style", "walk_stride", "Zancada al caminar", 0.8, 1.4, "Además de la zancada general, sólo al caminar: pasos más largos y lentos (más de 1) a la misma velocidad. No toca el trote ni la carrera"),
    ("style", "reach", "Apertura de piernas", 0.3, 1.6, "Al trotar y correr, cuánto se separan las piernas en el aire: la de adelante se estira más allá de donde pisa y la de atrás sigue extendida tras despegar. No cambia la velocidad ni la cadencia"),
    ("style", "bounce", "Rebote", 0.4, 1.6, "Cuánto sube y baja el cuerpo respecto a lo que corresponde a su cadencia"),
    ("style", "lean", "Inclinación", 0.4, 1.8, "Cuánto se inclina hacia adelante respecto a lo que corresponde a su velocidad"),
    ("style", "arms", "Braceo", 0.4, 1.8, "Amplitud del movimiento de los brazos"),
    ("style", "twist", "Giro del torso", 0.0, 2.0, "Cuánto gira el pecho acompañando a los brazos. Se ve de frente o de espalda, no de perfil"),
    ("style", "width", "Ancho de pisada", 0.4, 1.6, "Separación entre los pies. 1 = algo más angosto que la cadera"),
    ("style", "crouch", "Agachado (m)", 0.0, 0.12, "Al trotar y correr baja la cadera: se mueve con las rodillas más dobladas. Caminando va erguido"),
]

DEFAULT_SETUP = {
    "speeds": {"walk": 1.0, "jog": 2.3, "run": 4.2},
    "style": {"stride": 1.25, "walk_stride": 1.0, "reach": 1.15, "bounce": 1.0, "lean": 1.0, "arms": 1.0, "twist": 1.0, "width": 1.0, "crouch": 0.0},
}


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def ramp(x, x0, x1):
    """0 hasta x0, 1 desde x1, lineal entre medio."""
    return clamp((x - x0) / (x1 - x0), 0.0, 1.0)


def mix(a, b, w):
    return a + (b - a) * w


def load_setup(path):
    """Lee el archivo de controles; lo que falte toma el valor por defecto."""
    setup = {section: dict(values) for section, values in DEFAULT_SETUP.items()}
    try:
        with open(path, encoding="utf-8") as fh:
            saved = json.load(fh)
    except FileNotFoundError:
        return setup
    for section in setup:
        for key in setup[section]:
            if key in saved.get(section, {}):
                setup[section][key] = saved[section][key]
    return setup


def save_setup(path, setup):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(setup, fh, indent=2)
        fh.write("\n")


def derive(speed, style, leg_length, hip_height, hip_half_width):
    """Todos los números de un ciclo a esa velocidad. Devuelve (g, info).

    g es lo que consume el generador; info son las cifras legibles (cadencia, etc.).
    """
    u = speed / math.sqrt(G * hip_height)
    running = u > WALK_RUN_U
    run = ramp(u, 0.5, 0.9)            # 0 = postura de caminar, 1 = postura de correr; pasa suave por la transición

    # --- ritmo: zancada -> duración del ciclo -> cuadros
    stride = 2.35 * u ** 0.65 * hip_height * style["stride"]
    if not running:
        stride *= style.get("walk_stride", 1.0)
    frames = max(FPS // 3, round(stride / speed * FPS))
    if not running:
        # caminando, número par de cuadros: la otra pierna repite el ciclo medio ciclo después, y con impar cae
        # entre dos cuadros y las piernas se muestrean distinto (con 35, un pie resbalaba el doble, 11-dic)
        frames = 2 * round(stride / speed * FPS / 2)
    seconds = frames / FPS
    stride = speed * seconds                      # con cuadros enteros, la zancada exacta que da esa velocidad

    # --- tiempo de apoyo, limitado por lo que alcanza la pierna
    if running:
        duty = clamp(0.42 - 0.13 * (u - WALK_RUN_U), 0.22, 0.45)
    else:
        duty = clamp(0.65 - 0.15 * u / WALK_RUN_U, 0.52, 0.65)
    max_travel = MAX_TRAVEL * leg_length
    if duty * stride > max_travel:
        duty = max_travel / stride
        if not running:
            duty = max(duty, 0.52)                # caminando siempre hay un pie en el suelo
    if not running:
        # Al caminar, cada pie apoya al menos el 62 % del ciclo, como el Walk_Loop de Quaternius (25 de 40
        # cuadros). Con 56 % los dos pies estaban en el suelo 3 cuadros y la rodilla de atrás tenía que doblarse
        # antes de que pisara el otro pie (54° en vez de ~10°) o de golpe (10-dic).
        duty = max(duty, WALK_DUTY)

    # --- rebote
    step_seconds = seconds / 2
    if running:
        bounce = G * step_seconds ** 2 / (4 * math.pi ** 2)           # lo que hace falta para despegar con esa cadencia
    else:
        half_step = min(stride / 4, leg_length * 0.95)
        arc = leg_length * (1 - math.cos(math.asin(half_step / leg_length)))
        bounce = 0.55 * arc / 2                                       # péndulo invertido, suavizado por la pelvis
    bounce *= style["bounce"]

    arms, twist = style["arms"], style["twist"]
    g = dict(
        frames=frames, stride=stride, duty=duty, flight=running, bounce=bounce,
        front=mix(0.46, 0.30, run),                 # al correr se pisa casi debajo del cuerpo y se empuja hacia atrás
        foot_x=hip_half_width * mix(0.80, 0.55, ramp(u, 0.3, 1.8)) * style["width"],
        toe_in=5.0,
        # Caminando, la rodilla se dobla apenas despega el pie y la punta se endereza en la primera mitad del
        # vuelo: así el pie no raspa el suelo al salir (medido como "raspa" en reference_timing de
        # mount-and-blade-godot; con lift 0.035, skew 1 y la punta enderezándose pareja raspaba 28 cm por paso).
        lift=mix(0.03, 0.06 + 0.10 * u, run), lift_skew=mix(0.7, 0.65, run), early_flex=1.0 - run,
        # Caminando el pie termina de bajar al 92 % del vuelo, a 1,2 cm del suelo, y llega frenando (land_ease,
        # sin pasarse y volver): la rodilla se estiraba 16-20° en el último cuadro y se sentía como un
        # golpe. Ahora termina de a 7-9° y el talón pisa a 1,1 m/s.
        # Caminando hover 1,8 cm (11-dic): con el paso ×1,1 y 1,2 cm el talón tocaba el suelo un cuadro antes de
        # quedar quieto y raspaba a 1,1 m/s.
        lift_end=mix(0.92, 1.0, run), hover=mix(0.012, 0.0, run) if running else 0.018, land_ease=mix(1.0, 0.0, run),
        # Al correr las piernas se abren mucho más en el aire que lo que el pie recorre en el suelo: el pie de
        # adelante se pasa del punto donde va a pisar y el de atrás sigue yéndose después de despegar.
        # Calibrado contra ref_run/ref_jog (pies separados hasta ~0.8 m en el aire).
        # Probado y descartado: caminando, que el pie se pasara 5 cm y volviera antes de
        # pisar y que el talón empezara a subir al 45 % del apoyo. La rodilla se doblaba antes de tiempo, el paso
        # no se completaba y parecía caminar hacia atrás.
        carry=0.03 * u * run, overshoot=0.11 * u * run * style["reach"],
        # Caminando el pie de atrás despega acelerando y no se frena en el aire (11-dic, «walk-swing»): sin
        # trail (se iba 8 cm atrás después de despegar), vuelo que arranca casi parejo (swing_ease 0,2) y talón
        # que sube cada vez más rápido hasta soltarse (off_push 1). Antes el pie se detenía ~4 cuadros atrás del
        # Al trotar y correr pasaba lo mismo, más fuerte (11-dic): el talón no subía hasta el último cuadro del
        # apoyo, la pierna se estiraba de golpe al tope (rodilla −38° en un cuadro en jog, −36° en run) y el muslo
        # quedaba ~5 cuadros colgando atrás (en la carrera humana medida, ~5 % del ciclo). Ahora el talón sube
        # desde la mitad del apoyo y acelera (off_start 0,5, off_push 1), la pierna de atrás no pasa del 97 % de
        # su largo (back_reach: la rodilla queda a ~28° al despegar, se estira cada vez más despacio como en la
        # carrera medida) y el pie sigue menos hacia atrás: trail 3 cm al trotar y 10 cm al correr (antes 9 y
        # 17); al correr se abre más, como en las referencias. swing_ease 0,3 al trotar, 0,4 al correr.
        trail=0.08 * style["reach"] * max(0.0, u - 0.58) if running else 0.0,
        swing_ease=0.18 + 0.135 * u if running else 0.2,
        off_push=1.0,
        # Caminando el talón empieza a subir poco antes de que pise el otro pie (a la mitad del ciclo): la
        # rodilla de atrás llega estirada (~23°) a ese momento y se dobla de a 12-14° por cuadro hasta despegar.
        # off_soft: grados en que se funden el talón que sube para alcanzar y el del despegue (ver foot_state).
        strike_up=clamp(14 - 10 * u, 0.0, 14.0), off_down=mix(60, 32 + 14 * u, run),
        off_start=0.5 if running else 0.5 / duty - 0.06,
        off_soft=mix(8.0, 0.0, run),
        back_reach=0.97 if running else 0.992,
        # Caminando no se agacha: con la cadera baja la rodilla apoyaba doblada 47° (la referencia, 9-14°)
        # y parecían zapatos pesados. Y va más erguido: 60 % de la inclinación.
        lean=(5 + 13 * u) * style["lean"] * mix(0.6, 1.0, run), crouch=style["crouch"] * run, hips_fwd=0.02,
        # Caminando, recién despegado el pie sigue apuntando hacia abajo con el empeine estirado y el talón
        # sube (la referencia lo mantiene ~8 de 40 cuadros); el tobillo sube lo que haga falta para que la
        # punta no toque el suelo. toe_clear: a cuánto del suelo pasa la punta.
        # Caminando (11-dic): el pie rueda sobre la articulación de los dedos (ball_pivot 1; antes los dedos se
        # hundían 9 mm y raspaban al salir rápido) y la punta llega a 3 cm en el primer 10 % del vuelo (clear_in),
        # no de golpe: con 5 cm de golpe el tobillo subía 58 mm y la rodilla 24° en el cuadro del despegue. Con más
        # de 10 % la punta sale rasante mientras el pie ya avanza a 1,8 m/s y raspa.
        swing_hold=1.0 - run, toe_clear=0.02 if running else 0.03,
        clear_in=0.0 if running else 0.1, ball_pivot=1.0,
        chest_yaw=(3 + 4 * u) * twist, yaw=0.0, roll=1.5 + 1.0 * u,
        sway=clamp(0.014 - 0.006 * u, 0.004, 0.014), torso_bob=1.5,
        # Probado y descartado: pies más abiertos, cadera sin ladeo, mano sin cruzar
        # al pecho y muñeca firme.
        # Caminando, para que los brazos no vayan tiesos, el hombro se mueve 65 % y el codo se dobla y
        # oscila más.
        arm=(14 + 16 * u) * arms * mix(0.65, 1.0, run), arm_bias=3 + 8 * u, arm_in=2.0, arm_cross=28 * run,
        elbow=mix(26, 85, run), elbow_swing=(7 + 6 * u) * arms * mix(1.7, 1.0, run), elbow_lag=0.10,
        shoulder_yaw=(4 + 3 * u) * arms * mix(0.65, 1.0, run), hand_lag=7.0,
    )
    info = dict(
        speed_m_s=round(speed, 3), relative_speed=round(u, 2), running=running, frames=frames,
        cycle_seconds=round(seconds, 4), stride_m=round(stride, 4), steps_per_minute=round(120 / seconds),
        ground_time=round(duty, 3), foot_travel_m=round(duty * stride, 3), bounce_cm=round(bounce * 100, 1),
        lean_deg=round(g["lean"], 1),
    )
    return g, info
