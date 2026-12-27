"""El arco: guardia, tensar, sostener tensado y soltar. Todo CC0, con poses clave nuestras para todo el cuerpo (ver
`armas.py`).

Corre después de `escudo.py`, en la misma llamada a Blender (ver su encabezado).

Ciclo de tiro al estilo de Bannerlord, sólo con poses nuestras, para poder compartirlas.

- `bow-guard-loop`: la guardia (`ESTILO`), con el arco bajo, adelante, como un bastón;
- `bow-shoot`: un clip con los marcadores `windup` (paso a la postura de tiro, alzar el arco con la mano en la cuerda
  y tensar hasta la mandíbula), `release` (la mano de la cuerda salta atrás) y `recover` (sostiene un momento y
  vuelve a la guardia) (`TIRO`);
- `bow-shoot-hold-loop`: tensado, la espera que dura lo que el jugador quiera.

Medido en `BowIdle01` y `BowShot01` de Kevin Iglesias (21-dic, escalado con `ESCALA`):
- guardia: pie izquierdo 0,14 m adelante y 0,21 m afuera, derecho 0,28 m atrás y 0,19 m afuera; cadera −30°, pecho
  −45°; el puño del arco 0,32 m delante del pecho y 0,16 m abajo, codo doblado 49°, muñeca 25°;
- tensado: de lado al blanco, cadera −84° y pecho −93°; los pies en la línea del tiro (izquierdo 0,27 m adelante,
  derecho 0,37 m atrás) con los dedos de través; el brazo del arco recto, el puño 0,62 m delante del pecho y 0,18 m
  arriba, muñeca 14°; la mano de la cuerda 0,22 m detrás del pecho y 0,24 m arriba, en la mandíbula, codo a 121°;
- al empezar a tensar, el pecho va 26° menos girado que la cadera y la mano de la cuerda está adelante, en el arco;
- tiempos: tensar 0,83 s; soltar y volver 0,8 s.
El arco mide 110 cm (Hunting Bow, `weapon_length` de `items.json` de mount-and-blade-godot); su curva y su grosor son
nuestros. Lo agarra la izquierda con el pulgar hacia la pala de arriba (`ARCO_EN_MANO`). Todavía sin cuerda ni flecha.
"""
import math
import os

import bpy

aqui = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador"))
with open(os.path.join(aqui, "armas.py"), encoding="utf-8") as fh:
    exec(compile(fh.read(), os.path.join(aqui, "armas.py"), "exec"), globals())

ARCO_OBJ = "Arco"
ARCO_LARGO = 1.10
ARCO_CURVA = 0.12
ARCO_GROSOR = 0.025
TRAMOS = 8
ARCO = dict(arma=E["ARCO"])

PULGAR_ARRIBA = (0.0, 0.0, 1.0)
ESTILO = dict(
    postura=dict(yaw=-30.0, L_f=0.12, L_x=0.035, R_f=-0.16, R_x=0.02),
    adelante=2.0, giro=-15.0, rodillas={"R": 1.0},
    guardia={"Left": ((0.05, -0.43, -0.80), (-0.81, -0.56, 0.17), None)},
)
DE_LADO = dict(yaw=-54.0, L_f=0.09, L_x=-0.10, R_f=-0.05, R_x=-0.126, L_toe_in=75.0, R_toe_in=-75.0,
               L_knee_in=60.0)
APUNTA = ((-0.23, -0.97, -0.01), (0.1, 0.0, 1.0), None)
ALZANDO = ((-0.14, -0.92, -0.09), (-0.18, -0.17, 0.97), None)
EN_LA_CUERDA = ((-0.36, -0.72, -0.04), (0.0, -1.0, 0.0), PULGAR_ARRIBA)
TENSADO = ((-0.49, 0.03, 0.06), (0.05, -1.0, 0.0), PULGAR_ARRIBA)
SUELTA = ((-0.52, 0.18, 0.08), (0.2, -1.0, 0.1), PULGAR_ARRIBA)
TENSANDO = dict(pies=DE_LADO, giro=17.0, adelante=0.0)
TENSO = dict(pies=DE_LADO, giro=-9.0, adelante=0.0)
TIRO = (
    ("windup", 0.35, TENSANDO, {"Left": ALZANDO, "Right": EN_LA_CUERDA}),
    ("windup", 0.48, TENSO, {"Left": APUNTA, "Right": TENSADO}),
    ("release", 0.05, TENSO, {"Right": SUELTA}),
    ("recover", 0.25, TENSO, {}),
    ("recover", 0.55, {}, {"Left": None, "Right": None}),
)


def arco_malla(rig, agarre_):
    """El arco a lo largo de ±Y desde el puño, una barra de sección cuadrada que se curva hacia +Z hacia las puntas,
    con `TRAMOS` tramos por pala."""
    g = ARCO_GROSOR / 2
    v, caras = [], []
    estaciones = [k / TRAMOS for k in range(-TRAMOS, TRAMOS + 1)]
    for t in estaciones:
        z = ARCO_CURVA * math.sin(math.pi / 2 * abs(t)) ** 2
        v.extend(((-g, t * ARCO_LARGO / 2, z - g), (g, t * ARCO_LARGO / 2, z - g), (g, t * ARCO_LARGO / 2, z + g),
                  (-g, t * ARCO_LARGO / 2, z + g)))
    for k in range(len(estaciones) - 1):
        a, b = 4 * k, 4 * (k + 1)
        caras.extend((a + j, b + j, b + (j + 1) % 4, a + (j + 1) % 4) for j in range(4))
    caras.extend(((3, 2, 1, 0), (len(v) - 4, len(v) - 3, len(v) - 2, len(v) - 1)))
    return colgar(rig, ARCO_OBJ, v, caras, (0.40, 0.26, 0.14, 1.0), agarre_)


def agarres_de(rig):
    return {"Left": agarre(rig, "Left", ARCO_EN_MANO), "Right": agarre(rig, "Right", MANO_SOLA, rueda=True)}


def armar():
    escena = bpy.context.scene
    escena.render.fps, escena.render.fps_base = FPS, 1.0
    rig = L["Rig"](bpy.data.objects[L["RIG_NAME"]])
    agarres = agarres_de(rig)
    arco_malla(rig, agarres["Left"])
    escribir = E["U"]["escribir"]
    escribir(rig, E["nombre_clip"]("guard", ciclo=True, **ARCO), en_guardia(rig, ESTILO, agarres))
    clip = E["nombre_clip"](E["TIRO"], **ARCO)
    informe = dict(shoot=E["escribir_por_fases"](rig, clip, por_claves(rig, ESTILO, agarres, TIRO)))
    escribir(rig, E["nombre_espera"](clip), en_guardia(rig, ESTILO, agarres, TENSO,
                                                       {"Left": APUNTA, "Right": TENSADO}))
    return informe


if globals().get("ARCO_AUTORUN", True):
    for clave, valor in armar().items():
        print("BOW", clave, valor)
