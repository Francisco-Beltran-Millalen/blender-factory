"""Qué manijas hay, qué hueso copia cada una y de cuál cuelga. Aquí está todo lo propio de este cuerpo y su espada.

Con un clip original las restricciones están apagadas y manda la animación de siempre. Con una corrección, mandan las manijas.
"""
import math

import bpy
from mathutils import Matrix, Vector

MARCA = "manija"
FPS = 60

# manija: (hueso del juego que copia, manija de la que cuelga, nombre en el panel, color)
VISIBLES = {
    "cadera": ("Hips", None, "Cadera", "THEME09"),
    "pecho": ("Chest", "cadera", "Pecho", "THEME03"),
    "cabeza": ("Head", None, "Cabeza", "THEME07"),
    "cuello": ("Neck", None, "Cuello", "THEME07"),
    "espada": ("Weapon", "pecho", "Espada", "THEME01"),
    "espada-punta": ("Weapon", "espada", "Punta", "THEME02"),
    "espada-puno": ("Weapon", "espada", "Puño", "THEME02"),
    "espada-filo": ("Weapon", "espada", "Filo", "THEME02"),
    "pie-izq": ("LeftFoot", None, "Pie izquierdo", "THEME04"),
    "pie-der": ("RightFoot", None, "Pie derecho", "THEME06"),
    "rodilla-izq": ("LeftLowerLeg", "cadera", "Rodilla izquierda", "THEME04"),
    "rodilla-der": ("RightLowerLeg", "cadera", "Rodilla derecha", "THEME06"),
    "muneca-izq": ("LeftHand", "mano-izq", "Mano izquierda", "THEME04"),
    "palma-der": ("RightHand", "mano-der", "Mano derecha", "THEME06"),
    "mano-der": ("RightHand", "espada", "Muñeca", "THEME02"),
    "hombro-izq": ("LeftShoulder", "Chest", "Hombro izquierdo", "THEME04"),
    "hombro-der": ("RightShoulder", "Chest", "Hombro derecho", "THEME06"),
    "codo-izq": ("LeftLowerArm", "pecho", "Codo izquierdo", "THEME04"),
    "codo-der": ("RightLowerArm", "pecho", "Codo derecho", "THEME06"),
}
AYUDA = {
    "cadera": "Arrastra todo menos los pies. G mueve, R gira",
    "pecho": "Arrastra los brazos y la espada. R gira",
    "cabeza": "Sólo la cabeza. R gira",
    "cuello": "Se dobla y se lleva la cabeza. R gira",
    "espada": "Arrastra las dos manos. G mueve, R gira",
    "espada-punta": "Adónde apunta la espada; el puño queda quieto. G mueve",
    "espada-puno": "Dónde está el mango; la espada sigue apuntando al mismo sitio. G mueve",
    "espada-filo": "La hoja gira sobre sí misma. R gira",
    "pie-izq": "Arrastra la pierna. G mueve, R gira",
    "pie-der": "Arrastra la pierna. G mueve, R gira",
    "rodilla-izq": "Hacia dónde apunta la rodilla; el pie no se mueve. G mueve",
    "rodilla-der": "Hacia dónde apunta la rodilla; el pie no se mueve. G mueve",
    "muneca-izq": "Sólo esa mano; la espada queda quieta. G mueve, R gira",
    "palma-der": "Sólo esa mano; la espada queda quieta. G mueve, R gira",
    "mano-der": "La espada gira en la muñeca derecha; el brazo queda quieto. R gira",
    "hombro-izq": "Sube, baja, adelanta o atrasa el hombro; la mano no se mueve. G mueve",
    "hombro-der": "Sube, baja, adelanta o atrasa el hombro; la mano no se mueve. G mueve",
    "codo-izq": "Hacia dónde apunta el codo; la mano no se mueve. G mueve",
    "codo-der": "Hacia dónde apunta el codo; la mano no se mueve. G mueve",
}
# codo: (lado, hacia dónde dobla el codo alrededor del brazo, medido en los clips; siempre es el mismo)
CODOS = {"codo-izq": ("Left", math.radians(-175)), "codo-der": ("Right", math.radians(-5))}
RODILLAS = {"rodilla-izq": ("Left", math.radians(-90)), "rodilla-der": ("Right", math.radians(-90))}
DOBLECES = {**CODOS, **RODILLAS}
HOMBROS = {"hombro-izq": "Left", "hombro-der": "Right"}         # la clavícula apunta a su manija, que está donde nace el brazo
SALIENTE = .15         # metros: cuánto se separa la manija del codo o de la rodilla
# Las manos se mueven y giran donde agarran el puño: la espada queda quieta. La muñeca derecha, en cambio, se lleva la espada.
PALMA = Vector((.01, .093, -.047))     # metros, desde la muñeca hasta el puño de la espada: la media de los 117 clips
PALMA_DER = Vector((0, .088, -.047))
SOLO_MUEVEN = (*DOBLECES, *HOMBROS)
SOLO_GIRAN = ("pecho", "cabeza", "cuello", "mano-der", "espada-filo")
# Retoques sobre `espada`, en cero mientras no se tocan. Con la punta el puño queda quieto, y al revés; el filo gira sobre la hoja.
DE_LA_ESPADA = ("espada-punta", "espada-puno", "espada-filo")
EJE = "espada-eje"         # ya en el puño y apuntando a la punta: de aquí cuelga el filo, y del filo la mano derecha
LARGO_MANGO = .2
# ayudas que no se ven. Los pares a/b dejan a la columna y al cuello a medio camino entre sus dos vecinos.
OCULTAS = {
    "mano-izq": ("LeftHand", "Weapon"),
    "columna-a": ("Spine", "cadera"), "columna-b": ("Spine", "pecho"),
    "cuello-a": ("Neck", "pecho"), "cuello-b": ("Neck", "cabeza"),
}
PRIMERAS = ("cadera", "pecho", "cabeza", "espada", "pie-izq", "pie-der")
PUNTA = "punta"
AGARRE, AGARRE_DER = "agarre-izq", "agarre-der"      # a donde va cada mano, después de girar en su palma
ARMA = "arma"              # dónde está la espada en la mano derecha según el clip: así la mano se mueve sin llevársela
RUMBO = "rumbo"            # hacia dónde mira `Root` en los clips que giran. No mueve nada aquí: se usa al llevarlo al juego
MIRA = "mira"              # en un cuerpo que avanza, la vista sigue a este punto
AYUDAS = ("punta", "espada-eje", AGARRE, AGARRE_DER, ARMA, RUMBO, MIRA)
LARGO_HOJA = .97
DE_GLTF = Matrix.Rotation(math.pi / 2, 4, "X")       # ejes de glTF (+Y arriba) a los de Blender (+Z arriba)


# Un cuerpo sin espada: cada mano cuelga del pecho y se mueve sola
MANOS_LIBRES = {"mano-der": ("RightHand", "pecho"), "mano-izq": ("LeftHand", "pecho")}
AYUDA_LIBRE = {"pecho": "Arrastra los brazos. R gira", "muneca-izq": "Lleva la mano; el brazo la sigue. G mueve, R gira",
               "palma-der": "Lleva la mano; el brazo la sigue. G mueve, R gira"}
_CON_ARMA = dict(VISIBLES), dict(OCULTAS), dict(AYUDA), dict(DOBLECES)
_puesto = {}


def con_arma(ob=None):
    ob = ob or rig()
    return ob is not None and "Weapon" in ob.data.bones


def usar(ob):
    """Deja las manijas que tiene este cuerpo. `ob["giros"]`: hacia dónde doblan sus codos y rodillas, si no es como en el humano."""
    como = con_arma(ob), tuple(sorted(dict(ob.get("giros", {})).items()))
    if _puesto.get("como") == como:
        return
    _puesto["como"] = como
    for d, base in zip((VISIBLES, OCULTAS, AYUDA, DOBLECES), _CON_ARMA):
        d.clear()
        d.update(base)
    if not como[0]:
        for nombre in ("espada", *DE_LA_ESPADA, "mano-der"):
            del VISIBLES[nombre], AYUDA[nombre]
        OCULTAS.update(MANOS_LIBRES)
        AYUDA.update(AYUDA_LIBRE)
    for nombre, giro in como[1]:
        DOBLECES[nombre] = (DOBLECES[nombre][0], giro)
    for d in (CODOS, RODILLAS):
        d.update({n: DOBLECES[n] for n in d})


def rig():
    """El esqueleto que tiene manijas, se llame como se llame."""
    ob = next((o for o in bpy.data.objects if o.type == "ARMATURE" and "cadera" in o.data.bones), None)
    if ob:
        usar(ob)
    return ob


def armazon():
    """Las manijas que copian un hueso tal cual, cada una después de aquella de la que cuelga."""
    return [n for n in dict.fromkeys((*PRIMERAS, "mano-der", *OCULTAS)) if n in VISIBLES or n in OCULTAS]


def copia(nombre):
    return VISIBLES[nombre][0] if nombre in VISIBLES else OCULTAS[nombre][0]


def cuelga(nombre):
    return VISIBLES[nombre][1] if nombre in VISIBLES else OCULTAS[nombre][1]


def del_juego(ob):
    if "huesos" in ob:              # los que se animan; a los demás los mueven sus propias restricciones
        return list(ob["huesos"])
    return [b.name for b in ob.data.bones if b.name not in VISIBLES and b.name not in OCULTAS and b.name not in AYUDAS]


def activar(ob, manda):
    """`manda`: el cuerpo sigue a las manijas. Si no, se ve el clip original y las manijas se esconden."""
    if "Manijas" in ob.data.collections:
        ob.data.collections["Manijas"].is_visible = manda
    for pb in ob.pose.bones:
        for r in pb.constraints:
            if r.name.startswith(MARCA):
                r.mute = not manda


def lugar_del_codo(nombre, brazo, antebrazo, mano):
    """Dónde va la manija del codo o de la rodilla para que el brazo o la pierna quede como está. Recibe las matrices de sus tres huesos."""
    _, giro = DOBLECES[nombre]
    eje = (mano.translation - brazo.translation).normalized()
    m = brazo.to_3x3()
    hacia = m.col[0] * math.cos(giro) + m.col[2] * math.sin(giro)
    hacia = (hacia - eje * hacia.dot(eje)).normalized()
    codo = antebrazo.translation.copy()
    if not con_arma():                   # aquí el muslo rueda sin la rodilla: la manija va en el plano del muslo, que es el que mira Blender
        fuera = codo - brazo.translation
        fuera -= eje * fuera.dot(eje)
        codo += hacia * fuera.length - fuera
    return codo + hacia * SALIENTE


def brazo_de(nombre):
    return [DOBLECES[nombre][0] + h for h in (("UpperArm", "LowerArm", "Hand") if nombre in CODOS else ("UpperLeg", "LowerLeg", "Foot"))]
