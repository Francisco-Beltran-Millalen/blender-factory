"""Guardia viva de la espada a dos manos: posturas para un panel de mezcla y los pies que las sostienen. Se ejecuta
dentro de `espada_2h.py` (comparte `recorrido`, `con_espada`, `con_vida`, `copia`...) y `armar` llama a `posturas`.

Mover la espada suave con el mouse (clic derecho sostenido), desde una posición neutral con la
espada a la derecha y el pie izquierdo adelante, hacia la izquierda (con el pie derecho adelante), arriba de la
cabeza y abajo preparando la estocada. Diseño: una cruz con la neutral al centro, poses nuevas con pies, y un paso
corto al cruzar la mitad hacia la izquierda en vez de mezclar los pies (mezclados patinan). Todos los números de aquí
son nuestros.

- `2h-stance-<lugar>-loop`: el cuerpo de la guardia con la espada en una clave de `POSTURAS` (mismo formato que
  `GOLPES`), respirando como la guardia. La cadera es la del reposo en todas, así el visor sabe hacia dónde apunta el
  torso aunque las piernas giren la cadera. Para que el brazo izquierdo no entre en la malla, la cadera y
  los hombros giran con los pies (hombro izquierdo adelante con el pie izquierdo adelante, al revés en `left`). El
  torso gira debajo de la espada, que se queda donde la pone la clave: girando juntos, el brazo seguía igual de lejos.
  Los codos y hombros van abiertos, y en «derecha» el hombro y el codo izquierdos delante del
  cuerpo. Los codos sólo giran alrededor de la línea hombro-muñeca, así que eso lo decide dónde queda el mango:
  `acomodar` lo lleva a no más de `COMODO` del largo de cada brazo y `FRENTE_M` delante del pecho, las clavículas se
  adelantan `HOMBROS_ADELANTE`, y `afinar` prueba el mango corrido y la hoja rodada hasta dejar menos muñeca doblada y
  brazo dentro del torso (`molestia`). El juego y el visor sólo toman de la columna para arriba. Las cuatro
  esquinas (`ESQUINAS`) son la clave a mitad de camino entre sus dos vecinas, con las manos puestas en el mango: sin
  ellas, mezclar «izquierda» con «arriba» dejaba la mano izquierda 30 cm fuera del mango.
- `2h-feet-left-loop` / `2h-feet-right-loop`: las piernas con el pie izquierdo (o el derecho) `ADELANTE_M` adelante y
  el otro `ATRAS_M` atrás, la cadera girada `CADERA_GIRO` grados hacia el pie de atrás, las rodillas un poco dobladas
  (`BAJAR_M`) y el pie de atrás abierto `PIE_AFUERA` grados.
- `2h-feet-left-to-right` / `2h-feet-right-to-left`: el cambio de pie en el sitio en `PASO_CUADROS` cuadros: el pie
  de adelante vuelve atrás y, un poco después, el de atrás pasa adelante, cada uno levantándose `ALTO_M`.
"""
import itertools
import math

from mathutils import Matrix, Vector

RODAR_MAX = 40
RODAR_PASO = 10
CORRER_M = 0.04
PESO_LEJOS = 20.0
PESO_FALTA = 100.0
HOMBROS_ADELANTE = 20.0
COMODO = 0.92
FRENTE_M = 0.38
ACOMODAR_VUELTAS = 60
ADELANTE_M = 0.20
ATRAS_M = 0.20
ANCHO_M = 0.03
CADERA_GIRO = -40.0
BAJAR_M = 0.09
RODILLA_CADERA = 0.75
PIE_AFUERA = 30.0
PASO_CUADROS = 18
ALTO_M = 0.06
HUNDE_M = 0.015
PIE_PRIMERO = (0.0, 0.6)
PIE_SEGUNDO = (0.3, 0.9)
POSTURAS = {
    "center": ("Chest", (-0.13, -0.40, -0.12), (-0.20, -0.35, 0.91), 3.0, -25.0),
    "right": ("Chest", (-0.26, -0.06, -0.02), (-0.45, 0.30, 0.84), -2.0, -40.0),
    "left": ("Chest", (0.12, -0.26, -0.12), (0.25, -0.35, 0.90), 3.0, 50.0),
    "up": ("Head", (-0.10, -0.04, 0.16), (0.15, 0.30, 0.94), -6.0, -20.0),
    "down": ("Chest", (-0.16, 0.02, -0.22), (0.05, -0.97, 0.20), -5.0, -40.0),
}


HUESOS_PECHO = ["Chest"] + [b.name for b in bpy.data.objects[L["RIG_NAME"]].data.bones["Chest"].children_recursive]
ESQUINAS = {"up-left": ("up", "left"), "up-right": ("up", "right"), "down-left": ("down", "left"),
            "down-right": ("down", "right")}


def esquina(rig, cuerpo, a, b):
    """La clave a mitad de camino entre dos posturas vecinas, medida desde el pecho de la guardia."""
    pa, ha, la, ga = resolver(rig, cuerpo, POSTURAS[a])
    pb, hb, lb, gb = resolver(rig, cuerpo, POSTURAS[b])
    pecho = fk(cuerpo["D"], rig, cuerpo["pos"]["Hips"])["Chest"]
    return "Chest", tuple(pa.lerp(pb, 0.5) - pecho), tuple(ha.slerp(hb, 0.5)), (la + lb) / 2.0, (ga + gb) / 2.0


def pies_izquierdo(rig):
    sp = L["idle"](0.0, rig)
    sp["yaw"] = CADERA_GIRO
    sp["hips_z"] -= BAJAR_M
    sp["L_f"], sp["R_f"] = ADELANTE_M, -ATRAS_M
    sp["L_x"] += ANCHO_M
    sp["R_x"] += ANCHO_M
    sp["R_toe_in"] = -PIE_AFUERA
    return sp


ATRAS_DERECHA = {"R": 1.0}
ATRAS_IZQUIERDA = {"L": 1.0}
SIGNO_RODILLA = {"R": 1.0, "L": -1.0}


def cuadro_de(rig, sp, rodillas=ATRAS_DERECHA):
    """La rodilla de atrás (la derecha con el pie izquierdo adelante) apunta hacia donde apunta el ombligo, un poco
    menos (`RODILLA_CADERA`): al frente del mundo, con la cadera girada, se cerraba hacia adentro y la malla se torcía.
    La de adelante sigue al frente. Con los pies en espejo la de atrás es la
    izquierda y el giro va al revés; `rodillas` dice cuánto sigue cada una (en el cambio de pie pasan de una a otra)."""
    sp = dict(sp, **{lado + "_knee_in": RODILLA_CADERA * sp["yaw"] * SIGNO_RODILLA[lado] * peso
                     for lado, peso in rodillas.items()})
    D, pos, _ = L["solve"](sp, rig)
    return dict(D=D, pos={"Hips": pos["Hips"]})


def pies_quietos(rig, sp, rodillas=ATRAS_DERECHA):
    cuadros = []
    for i in range(VUELTA + 1):
        vuelta = dict(sp)
        vuelta["hips_z"] -= 0.004 * 0.5 * (1.0 - math.cos(2.0 * math.pi * i / VUELTA))
        cuadros.append(cuadro_de(rig, vuelta, rodillas))
    return cuadros


def tramo(u, desde_hasta):
    desde, hasta = desde_hasta
    return min(1.0, max(0.0, (u - desde) / (hasta - desde)))


def cambio_de_pie(desde, hacia, adelante, atras):
    """Las fichas del cambio: el pie `adelante` vuelve primero, el de `atras` pasa después; el resto va parejo."""
    specs = []
    for i in range(PASO_CUADROS + 1):
        u = i / PASO_CUADROS
        pesos = {adelante: tramo(u, PIE_PRIMERO), atras: tramo(u, PIE_SEGUNDO)}
        sp = {}
        for k in desde:
            w = L["sstep"](pesos.get(k[0], u))
            sp[k] = desde[k] + (hacia[k] - desde[k]) * w
        for lado, w in pesos.items():
            sp[lado + "_z"] += ALTO_M * math.sin(math.pi * w)
        sp["hips_z"] -= HUNDE_M * math.sin(math.pi * u)
        specs.append(sp)
    return specs


def acomodar(rig, cuadro, agarre, espada):
    """El mango más cerca del pedido donde las dos muñecas quedan a no más de `COMODO` del largo del brazo (codos
    doblados) y su medio al menos `FRENTE_M` delante del pecho."""
    arriba, giro = espada
    D = cuadro["D"]
    pos = fk(D, rig, cuadro["pos"]["Hips"])
    manos = {"Right": (Vector(), giro @ agarre["R"].transposed() @ agarre["puno_R"]),
             "Left": (-(giro @ Y) * agarre["separacion"], giro @ agarre["L"].transposed() @ agarre["puno_L"])}
    largo = {lado: (rig.H[lado + "LowerArm"] - rig.H[lado + "UpperArm"]).length
             + (rig.H[lado + "Hand"] - rig.H[lado + "LowerArm"]).length for lado in manos}
    adelante = D["Chest"] @ Vector((0.0, -1.0, 0.0))
    for _ in range(ACOMODAR_VUELTAS):
        mover = Vector()
        for lado, (desde, puno_m) in manos.items():
            hacia = arriba + desde - puno_m - pos[lado + "UpperArm"]
            mover -= hacia.normalized() * max(0.0, hacia.length - COMODO * largo[lado])
        medio = arriba - (giro @ Y) * agarre["separacion"] * 0.5 - pos["Chest"]
        mover += adelante * max(0.0, FRENTE_M - medio.dot(adelante))
        if mover.length < 1e-4:
            break
        arriba = arriba + mover * 0.5
    return arriba, giro


def puntaje(rig, cuadro):
    """Lo que tiene de malo una postura ya agarrada: muñecas dobladas (radianes al cuadrado), y lo que molesta al
    cuerpo (`molestia` de `espada_2h.py`)."""
    D = cuadro["D"]
    pos = fk(D, rig, cuadro["pos"]["Hips"])
    total = 0.0
    for lado in ("Right", "Left"):
        hombro, codo, muneca = pos[lado + "UpperArm"], pos[lado + "LowerArm"], pos[lado + "Hand"]
        total += (muneca - codo).angle((D[lado + "Hand"] @ rig.R[lado + "Hand"]).col[1], 0.0) ** 2
        total += molestia(D, pos, hombro, codo, muneca, lado)
    return total


def afinar(rig, cuadro, agarre, espada):
    """Entre el mango corrido hasta `CORRER_M` en cada eje y la espada rodada sobre su hoja hasta `RODAR_MAX` grados,
    la postura con menos `puntaje`, contando también cuánto se aleja del pedido (`PESO_LEJOS` por metro al
    cuadrado)."""
    arriba, giro = espada
    hoja = giro @ Y
    pasos = (-CORRER_M, 0.0, CORRER_M)

    def costo(grados, corrido):
        probada = acomodar(rig, cuadro, agarre, (arriba + Vector(corrido),
                                                  Matrix.Rotation(math.radians(grados), 3, hoja) @ giro))
        prueba = copia(cuadro)
        CODO_ANTERIOR.clear()
        lograda, falta = agarrar(prueba, rig, agarre, probada)
        return puntaje(rig, prueba) + PESO_LEJOS * (lograda[0] - arriba).length_squared + PESO_FALTA * falta, lograda

    return min((costo(grados, corrido) for grados in range(-RODAR_MAX, RODAR_MAX + 1, RODAR_PASO)
                for corrido in itertools.product(pasos, repeat=3)), key=lambda r: r[0])[1]


def adelantar_hombros(D):
    """Las dos clavículas giran `HOMBROS_ADELANTE` grados hacia el frente alrededor del eje del pecho."""
    eje = D["Chest"] @ Vector((0.0, 0.0, 1.0))
    for lado, signo in (("Left", -1.0), ("Right", 1.0)):
        D[lado + "Shoulder"] = Matrix.Rotation(signo * math.radians(HOMBROS_ADELANTE), 3, eje) @ D[lado + "Shoulder"]


def torso(rig, cuerpo, adelante, giro):
    """El cuerpo de la guardia doblado `adelante` grados, con el torso girado `giro` grados y los hombros adelante."""
    cuadro = copia(cuerpo)
    inclinar(rig, [cuadro], None, [math.radians(adelante)], "X")
    inclinar(rig, [cuadro], None, [math.radians(giro)], "Z", TORSO_GIRO)
    adelantar_hombros(cuadro["D"])
    return cuadro


def colocar(rig, cuerpo, agarre, clave):
    """La espada queda donde la pone la clave sin girar, el torso gira debajo de ella `giro` grados, el mango se
    acomoda al alcance de los dos brazos doblados (`acomodar`) y se afina el mango y el giro de la hoja (`afinar`).
    Devuelve el cuerpo sin brazos puestos y la espada."""
    hueso, puno_desde, hoja, adelante, giro = clave
    _, espadas = recorrido(rig, cuerpo, [(1, [(hueso, puno_desde, hoja, adelante, 0.0)])])
    cuadro = torso(rig, cuerpo, adelante, giro)
    return cuadro, afinar(rig, cuadro, agarre, espadas[-1])


def postura(rig, cuerpo, guardia, agarre, clave):
    cuadro, espada = colocar(rig, cuerpo, agarre, clave)
    armas, falta = con_espada(rig, [cuadro], agarre, [espada])
    vuelta, falta_vida = con_vida(rig, copia(cuadro), armas[0], guardia, agarre)
    return vuelta, max(falta, falta_vida)


def con_pies(rig, arriba, pies):
    """Las piernas y la cadera de `pies` con el pecho, los brazos y la cabeza de `arriba` tal como están en el
    mundo; la columna queda a mitad de camino, como la reparte el visor."""
    junto = copia(pies)
    for hueso in HUESOS_PECHO:
        junto["D"][hueso] = arriba["D"][hueso].copy()
    if "quietas" in arriba:
        junto["quietas"] = {lado: m.copy() for lado, m in arriba["quietas"].items()}
    llevado = pies["D"]["Hips"] @ arriba["D"]["Hips"].transposed() @ arriba["D"]["Spine"]
    junto["D"]["Spine"] = llevado.to_quaternion().slerp(arriba["D"]["Spine"].to_quaternion(), 0.5).to_matrix()
    return junto


def posturas(rig, cuerpo, guardia, agarre):
    informe = {}
    claves = dict(POSTURAS)
    claves.update({lugar: esquina(rig, cuerpo, a, b) for lugar, (a, b) in ESQUINAS.items()})
    for lugar, clave in claves.items():
        vuelta, informe[lugar + "_falta_m"] = postura(rig, cuerpo, guardia, agarre, clave)
        U["escribir"](rig, "2h-stance-%s-loop" % lugar, vuelta)
    izquierdo = pies_izquierdo(rig)
    derecho = L["mirror_spec"](izquierdo)
    U["escribir"](rig, "2h-feet-left-loop", pies_quietos(rig, izquierdo))
    U["escribir"](rig, "2h-feet-right-loop", pies_quietos(rig, derecho, ATRAS_IZQUIERDA))
    cambio = cambio_de_pie(izquierdo, derecho, "L", "R")
    pasan = [L["sstep"](i / (len(cambio) - 1)) for i in range(len(cambio))]
    U["escribir"](rig, "2h-feet-left-to-right",
                  [cuadro_de(rig, sp, {"R": 1.0 - w, "L": w}) for sp, w in zip(cambio, pasan)])
    U["escribir"](rig, "2h-feet-right-to-left",
                  [cuadro_de(rig, L["mirror_spec"](sp), {"L": 1.0 - w, "R": w}) for sp, w in zip(cambio, pasan)])
    return informe


OTRO_PIE = {"R": "L", "L": "R"}


def espejar_cambios(cambios):
    """Los cambios a los pies con izquierda y derecha cambiadas; el pie que sube en el paso también."""
    espejo = L["mirror_spec"]({k: v for k, v in cambios.items() if k != "alza"})
    if "alza" in cambios:
        espejo["alza"] = {OTRO_PIE[lado]: paso for lado, paso in cambios["alza"].items()}
    return espejo


def espejar_tajo(tajo):
    """El tajo hacia el otro lado: la espada y los pies en espejo, con el mismo agarre."""
    def espejar(clave):
        nombre, espada, pies, n, ritmo, codo, traba = clave
        return nombre, espejar_clave(espada), espejar_cambios(pies), n, ritmo, codo, traba
    return dict({parte: [espejar(c) for c in tajo[parte]] for parte in ("alzar", "golpe", "frenado", "fin")},
                golpe_cuadros=tajo["golpe_cuadros"], subida=tajo["subida"])
