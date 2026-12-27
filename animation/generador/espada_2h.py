"""Ataques con espada a dos manos para el goblin, en las cuatro direcciones de Mount & Blade, con poses clave nuestras.

blender -b personajes/goblin/goblin_v14.blend --python generador/locomotion.py --python generador/locomotion.py \
    --python generador/retarget_ual.py --python generador/diagonales.py --python generador/espada_2h.py \
    --python generador/escudo.py --python generador/arco.py --python generador/export_godot.py
No guarda el .blend: la espada y las acciones nuevas se crean en cada corrida y salen en la exportación.

Todo es nuestro (CC0): ninguna animación de terceros entra en estos clips (las que derivan
de paquetes comerciales no se pueden publicar). El cuerpo de la guardia es el `idle-loop` del taller con el torso torcido y una
respiración nuestra; cada golpe es una tabla de poses clave (`GOLPES`): dónde va el puño derecho respecto de un hueso
de la guardia, hacia dónde apunta la hoja y cuánto se dobla (`adelante`) y se tuerce (`giro`) el torso. Entre dos
claves el puño va en línea, la hoja gira y el torso se mueve con el mismo ritmo suave. Las dos manos se ponen en el
mango en cada cuadro con IK (`agarrar`, en `espada_2h_brazos.py`).

Cada ataque es un clip con un marcador por fase de Bannerlord (`act_ready_*`, `act_release_*`) y su espera en ciclo,
con los nombres de `espada_2h_nombres.py` (`escribir_por_fases`). Aquí salen el tajo
de arriba y la estocada (`GOLPES`); los tajos de los lados son de cuerpo entero (`espada_2h_tajo.py`, 20-dic: los
de aquí se borraron para que el juego tenga un solo sistema). Además `2h-guard-loop` y la guardia viva
(`espada_2h_postura.py`). La espada mide 96 cm, el Iron Broadsword de Bannerlord (clase Two-handed sword,
`wiki_weapons.json` de mount-and-blade-godot); sus proporciones son nuestras.

Ejes de las claves: x+ hacia la izquierda del goblin, y+ atrás, z+ arriba; `giro` positivo lleva el hombro izquierdo
atrás y `adelante` positivo dobla el torso hacia adelante.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

aqui = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador"))
D_ = {"DIAGONALES_AUTORUN": False}
with open(os.path.join(aqui, "diagonales.py"), encoding="utf-8") as fh:
    exec(compile(fh.read(), os.path.join(aqui, "diagonales.py"), "exec"), D_)
U = {"escribir": lambda rig, nombre, cuadros: D_["escribir"](rig, nombre, cuadros, None)}
L = D_["L"]
Y = Vector((0.0, 1.0, 0.0))
FPS = L["FPS"]

ESPADA = "Espada2H"
LARGO = 0.96
MANGO = 0.22
GUARDA = 0.20
ANCHO_HOJA = 0.045
SEPARACION = 0.09
AGARRE_DERECHA = Matrix(((0.0, 0.0, -1.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
AGARRE_IZQUIERDA = AGARRE_DERECHA
MANO_ADELANTE = 0.045
FILO_GUARDIA = Matrix(((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))

QUIETO = "idle-loop"
GUARDIA_GIRO = -15.0
GUARDIA_ADELANTE = 4.0
GUARDIA = ("Chest", (-0.10, -0.28, -0.10), (0.0, -0.35, 0.94))
RESPIRA = -2.0
VUELTA = 80

TORSO = {"Spine": 0.5, "Chest": 1.0, "Neck": 1.0, "Head": 0.6, "LeftShoulder": 1.0, "RightShoulder": 1.0}
TORSO_GIRO = {"Spine": 0.5, "Chest": 1.0, "Neck": 0.4, "Head": 0.0, "LeftShoulder": 1.0, "RightShoulder": 1.0}

TIEMPOS_TAJO = (23, 13, 60)
TIEMPOS_ESTOCADA = (14, 10, 58)
ARRIBA = (
    [("Head", (-0.13, -0.03, 0.10), (0.25, 0.55, 0.80), -8.0, 0.0)],
    [("Chest", (-0.08, -0.33, 0.30), (0.0, -0.55, 0.83), 8.0, 0.0),
     ("Chest", (-0.04, -0.30, -0.05), (0.0, -0.80, -0.60), 24.0, 0.0)],
)
ESTOCADA = (
    [("Chest", (-0.16, 0.02, -0.22), (0.05, -0.97, 0.20), -5.0, -25.0)],
    [("Chest", (-0.03, -0.42, -0.04), (0.0, -1.0, 0.05), 14.0, 10.0)],
)


def espejar_clave(clave):
    hueso, puno, hoja, adelante, giro = clave
    return hueso, (-puno[0], puno[1], puno[2]), (-hoja[0], hoja[1], hoja[2]), adelante, -giro


GOLPES = {
    "up": (ARRIBA, TIEMPOS_TAJO),
    "thrust": (ESTOCADA, TIEMPOS_ESTOCADA),
}


def agarre_nuestro(rig):
    """El mango pasa `MANO_ADELANTE` más atrás que el centro del puño, hacia la muñeca: así
    el mango no queda en la punta de los dedos y los nudillos van delante del mango."""
    corrido = Vector((0.0, MANO_ADELANTE, 0.0))
    return dict(puno_R=puno(rig, "Right") - corrido, puno_L=puno(rig, "Left") - corrido, R=AGARRE_DERECHA,
                L=AGARRE_IZQUIERDA, separacion=SEPARACION)


def espada_malla(rig, agarre):
    """La espada, hija del hueso RightHand, con el puño derecho en el origen y la hoja a lo largo de +Y."""
    vieja = bpy.data.objects.get(ESPADA)
    if vieja:
        bpy.data.objects.remove(vieja, do_unlink=True)
    guarda = agarre["separacion"] * 0.5 + 0.04
    hoja = LARGO - MANGO - 0.03 - 0.025
    v, caras = [], []

    def caja(x0, x1, y0, y1, z0, z1, x_punta=None):
        n = len(v)
        for y in (y0, y1):
            a = x_punta if (x_punta is not None and y == y1) else None
            for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1)):
                v.append((a if a is not None else x, y, z if a is None else z * 0.3))
        caras.extend([(n, n + 1, n + 2, n + 3), (n + 4, n + 7, n + 6, n + 5), (n, n + 4, n + 5, n + 1),
                      (n + 1, n + 5, n + 6, n + 2), (n + 2, n + 6, n + 7, n + 3), (n + 3, n + 7, n + 4, n)])

    caja(-0.014, 0.014, guarda - MANGO, guarda, -0.014, 0.014)
    caja(-0.022, 0.022, guarda - MANGO - 0.03, guarda - MANGO + 0.005, -0.022, 0.022)
    caja(-GUARDA / 2, GUARDA / 2, guarda, guarda + 0.025, -0.015, 0.015)
    caja(-ANCHO_HOJA / 2, ANCHO_HOJA / 2, guarda + 0.025, guarda + 0.025 + hoja - 0.08, -0.006, 0.006)
    caja(-ANCHO_HOJA / 2, ANCHO_HOJA / 2, guarda + 0.025 + hoja - 0.08, guarda + 0.025 + hoja, -0.006, 0.006, 0.0)
    malla = bpy.data.meshes.new(ESPADA)
    malla.from_pydata(v, [], caras)
    malla.update()
    material = bpy.data.materials.get(ESPADA) or bpy.data.materials.new(ESPADA)
    material.diffuse_color = (0.62, 0.64, 0.68, 1.0)
    malla.materials.append(material)
    ob = bpy.data.objects.new(ESPADA, malla)
    ob["filo_desde_y"] = guarda + 0.025
    ob["filo_hasta_y"] = guarda + 0.025 + hoja
    ob["filo_clips"] = nombre_clip("*")
    bpy.context.scene.collection.objects.link(ob)
    hueso = rig.ob.data.bones["RightHand"]
    ob.parent, ob.parent_type, ob.parent_bone = rig.ob, "BONE", "RightHand"
    cola = Matrix.Translation(Vector((0.0, hueso.length, 0.0)))
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_basis = cola.inverted() @ Matrix.Translation(agarre["puno_R"]) @ agarre["R"].to_4x4()
    return ob


def quietas_de(cuadro):
    """Las clavículas antes de que los brazos las levanten (`subir_claviculas`): las que guardó `agarrar` la primera
    vez que le puso las manos al cuadro, o las del cuadro si nunca tuvo manos. Levantar siempre desde ellas hace que
    poner las manos dos veces dé lo mismo que una (20-dic: la espera y las cadenas las subían otros 26°)."""
    return cuadro.get("quietas") or {lado: cuadro["D"][lado + "Shoulder"] for lado in LADOS_CLAVICULA}


def fundir(cuadro, hacia, w):
    def mezcla(a, b):
        return a.to_quaternion().slerp(b.to_quaternion(), w).to_matrix()
    D = {b: mezcla(cuadro["D"][b], hacia["D"][b]) for b in cuadro["D"]}
    salida = dict(D=D, pos={"Hips": cuadro["pos"]["Hips"].lerp(hacia["pos"]["Hips"], w)})
    if "quietas" in cuadro or "quietas" in hacia:
        a, b = quietas_de(cuadro), quietas_de(hacia)
        salida["quietas"] = {lado: mezcla(a[lado], b[lado]) for lado in LADOS_CLAVICULA}
    return salida


def copia(cuadro):
    nuevo = dict(D={b: m.copy() for b, m in cuadro["D"].items()}, pos={"Hips": cuadro["pos"]["Hips"].copy()})
    if "quietas" in cuadro:
        nuevo["quietas"] = {lado: m.copy() for lado, m in cuadro["quietas"].items()}
    return nuevo


def giro_de_hoja(hacia, modelo):
    """Giro de espada con la hoja hacia `hacia` y el plano de la hoja lo más parecido al de `modelo`."""
    y = Vector(hacia).normalized()
    z = modelo.col[2] - y * modelo.col[2].dot(y)
    z.normalize()
    return Matrix((y.cross(z), y, z)).transposed()


def mezclar_espadas(a, b, w):
    return a[0].lerp(b[0], w), a[1].to_quaternion().slerp(b[1].to_quaternion(), w).to_matrix()


def inclinar(rig, cuadros, espadas, angulos, eje="X", partes=TORSO):
    """Gira el torso en cada cuadro alrededor de un eje del personaje: "X" lo dobla adelante (positivo) o atrás, "Z"
    lo tuerce (positivo lleva el hombro izquierdo atrás). Con `espadas`, la espada va con el pecho."""
    for i, cuadro in enumerate(cuadros):
        pos = fk(cuadro["D"], rig, cuadro["pos"]["Hips"])
        pecho = Matrix.Rotation(angulos[i], 3, eje)
        for b, parte in partes.items():
            cuadro["D"][b] = Matrix.Rotation(angulos[i] * parte, 3, eje) @ cuadro["D"][b]
        if espadas is not None:
            doblado = fk(cuadro["D"], rig, cuadro["pos"]["Hips"])
            mano, giro = espadas[i]
            espadas[i] = (doblado["Chest"] + pecho @ (mano - pos["Chest"]), pecho @ giro)


def guardia_quieta(rig):
    """El primer cuadro del `idle-loop` con el torso de la guardia."""
    cuadros, _ = D_["leer_accion"](rig, QUIETO)
    cuerpo = copia(cuadros[0])
    inclinar(rig, [cuerpo], None, [math.radians(GUARDIA_GIRO)], "Z", TORSO_GIRO)
    inclinar(rig, [cuerpo], None, [math.radians(GUARDIA_ADELANTE)], "X")
    return cuerpo


def resolver(rig, cuerpo, clave):
    hueso, puno_desde, hoja, adelante, giro = clave
    pos = fk(cuerpo["D"], rig, cuerpo["pos"]["Hips"])
    return pos[hueso] + Vector(puno_desde), Vector(hoja).normalized(), adelante, giro


def recorrido(rig, cuerpo, tramos):
    """Desde la guardia, pasando por las claves de cada tramo ((cuadros, claves), donde la clave None es la guardia)
    con un ritmo suave por tramo. Devuelve los cuerpos (con el torso doblado y torcido) y las espadas."""
    guardia = resolver(rig, cuerpo, GUARDIA + (0.0, 0.0))
    filo = giro_de_hoja(guardia[1], FILO_GUARDIA)
    cuadros, espadas, adelante, giro = [copia(cuerpo)], [(guardia[0], filo)], [0.0], [0.0]
    actual = guardia
    for n, claves in tramos:
        puntos = [actual] + [guardia if c is None else resolver(rig, cuerpo, c) for c in claves]
        partes = len(puntos) - 1
        for i in range(1, n + 1):
            s = L["sstep"](i / n) * partes
            k = min(int(s), partes - 1)
            u = s - k
            a, b = puntos[k], puntos[k + 1]
            filo = giro_de_hoja(a[1].slerp(b[1], u), filo)
            cuadros.append(copia(cuerpo))
            espadas.append((a[0].lerp(b[0], u), filo))
            adelante.append(math.radians(a[2] + (b[2] - a[2]) * u))
            giro.append(math.radians(a[3] + (b[3] - a[3]) * u))
        actual = puntos[-1]
    inclinar(rig, cuadros, espadas, giro, "Z", TORSO_GIRO)
    inclinar(rig, cuadros, espadas, adelante, "X")
    return cuadros, espadas


def con_espada(rig, cuadros, agarre, espadas, con_claviculas=True):
    """Pone las dos manos en el mango en cada cuadro; devuelve las espadas y lo peor que no alcanzó un brazo."""
    salida, peor = [], 0.0
    CODO_ANTERIOR.clear()
    antes = [copia(cuadros[0]), copia(cuadros[-1])]
    for cuadro, espada in zip(cuadros, espadas):
        lograda, falta = agarrar(cuadro, rig, agarre, espada, con_claviculas)
        salida.append(lograda)
        peor = max(peor, falta)
    camino_de_codos(rig, cuadros, antes, con_claviculas)
    return salida, round(peor, 3)


def respiracion(rig, cuerpo):
    """Una vuelta de `VUELTA` cuadros: el pecho se abre `RESPIRA` grados y vuelve."""
    cuadros = [copia(cuerpo) for _ in range(VUELTA + 1)]
    angulos = [math.radians(RESPIRA) * 0.5 * (1.0 - math.cos(2.0 * math.pi * i / VUELTA)) for i in range(VUELTA + 1)]
    inclinar(rig, cuadros, None, angulos, "X")
    return cuadros


def escribir_por_fases(rig, clip, fases):
    """Un clip hecho de fases seguidas, `[(marca, cuadros), ...]`: cada una empieza en el último cuadro de la anterior
    y deja un marcador ahí. glTF no lleva marcadores; el exportador los pasa a `<personaje>_markers.json`. Devuelve
    los segundos de cada fase."""
    cuadros, marcas = [], {}
    for marca, parte in fases:
        marcas[marca] = max(0, len(cuadros) - 1)
        cuadros += parte[1:] if cuadros else parte
    U["escribir"](rig, clip, cuadros)
    marcadores = bpy.data.actions[clip].pose_markers
    for viejo in list(marcadores):
        marcadores.remove(viejo)
    for marca, cuadro in marcas.items():
        marcadores.new(marca).frame = cuadro
    return {marca: round((len(parte) - 1) / FPS, 3) for marca, parte in fases}


def armar():
    escena = bpy.context.scene
    escena.render.fps, escena.render.fps_base = FPS, 1.0
    rig = L["Rig"](bpy.data.objects[L["RIG_NAME"]])
    agarre = agarre_nuestro(rig)
    espada_malla(rig, agarre)
    cuerpo = guardia_quieta(rig)
    _, pedida = recorrido(rig, cuerpo, [])
    espada_guardia, _ = agarrar(copia(cuerpo), rig, agarre, pedida[0])
    guardia = respiracion(rig, cuerpo)
    vuelta, falta = con_vida(rig, copia(cuerpo), espada_guardia, guardia, agarre, 1.0)
    U["escribir"](rig, nombre_clip("guard", ciclo=True), vuelta)
    informe = dict(guardia_falta_m=falta)
    extremos = {}
    for direccion, (claves, (listo, golpe, vuelta_cuadros)) in GOLPES.items():
        alzar, golpear = claves
        cuadros, espadas = recorrido(rig, cuerpo, [(listo, alzar), (golpe, golpear), (vuelta_cuadros, [None])])
        espadas, informe[direccion + "_falta_m"] = con_espada(rig, cuadros, agarre, espadas)
        alzada, fin = listo, listo + golpe
        en_mano = [espada_de(rig, c, agarre) for c in cuadros]
        extremos[direccion] = (copia(cuadros[fin]), en_mano[fin], copia(cuadros[alzada]), en_mano[alzada], alzada)
        informe[direccion] = escribir_por_fases(rig, nombre_ataque(direccion), [
            ("windup", cuadros[:alzada + 1]), ("release", cuadros[alzada:fin + 1]), ("recover", cuadros[fin:])])
        informe[direccion + "_vida_falta_m"] = sostener(rig, direccion, cuadros[alzada], en_mano[alzada], guardia,
                                                        agarre)
        informe[direccion + "_rebote"] = rebote(rig, direccion, cuadros, espadas, alzada, fin, cuerpo,
                                                espada_guardia, agarre)
    informe["bloqueos_falta_m"] = bloqueos(rig, cuerpo, guardia, espada_guardia, agarre)
    informe["posturas"] = posturas(rig, cuerpo, guardia, agarre)
    informe["tajos"], de_cuerpo_entero = tajos(rig, cuerpo, guardia, espada_guardia, agarre)
    extremos.update(de_cuerpo_entero)
    hechas = {(desde, OTRO[desde]) for desde in de_cuerpo_entero}
    cadenas = transiciones(rig, extremos, agarre, hechas)
    informe["transiciones_peor_falta_m"] = max(cadenas.items(), key=lambda par: par[1])
    return informe


PARTES = ("espada_2h_nombres.py", "espada_2h_brazos.py", "espada_2h_defensa.py", "espada_2h_cadena.py",
          "espada_2h_postura.py", "espada_2h_tajo.py")
for parte in PARTES:
    with open(os.path.join(aqui, parte), encoding="utf-8") as fh:
        exec(compile(fh.read(), os.path.join(aqui, parte), "exec"), globals())

if globals().get("ESPADA_AUTORUN", True):
    ESPADA_REPORT = armar()
    for clave, valor in ESPADA_REPORT.items():
        print("2H", clave, valor)
