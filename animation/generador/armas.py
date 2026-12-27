"""Lo común al arco y a la espada con escudo: agarres nuestros, mallas colgadas de la mano y golpes hechos con poses
clave nuestras para todo el cuerpo.

Se ejecuta dentro de `escudo.py` y `arco.py`. Todo lo que sale de aquí es CC0, como la espada a dos manos. De las referencias (Kevin Iglesias,
la UAL) sólo se miden unos pocos números por pose clave, como quien mira un video: giro de la cadera y del pecho,
inclinación, dónde van los pies y las manos, alto de la cadera, cuánto se dobla el codo. Están anotados donde se usan,
escalados al goblin (`ESCALA`: su cadera está a 0,65 m; la de la referencia, a 0,98 m).

Un estilo (una arma) tiene su postura de guardia: `postura` (lo que cambia la ficha de piernas del `idle` del taller:
giro de la cadera `yaw`, `hips_z`, pies `L_f`/`R_f` adelante, `L_x`/`R_x` afuera, `*_toe_in`), `adelante` (grados
que se dobla el torso), `giro` (grados que se tuerce el pecho sobre la cadera; positivo lleva el hombro izquierdo
atrás), `rodillas` (qué rodilla sigue al giro de la cadera, ver `cuadro_de`) y `guardia` (la pose de cada mano).

La pose de una mano: (dónde va la muñeca desde su hombro, en largos de brazo; hacia dónde apunta el eje Y del arma;
hacia dónde mira su eje Z), en los ejes del personaje (x+ a la izquierda del goblin, y+ atrás, z+ arriba). Medida así,
el codo se dobla como en la referencia aunque el goblin tenga otras proporciones (21-dic: medida desde el pecho y
escalada por la cadera, el codo quedaba plegado a 120° y la muñeca se torcía). La cara puede quedar libre (None): la
elige la muñeca recta. Cada agarre dice cuánto sigue esa mano al giro del pecho desde la guardia (`sigue`, de 0 a 1):
el escudo va con el pecho (en la referencia cae a 1 cm de donde lo pone ese giro), el puño del arco apunta quieto.

Una clave es (fase, segundos hasta ella, cuerpo, manos). `cuerpo` puede traer `pies` (lo que cambia la ficha desde la
postura de guardia), `adelante` y `giro`; lo que no trae vuelve a la guardia. En `manos`, una mano que la clave no
nombra se queda donde estaba y None la devuelve a la guardia. Un pie que cambia de lugar da un paso (`ficha_entre`).
El clip deja un marcador donde empieza cada fase.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

aqui = os.path.normpath(os.path.join(os.path.dirname(bpy.data.filepath), "..", "..", "generador"))
E = {"ESPADA_AUTORUN": False}
with open(os.path.join(aqui, "espada_2h.py"), encoding="utf-8") as fh:
    exec(compile(fh.read(), os.path.join(aqui, "espada_2h.py"), "exec"), E)
L = E["L"]
FPS = L["FPS"]
Y = Vector((0.0, 1.0, 0.0))
ESCALA = 0.66
PASO_ALTO = 0.05
PASO_DESDE = 0.03
VUELTAS_CLAVICULA = 3
PIES_TRAMO = {"L_": (0.0, 0.6), "R_": (0.4, 1.0)}
REPARTO = 0.5
ENTRE_ARMA_Y_BRAZO = (45.0, 125.0)
RUEDA_PASO = 10
RUEDA_CORTA = 40
DOBLA_MAX = 70.0
PESO_DOBLA = 100.0
PESO_SEGUIR_MANO = 4.0
SALTO = math.radians(40.0)     # un brazo que gira más que esto en un cuadro salta (`sin_saltos`)
MANO_ANTERIOR = {}

# agarres en los ejes del hueso de la mano. En las dos manos el eje Z del hueso es el pulgar; en la izquierda el X es
# la palma, en la derecha el dorso (medido en el reposo del goblin v14, 21-dic)
EMPUNADURA = E["AGARRE_DERECHA"]
ARCO_EN_MANO = Matrix(((1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (0.0, 1.0, 0.0)))
PUNO_CENTRAL = Matrix(((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)))
MANO_SOLA = Matrix.Identity(3)


def agarre(rig, lado, giro, sigue=0.0, atras=0.0, rueda=False, simetrica=False):
    """Cómo va un arma en la mano: su giro en los ejes del hueso y su origen en el puño, `atras` metros hacia la
    muñeca (la espada a dos manos usa `MANO_ADELANTE`: los nudillos delante del mango). Con `rueda`, la mano gira
    sobre su largo lo que haga falta para no torcer la muñeca (la mano de la cuerda). Un arma `simetrica` (la espada)
    puede girar entera sobre su eje para que la muñeca se tuerza menos; las otras (el arco con la cuerda hacia el
    arquero, el escudo mirando afuera) sólo `RUEDA_CORTA` grados a cada lado."""
    return dict(lado=lado, origen=E["puno"](rig, lado) - Vector((0.0, atras, 0.0)), giro=giro, sigue=sigue,
                rueda=rueda, vuelta=180 if simetrica else RUEDA_CORTA)


def mano_en_mundo(cuadro, rig, lado):
    return cuadro["D"][lado + "Hand"] @ rig.R[lado + "Hand"]


def arma_en(rig, cuadro, agarre_):
    """Dónde está el arma en un cuadro (origen, giro), en el espacio del personaje."""
    pos = E["fk"](cuadro["D"], rig, cuadro["pos"]["Hips"])
    mano = mano_en_mundo(cuadro, rig, agarre_["lado"])
    return pos[agarre_["lado"] + "Hand"] + mano @ agarre_["origen"], mano @ agarre_["giro"]


def punta(rig, cuadro, agarre_, largo):
    origen, giro = arma_en(rig, cuadro, agarre_)
    return origen + giro @ Y * largo


def orientado(y, z):
    """El giro con el eje Y hacia `y` y el Z lo más cerca de `z`."""
    y = Vector(y).normalized()
    z = Vector(z) - y * Vector(z).dot(y)
    z.normalize()
    return Matrix((y.cross(z), y, z)).transposed()


def caja(v, caras, x0, x1, y0, y1, z0, z1):
    n = len(v)
    for y in (y0, y1):
        v.extend(((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)))
    caras.extend([(n, n + 1, n + 2, n + 3), (n + 4, n + 7, n + 6, n + 5), (n, n + 4, n + 5, n + 1),
                  (n + 1, n + 5, n + 6, n + 2), (n + 2, n + 6, n + 7, n + 3), (n + 3, n + 7, n + 4, n)])


def colgar(rig, nombre, v, caras, color, agarre_, filo=None, arma=None):
    """Una malla hija del hueso de la mano de `agarre_`, con su origen en el puño y girada como el agarre. Con `filo`
    (desde, hasta, a lo largo de +Y), el exportador la sigue cuadro a cuadro en los clips de `arma`, como la espada a
    dos manos."""
    vieja = bpy.data.objects.get(nombre)
    if vieja:
        bpy.data.objects.remove(vieja, do_unlink=True)
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata(v, [], caras)
    malla.update()
    material = bpy.data.materials.get(nombre) or bpy.data.materials.new(nombre)
    material.diffuse_color = color
    malla.materials.append(material)
    ob = bpy.data.objects.new(nombre, malla)
    if filo:
        ob["filo_desde_y"], ob["filo_hasta_y"] = filo
        ob["filo_clips"] = E["nombre_clip"]("*", arma=arma)
    bpy.context.scene.collection.objects.link(ob)
    hueso = agarre_["lado"] + "Hand"
    ob.parent, ob.parent_type, ob.parent_bone = rig.ob, "BONE", hueso
    cola = Matrix.Translation(Vector((0.0, rig.ob.data.bones[hueso].length, 0.0)))
    ob.matrix_parent_inverse = Matrix.Identity(4)
    ob.matrix_basis = cola.inverted() @ Matrix.Translation(agarre_["origen"]) @ agarre_["giro"].to_4x4()
    return ob


def resolver(pose):
    """(corrido, giro del arma). Sin cara (`z` None), el giro queda libre alrededor del eje del arma: `posar` lo elige
    con la muñeca recta (`con_muneca_recta`) y aquí sólo va el eje."""
    corrido, y, z = pose
    return Vector(corrido), orientado(y, z) if z is not None else Vector(y).normalized()


def con_muneca_recta(eje, antebrazo, agarre_):
    """El giro de la mano con el arma apuntando a `eje` y los dedos lo más alineados que se pueda con `antebrazo`
    (21-dic: con la cara de la hoja pedida a mano la muñeca llegaba a torcerse 140°). Con el puño cerrado el arma
    cruza la mano: entre ella y el antebrazo quedan de `ENTRE_ARMA_Y_BRAZO` grados; si se pide más cerca o más lejos,
    el arma se acerca a lo más que dobla una muñeca."""
    a, b = agarre_["giro"].col[1], Vector((0.0, 1.0, 0.0))
    eje = al_alcance_de_la_muneca(eje, antebrazo)
    dedos = antebrazo - eje * antebrazo.dot(eje)
    if dedos.length < 1e-6:
        dedos = eje.orthogonal()
    dedos.normalize()
    local = Matrix((a, b, a.cross(b))).transposed()
    mundo = Matrix((eje, dedos, eje.cross(dedos))).transposed()
    return mundo @ local.transposed()


def menos_torcida(D, rig, lado, mano, antebrazo, agarre_):
    """De las manos que llevan el arma por su eje (girando sobre él de a `RUEDA_PASO` grados), la que menos tuerce la
    muñeca con el antebrazo que tiene ahora, sin doblarla más de `DOBLA_MAX`. Con los dedos sólo alineados, en el
    revés y la estocada la torsión llegaba a 75° y cambiaba de signo de un cuadro al otro (21-dic). También prefiere
    la mano parecida a la del cuadro anterior (`MANO_ANTERIOR`), así no salta de un lado al otro a mitad de golpe."""
    eje = (mano @ agarre_["giro"]).col[1]
    prueba = dict(D)
    anterior = MANO_ANTERIOR.get(lado)

    def costo(candidata):
        prueba[lado + "Hand"] = candidata @ rig.R[lado + "Hand"].transposed()
        torsion = E["torsion"](prueba, rig, lado + "LowerArm", lado + "Hand")
        dobla = antebrazo.angle(candidata.col[1], 0.0)
        salto = (anterior.transposed() @ candidata).to_quaternion().angle if anterior is not None else 0.0
        return (torsion ** 2 + dobla ** 2 + PESO_SEGUIR_MANO * salto ** 2
                + (PESO_DOBLA if dobla > math.radians(DOBLA_MAX) else 0.0))

    pasos = range(-agarre_["vuelta"] // RUEDA_PASO, agarre_["vuelta"] // RUEDA_PASO + 1)
    candidatas = [Matrix.Rotation(math.radians(paso * RUEDA_PASO), 3, eje) @ mano for paso in pasos]
    return min(candidatas, key=costo)


def al_alcance_de_la_muneca(eje, antebrazo):
    """`eje` girado en su plano con el antebrazo hasta quedar dentro de `ENTRE_ARMA_Y_BRAZO`."""
    angulo = math.degrees(eje.angle(antebrazo, 0.0))
    desde, hasta = ENTRE_ARMA_Y_BRAZO
    quiere = min(hasta, max(desde, angulo))
    normal = antebrazo.cross(eje)
    if abs(quiere - angulo) < 1e-3 or normal.length < 1e-6:
        return eje
    return Matrix.Rotation(math.radians(quiere - angulo), 3, normal.normalized()) @ eje


def sin_torsion(D, rig, lado, mano):
    """La mano pedida, girada sobre su largo hasta que no le quede torsión respecto del antebrazo que tiene ahora."""
    prueba = dict(D)
    prueba[lado + "Hand"] = mano @ rig.R[lado + "Hand"].transposed()
    return mano @ Matrix.Rotation(-E["torsion"](prueba, rig, lado + "LowerArm", lado + "Hand"), 3, "Y")


def en_mano(rig, D, pos, lado, giro, a, vuelta):
    """El giro de la mano para llevar el arma: el pedido, el elegido con la muñeca recta (giro libre) o, para la mano
    sin arma (`MANO_SOLA`), el pedido sin torsión en la muñeca."""
    if isinstance(giro, Vector):
        antebrazo = (pos[lado + "Hand"] - pos[lado + "LowerArm"]).normalized()
        return menos_torcida(D, rig, lado, con_muneca_recta(vuelta @ giro, antebrazo, a), antebrazo, a)
    mano = vuelta @ giro @ a["giro"].transposed()
    return sin_torsion(D, rig, lado, mano) if a["rueda"] else mano


def ficha(rig, estilo, pies):
    """La ficha de piernas del `idle` del taller con la postura del estilo y los cambios `pies`."""
    sp = dict(L["idle"](0.0, rig), L_knee_in=0.0, R_knee_in=0.0)
    for cambios in (estilo["postura"], pies):
        for k, v in cambios.items():
            sp[k] += v
    return sp


def estado(rig, estilo, cuerpo):
    """(ficha, adelante, giro) de una clave; lo que no trae es como en la guardia."""
    return (ficha(rig, estilo, cuerpo.get("pies", {})), cuerpo.get("adelante", estilo["adelante"]),
            cuerpo.get("giro", estilo["giro"]))


def pecho_girado(estilo, sp, giro):
    """Cuántos grados giró el pecho desde la guardia, con la cadera."""
    return sp["yaw"] + giro - estilo["postura"].get("yaw", 0.0) - estilo["giro"]


def largo_brazo(rig, lado):
    return sum((rig.H[lado + b] - rig.H[lado + a]).length for a, b in (("UpperArm", "LowerArm"), ("LowerArm", "Hand")))


def posar(rig, cuadro, girado, manos, agarres):
    """Pone cada mano donde dicen `manos` ({lado: (muñeca desde el hombro en largos de brazo, giro del arma)}); la
    que sigue al pecho gira con él `girado` grados por su `sigue`. Las clavículas suben con los brazos
    (`subir_claviculas`)."""
    D = cuadro["D"]
    quietas = {lado: D[lado + "Shoulder"].copy() for lado in manos}
    for _ in range(VUELTAS_CLAVICULA):
        E["subir_claviculas"](D, rig, quietas)
        for lado, (desde_hombro, giro) in manos.items():
            a = agarres[lado]
            vuelta = Matrix.Rotation(math.radians(girado) * a["sigue"], 3, "Z")
            pos = E["fk"](D, rig, cuadro["pos"]["Hips"])
            mano = en_mano(rig, D, pos, lado, giro, a, vuelta)
            muneca = pos[lado + "UpperArm"] + vuelta @ desde_hombro * largo_brazo(rig, lado)
            E["brazo_a"](D, pos, rig, lado, muneca, mano)
    for lado in manos:
        MANO_ANTERIOR[lado] = D[lado + "Hand"] @ rig.R[lado + "Hand"]
        repartir_torsion(D, rig, lado)
    return cuadro


def olvidar():
    """Cada clip empieza sin memoria de codos ni manos."""
    E["CODO_ANTERIOR"].clear()
    MANO_ANTERIOR.clear()


def repartir_torsion(D, rig, lado):
    """Pasa la mitad de la torsión de la muñeca al antebrazo, girándolo sobre su largo: la mano y la muñeca quedan
    donde estaban. El rig no tiene huesos de giro del antebrazo; así se tuerce la mitad en cada punta, como lo
    reparte el antebrazo de verdad."""
    antebrazo = (D[lado + "LowerArm"] @ rig.R[lado + "LowerArm"]).col[1]
    mitad = E["torsion"](D, rig, lado + "LowerArm", lado + "Hand") * REPARTO
    D[lado + "LowerArm"] = Matrix.Rotation(mitad, 3, antebrazo) @ D[lado + "LowerArm"]


def por_la_esfera(a, b, s):
    """Entre dos lugares de la muñeca (desde el hombro): la dirección gira y el largo cambia parejo, así el codo no
    se pliega a mitad de camino como cuando la mano corta en línea recta (21-dic: llegaba a 130°)."""
    if a.length < 1e-6 or b.length < 1e-6:
        return a.lerp(b, s)
    return a.normalized().slerp(b.normalized(), s) * (a.length + (b.length - a.length) * s)


def cuerpo_en(rig, estilo, sp, adelante, giro):
    return E["torso"](rig, E["cuadro_de"](rig, sp, estilo["rodillas"]), adelante, giro)


def en_guardia(rig, estilo, agarres, cuerpo=None, manos=None):
    """Un ciclo quieto (la cadera sube y baja apenas, `pies_quietos`) con el cuerpo de una clave (la guardia si no se
    da) y las manos en `manos` (las de la guardia si no se dan)."""
    olvidar()
    sp, adelante, giro = estado(rig, estilo, cuerpo or {})
    girado = pecho_girado(estilo, sp, giro)
    puestas = {lado: resolver(pose) for lado, pose in (manos or estilo["guardia"]).items()}
    return [posar(rig, E["torso"](rig, base, adelante, giro), girado, puestas, agarres)
            for base in E["pies_quietos"](rig, sp, estilo["rodillas"])]


def donde_estan(rig, estilo, agarres):
    """Cada mano en la guardia: las que la guardia nombra, en su pose; las demás, donde las deja el cuerpo."""
    sp, adelante, giro = estado(rig, estilo, {})
    cuerpo = cuerpo_en(rig, estilo, sp, adelante, giro)
    pos = E["fk"](cuerpo["D"], rig, cuerpo["pos"]["Hips"])
    manos = {}
    for lado, a in agarres.items():
        if lado in estilo["guardia"]:
            manos[lado] = resolver(estilo["guardia"][lado])
        else:
            manos[lado] = ((pos[lado + "Hand"] - pos[lado + "UpperArm"]) / largo_brazo(rig, lado),
                           arma_en(rig, cuerpo, a)[1])
    return manos


def ficha_entre(desde, hacia, u):
    """La ficha a `u` (0 a 1) del tramo. Cada pie se mueve en su parte del tramo (`PIES_TRAMO`: el izquierdo primero,
    como en el cambio de pie de la espada a dos manos) y se levanta `PASO_ALTO` si cambia de lugar; el resto va
    parejo."""
    sp = {}
    for k, v in desde.items():
        tramo = PIES_TRAMO.get(k[:2], (0.0, 1.0))
        sp[k] = v + (hacia[k] - v) * L["sstep"](E["tramo"](u, tramo))
    for lado in "LR":
        if sum(abs(hacia[lado + k] - desde[lado + k]) for k in ("_f", "_x")) > PASO_DESDE:
            sp[lado + "_z"] += PASO_ALTO * math.sin(math.pi * E["tramo"](u, PIES_TRAMO[lado + "_"]))
    return sp


def por_claves(rig, estilo, agarres, claves):
    """Las fases de un golpe: desde la guardia, de clave en clave, con el ritmo suave del taller en cada tramo. Las
    piernas, el torso y las manos van juntos; la mano va en línea y el arma gira. Devuelve [(fase, cuadros)] para
    `escribir_por_fases`."""
    olvidar()
    en_guardia_ = donde_estan(rig, estilo, agarres)
    desde = estado(rig, estilo, {}) + (dict(en_guardia_),)
    fases_, actual = [], None

    def cuadro(sp, adelante, giro, manos):
        return posar(rig, cuerpo_en(rig, estilo, sp, adelante, giro), pecho_girado(estilo, sp, giro), manos, agarres)

    for fase, segundos, cuerpo, cambios in claves:
        manos = dict(desde[3])
        manos.update({lado: en_guardia_[lado] if pose is None else resolver(pose) for lado, pose in cambios.items()})
        hacia = estado(rig, estilo, cuerpo) + (manos,)
        if fase != actual:
            fases_.append((fase, [cuadro(*desde)]))
            actual = fase
        n = max(1, round(segundos * FPS))
        for i in range(1, n + 1):
            s = L["sstep"](i / n)
            sp = ficha_entre(desde[0], hacia[0], i / n)
            puestas = {lado: (por_la_esfera(desde[3][lado][0], manos[lado][0], s),
                              giro_entre(desde[3][lado][1], manos[lado][1], s)) for lado in manos}
            fases_[-1][1].append(cuadro(sp, desde[1] + (hacia[1] - desde[1]) * s, desde[2] + (hacia[2] - desde[2]) * s,
                                        puestas))
        desde = hacia
    sin_saltos(rig, fases_)
    return fases_


def sin_saltos(rig, fases_):
    """Si un brazo salta en algún cuadro, su codo se decide mirando el golpe entero (`camino_de_codos`). El que no salta
    no se toca: las esperas en ciclo empalman con él."""
    cuadros = [c for k, (_, parte) in enumerate(fases_) for c in (parte[1:] if k else parte)]
    for lado in ("Right", "Left"):
        giros = [(c["D"][lado + "UpperArm"]).to_quaternion() for c in cuadros]
        if max(abs(math.remainder(a.rotation_difference(b).angle, 2.0 * math.pi)) for a, b in zip(giros, giros[1:])) < SALTO:
            continue
        antes = [E["copia"](cuadros[0]), E["copia"](cuadros[-1])]
        E["camino_de_codos"](rig, cuadros, antes, False, (lado,))
        for c in cuadros[1:-1]:
            repartir_torsion(c["D"], rig, lado)
    for (_, previa), (_, parte) in zip(fases_, fases_[1:]):
        parte[0]["D"] = {b: m.copy() for b, m in previa[-1]["D"].items()}


def giro_entre(a, b, s):
    """Entre dos giros de arma: un eje libre va en línea y se normaliza; un giro entero, por el camino corto. Si
    uno de los dos es libre, el camino también: del giro entero sólo cuenta su eje."""
    if isinstance(a, Vector) or isinstance(b, Vector):
        return eje_de(a).lerp(eje_de(b), s).normalized()
    return a.to_quaternion().slerp(b.to_quaternion(), s).to_matrix()


def eje_de(giro):
    return giro if isinstance(giro, Vector) else giro.col[1].copy()


def rapidez_maxima(rig, fases_, agarre_, largo):
    """La rapidez más alta de la punta del arma en todo el golpe, en m/s."""
    cuadros = [c for _, parte in fases_ for c in parte]
    puntos = [punta(rig, c, agarre_, largo) for c in cuadros]
    return round(max((puntos[i + 1] - puntos[i]).length * FPS for i in range(len(puntos) - 1)), 2)
