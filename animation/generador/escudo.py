"""Espada de una mano con escudo, al estilo de Bannerlord: guardia, tajo desde el lado del arma, golpe desde arriba,
estocada y escudo en alto. Todo CC0, con poses clave nuestras para todo el cuerpo (ver `armas.py`).

blender -b personajes/goblin/goblin_v14.blend --python generador/locomotion.py --python generador/locomotion.py \
    --python generador/retarget_ual.py --python generador/diagonales.py --python generador/espada_2h.py \
    --python generador/escudo.py --python generador/arco.py --python generador/export_godot.py

Estilo de Bannerlord: varias direcciones y bloqueo con escudo, con la gramática de clips de la espada a dos manos. Sólo
poses nuestras, para poder compartirlas. Sin revés: con escudo sólo se ataca desde el lado del arma, desde arriba
y con estocada.

Medido en `CombatIdle1H01` y `Attack1H01_R` de Kevin Iglesias (21-dic, escalado con `ESCALA`):
- guardia: pie izquierdo adelante (0,29 m) y derecho atrás (0,40 m), 0,28 m afuera cada uno, el derecho abierto 26°;
  cadera girada −36°, pecho −41°, torso inclinado 17°, cadera 0,16 m más baja que de pie. El escudo, 0,37 m delante
  del pecho y 0,31 m a la izquierda;
- tajo a la derecha: en la alzada (0,1 s) la cadera vuelve a −22° y el pecho se enrosca a −58°, la mano 0,46 m
  detrás del pecho; en el contacto (0,17 s después) la cadera baja 0,16 m más, el pie de atrás resbala 0,19 m atrás y
  el pecho está en +11°; en el seguimiento (0,13 s después) el pecho llega a +63° inclinado 31°, la mano 0,68 m
  delante. El escudo va con el pecho. Vuelve a la guardia en 0,7 s. Nuestros tiempos son algo más lentos, para el
  juego.
El golpe desde arriba, la estocada y el bloqueo no tienen referencia de una mano con escudo: son nuestros,
con la misma forma de cuerpo.
En el tajo la hoja va plana (`PLANA`), para que corte con el filo: con la cara libre pegaba de plano. Para que la
muñeca no se quiebre, en el contacto la mano va afuera, a la derecha, y la hoja adelante: el pulgar apunta afuera y
adelante, y al terminar la hoja sigue al frente, no cruzada hacia adentro. Desde arriba y en la estocada la cara
libre ya queda de canto. Regla: la espada gira y el pulgar siempre apunta hacia afuera y adelante.

La espada mide 94 cm (Iron Spatha, `wiki_weapons.json` de mount-and-blade-godot) y el escudo 110 cm de alto (Simple
Kite Shield, `weapon_length` de `items.json`); el resto de sus medidas es nuestro. La espada va en la mano derecha
como la de dos manos (`EMPUNADURA`); el escudo, de la manija del centro (`PUNO_CENTRAL`): mira hacia donde
apuntan los dedos, así la muñeca va recta y el escudo mira adonde apunta el antebrazo.
"""
import os

import bpy

aqui = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador"))
with open(os.path.join(aqui, "armas.py"), encoding="utf-8") as fh:
    exec(compile(fh.read(), os.path.join(aqui, "armas.py"), "exec"), globals())

ESPADA = "Espada1H"
LARGO = 0.94
POMO = 0.07
GUARDA = 0.16
ANCHO_HOJA = 0.04
ESCUDO_OBJ = "Escudo"
ESCUDO_ALTO = 1.10
ESCUDO_ANCHO = 0.50
ESCUDO_GRUESO = 0.03
ESCUDO_ARRIBA = 0.40
ESCUDO_AFUERA = 0.05
UNA = dict(arma=E["UNA_MANO"])

LIBRE = None
PLANA = (0.0, 0.0, -1.0)
ESTILO = dict(
    postura=dict(yaw=-36.0, hips_z=-0.10, L_f=0.22, L_x=0.08, R_f=-0.23, R_x=0.07, R_toe_in=-26.0),
    adelante=12.0, giro=-5.0, rodillas={"R": 1.0},
    guardia={
        "Right": ((-0.32, 0.44, -0.52), (-0.36, -0.78, 0.51), (0.56, -0.62, -0.55)),
        "Left": ((0.43, -0.47, -0.58), (0.0, 0.15, 1.0), LIBRE),
    },
)
ABIERTO = ((0.62, -0.30, -0.55), (0.0, 0.15, 1.0), LIBRE)
ALZADO = ((0.20, -0.80, -0.10), (0.0, 0.1, 1.0), LIBRE)
EN_ALTO = dict(adelante=15.0, giro=-12.0, pies=dict(hips_z=-0.02))
BLOQUEO = (("windup", 0.20, EN_ALTO, {"Left": ALZADO}), ("recover", 0.25, {}, {"Left": None}))
GOLPES = {
    "right": (
        ("windup", 0.25, dict(pies=dict(yaw=14.0, hips_z=-0.04), giro=-36.0, adelante=0.0),
         {"Right": ((-0.55, 0.35, -0.05), (-0.7, 0.55, 0.45), (-0.21, -0.77, 0.61))}),
        ("release", 0.12, dict(pies=dict(yaw=21.0, hips_z=-0.11, R_f=-0.12), giro=26.0, adelante=14.0),
         {"Right": ((-0.58, -0.60, -0.30), (0.3, -0.95, 0.0), PLANA)}),
        ("release", 0.10, dict(pies=dict(yaw=5.0, hips_z=-0.09, R_f=-0.12), giro=75.0, adelante=25.0),
         {"Right": ((0.25, -0.85, -0.35), (0.85, -0.5, -0.1), PLANA)}),
        ("recover", 0.55, {}, {"Right": None}),
    ),
    "up": (
        ("windup", 0.28, dict(pies=dict(yaw=6.0, hips_z=-0.02), giro=-25.0, adelante=-6.0),
         {"Right": ((0.0, 0.20, 0.85), (0.0, 0.97, 0.1), LIBRE)}),
        ("release", 0.12, dict(pies=dict(yaw=10.0, hips_z=-0.10), giro=5.0, adelante=22.0),
         {"Right": ((0.05, -0.85, -0.30), (0.0, -0.75, 0.66), LIBRE)}),
        ("release", 0.10, dict(pies=dict(yaw=10.0, hips_z=-0.10), giro=12.0, adelante=28.0),
         {"Right": ((0.10, -0.65, -0.62), (0.0, -0.9, 0.3), LIBRE)}),
        ("recover", 0.50, {}, {"Right": None}),
    ),
    "thrust": (
        ("windup", 0.28, dict(pies=dict(yaw=-6.0, hips_z=-0.02), giro=-30.0, adelante=4.0),
         {"Right": ((-0.25, 0.55, -0.35), (0.05, -1.0, 0.12), LIBRE), "Left": ABIERTO}),
        ("release", 0.12, dict(pies=dict(yaw=14.0, hips_z=-0.08, L_f=0.08), giro=15.0, adelante=18.0),
         {"Right": ((0.0, -0.78, -0.50), (0.0, -0.94, 0.33), LIBRE)}),
        ("release", 0.08, dict(pies=dict(yaw=14.0, hips_z=-0.08, L_f=0.08), giro=18.0, adelante=20.0),
         {"Right": ((0.02, -0.82, -0.48), (0.0, -0.96, 0.28), LIBRE)}),
        ("recover", 0.50, {}, {"Right": None, "Left": None}),
    ),
}


def espada_malla(rig, agarre_):
    """La espada a lo largo de +Y desde el puño: pomo y mango atrás, guarda y hoja adelante."""
    v, caras = [], []
    caja(v, caras, -0.012, 0.012, -POMO, 0.05, -0.012, 0.012)
    caja(v, caras, -0.02, 0.02, -POMO - 0.02, -POMO, -0.02, 0.02)
    caja(v, caras, -GUARDA / 2, GUARDA / 2, 0.05, 0.07, -0.014, 0.014)
    caja(v, caras, -ANCHO_HOJA / 2, ANCHO_HOJA / 2, 0.07, LARGO - POMO - 0.02, -0.005, 0.005)
    return colgar(rig, ESPADA, v, caras, (0.62, 0.64, 0.68, 1.0), agarre_, (0.07, LARGO - POMO - 0.02),
                  E["UNA_MANO"])


def escudo_malla(rig, agarre_):
    """Escudo de cometa en el plano X-Y del agarre (Y arriba, Z al frente): ancho arriba, en punta abajo, con el puño
    detrás de su centro."""
    contorno = [(-ESCUDO_ANCHO / 2, ESCUDO_ARRIBA), (ESCUDO_ANCHO / 2, ESCUDO_ARRIBA), (ESCUDO_ANCHO / 2, 0.0),
                (0.0, ESCUDO_ARRIBA - ESCUDO_ALTO), (-ESCUDO_ANCHO / 2, 0.0)]
    n = len(contorno)
    v = [(x, y, ESCUDO_AFUERA + z) for z in (-ESCUDO_GRUESO / 2, ESCUDO_GRUESO / 2) for x, y in contorno]
    caras = [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    caras += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return colgar(rig, ESCUDO_OBJ, v, caras, (0.45, 0.30, 0.18, 1.0), agarre_)


def agarres_de(rig):
    return {"Right": agarre(rig, "Right", EMPUNADURA, atras=E["MANO_ADELANTE"], simetrica=True),
            "Left": agarre(rig, "Left", PUNO_CENTRAL, sigue=1.0)}


def armar():
    escena = bpy.context.scene
    escena.render.fps, escena.render.fps_base = FPS, 1.0
    rig = L["Rig"](bpy.data.objects[L["RIG_NAME"]])
    agarres = agarres_de(rig)
    espada_malla(rig, agarres["Right"])
    escudo_malla(rig, agarres["Left"])
    escribir = E["U"]["escribir"]
    escribir(rig, E["nombre_clip"]("guard", ciclo=True, **UNA), en_guardia(rig, ESTILO, agarres))
    informe = {}
    for direccion, claves in GOLPES.items():
        fases_ = por_claves(rig, ESTILO, agarres, claves)
        informe[direccion] = E["escribir_por_fases"](rig, E["nombre_ataque"](direccion, **UNA), fases_)
        informe[direccion + "_punta_m_s"] = rapidez_maxima(rig, fases_, agarres["Right"], LARGO - POMO)
    bloqueo = E["nombre_clip"]("block", E["ESCUDO"], **UNA)
    informe["block"] = E["escribir_por_fases"](rig, bloqueo, por_claves(rig, ESTILO, agarres, BLOQUEO))
    alzado = en_guardia(rig, ESTILO, agarres, EN_ALTO, dict(ESTILO["guardia"], Left=ALZADO))
    escribir(rig, E["nombre_espera"](bloqueo), alzado)
    return informe


if globals().get("ESCUDO_AUTORUN", True):
    for clave, valor in armar().items():
        print("1H", clave, valor)
