"""Bloqueos, rebote y espera con vida de la espada a dos manos. Se ejecuta dentro de `espada_2h.py` (comparte sus
funciones: `agarrar`, `con_espada`, `fundir`, `giro_de_hoja`...) y `armar` llama a estas funciones.

Esperas con vida, bloqueos y rebote de la espada al ser bloqueada. No hay referencias de bloqueos ni de rebote a dos manos: se inventan con poses clave. Todos los números de aquí son nuestros.

- bloqueo: de la guardia a la espada puesta en el lado que se defiende, en `BLOQUEO_SUBE` cuadros (los 6 ticks que
  el juego le da a levantar el bloqueo); se sostiene con vida y vuelve a la guardia en `BLOQUEO_BAJA`. Cada clip
  sale como `nombre_bloqueo(lado, fase)` (`espada_2h_nombres.py`), con el lado de quien se defiende (`left` defiende
  su izquierda, `thrust` es el bloqueo contra la estocada, con la punta hacia abajo). La espada
  tiene que quedar lo más lejos posible del cuerpo, con los codos un poco doblados; `alejar` busca, cerca de la pose
  de `BLOQUEOS`, el mango más lejos del pecho con los dos codos entre `CODO_MIN` y `CODO_BLOQUEO` (nuestros), y deja
  torcer el torso hacia el bloqueo: con el torso de la guardia, girado con el hombro izquierdo adelante, el brazo
  izquierdo quedaba encogido (50°) y el derecho estirado (173°) en el bloqueo de la estocada.
- rebote: `nombre_rebote(dir)`. Parte del cuadro del golpe con la punta más adelante (donde estaría el otro), la
  punta se devuelve `REBOTE_M` metros por su propio camino en `REBOTE_IDA` cuadros (sale rápido y frena) y desde ahí
  vuelve a la guardia. Dura los 20 ticks del aturdimiento de Bannerlord (STUN_PERIOD_BOUNCE, 0.338 s).
- espera con vida: la pose sostenida respira con la guardia (`respiracion`, la misma vuelta) agrandada
  `VIDA_AMPLITUD` veces; la espada sigue al pecho y las manos se vuelven a poner en el mango en cada cuadro. Respira
  sólo de la columna para arriba: la cadera queda quieta, porque las piernas de la pose sostenida no se doblan con
  ella y bajarla enterraba los pies.
"""
import math

from mathutils import Matrix, Vector

CODO_BLOQUEO = math.radians(155.0)
CODO_MIN = math.radians(110.0)
ALEJAR_MAX = 0.3
PASO_M = 0.03
CORRER = (-0.15, 0.0, 0.15)
TORCER = (-45.0, -30.0, -15.0, 0.0, 15.0, 30.0, 45.0)
BLOQUEO_SUBE = 6
BLOQUEO_BAJA = 12
REBOTE_CUADROS = 20
REBOTE_IDA = 5
REBOTE_M = 0.35
VIDA_AMPLITUD = 1.5
CADENA = ("Spine", "Chest", "Neck", "Head", "LeftShoulder", "RightShoulder")
# puño derecho respecto del hueso Chest en la guardia (x+ hacia su izquierda, y+ atrás, z+ arriba) y hacia dónde
# apunta la hoja
BLOQUEOS = {
    "left": ((0.05, -0.29, 0.06), (0.55, -0.20, 0.80)),
    "right": ((-0.20, -0.29, 0.03), (-0.65, -0.25, 0.72)),
    "up": ((-0.17, -0.27, 0.42), (0.90, -0.15, 0.40)),
    "thrust": ((-0.06, -0.29, 0.09), (0.15, -0.25, -0.95)),
}


def girar_mas(m, veces):
    eje, angulo = m.to_quaternion().to_axis_angle()
    return Matrix.Rotation(angulo * veces, 3, eje)


def con_vida(rig, cuadro, espada, guardia, agarre, amplitud=VIDA_AMPLITUD):
    """La pose `cuadro` con la espada `espada`, respirando como la guardia `amplitud` veces: una vuelta tan larga como
    la guardia."""
    base = fk(cuadro["D"], rig, cuadro["pos"]["Hips"])
    salida, armas = [], []
    for g in guardia:
        nuevo = copia(cuadro)
        for b in CADENA:
            nuevo["D"][b] = girar_mas(g["D"][b] @ guardia[0]["D"][b].transposed(), amplitud) @ nuevo["D"][b]
        for lado, quieta in nuevo.get("quietas", {}).items():
            b = lado + "Shoulder"
            nuevo["quietas"][lado] = girar_mas(g["D"][b] @ guardia[0]["D"][b].transposed(), amplitud) @ quieta
        pecho = nuevo["D"]["Chest"] @ cuadro["D"]["Chest"].transposed()
        pos = fk(nuevo["D"], rig, nuevo["pos"]["Hips"])
        armas.append((pos["Chest"] + pecho @ (espada[0] - base["Chest"]), pecho @ espada[1]))
        salida.append(nuevo)
    _, falta = con_espada(rig, salida, agarre, armas)
    return salida, falta


def sostener(rig, direccion, cuadro, espada, guardia, agarre):
    vuelta, falta = con_vida(rig, copia(cuadro), espada, guardia, agarre)
    U["escribir"](rig, nombre_espera(nombre_ataque(direccion)), vuelta)
    return falta


def llevar(rig, guardia_cruda, espada_guardia, puno, hoja, cuadros):
    """De la guardia al puño y la hoja pedidos en `cuadros` cuadros; el filo sigue al del cuadro anterior."""
    inicio = espada_guardia[1] @ Y
    final = Vector(hoja).normalized()
    filo = espada_guardia[1]
    cuerpos, espadas = [], []
    for i in range(cuadros + 1):
        w = L["sstep"](i / cuadros)
        filo = giro_de_hoja(inicio.slerp(final, w), filo)
        cuerpos.append(copia(guardia_cruda))
        espadas.append((espada_guardia[0].lerp(puno, w), filo))
    return cuerpos, espadas


def codo(pos, lado):
    """El ángulo del codo en radianes: pi con el brazo estirado."""
    hombro, medio, muneca = pos[lado + "UpperArm"], pos[lado + "LowerArm"], pos[lado + "Hand"]
    return (hombro - medio).angle(muneca - medio)


def torcida(rig, guardia_cruda, angulo):
    cuadro = copia(guardia_cruda)
    inclinar(rig, [cuadro], None, [angulo], "Z")
    return cuadro


def cabe(rig, cuerpo, agarre, pedida, giro):
    """Si las dos manos llegan al mango puesto en `pedida` con los dos codos entre `CODO_MIN` y `CODO_BLOQUEO`."""
    cuadro = copia(cuerpo)
    CODO_ANTERIOR.clear()
    (llego, _), falta = agarrar(cuadro, rig, agarre, (pedida, giro), con_claviculas=True)
    pos = fk(cuadro["D"], rig, cuadro["pos"]["Hips"])
    codos = (codo(pos, "Right"), codo(pos, "Left"))
    return CODO_MIN <= min(codos) and max(codos) <= CODO_BLOQUEO and falta < 0.003 and (llego - pedida).length < 0.005


def alejar(rig, guardia_cruda, agarre, puno, hoja, giro_guardia):
    """El mango lo más lejos posible del pecho con los dos codos un poco doblados. Se prueba el torso torcido
    (`TORCER`) y el puño de `BLOQUEOS` corrido de lado y de alto (`CORRER`); para cada uno, el puño recorre la recta
    que sale del pecho por él, en pasos de `PASO_M`. Gana el medio del mango más lejos del pecho, en el plano del
    suelo. Devuelve el puño, el giro del torso y esa distancia."""
    pecho = fk(guardia_cruda["D"], rig, guardia_cruda["pos"]["Hips"])["Chest"]
    giro = giro_de_hoja(hoja, giro_guardia)
    medio_mango = -(giro @ Y) * agarre["separacion"] * 0.5

    def lejania(p):
        d = p + medio_mango - pecho
        return Vector((d.x, d.y)).length

    mejor = None
    pasos = round(2 * ALEJAR_MAX / PASO_M)
    for torsion_grados in TORCER:
        cuerpo = torcida(rig, guardia_cruda, math.radians(torsion_grados))
        for dx in CORRER:
            for dz in CORRER:
                base = puno + Vector((dx, 0.0, dz))
                afuera = (base - pecho).normalized()
                for paso in range(pasos, -1, -1):
                    pedida = base + afuera * (paso * PASO_M - ALEJAR_MAX)
                    if mejor is not None and lejania(pedida) <= mejor[0]:
                        break
                    if cabe(rig, cuerpo, agarre, pedida, giro):
                        mejor = (lejania(pedida), pedida, math.radians(torsion_grados))
                        break
    assert mejor is not None, "ningún bloqueo deja los codos un poco doblados"
    return mejor[1], mejor[2], round(mejor[0], 3)


def bloqueos(rig, guardia_cruda, guardia, espada_guardia, agarre):
    pos = fk(guardia_cruda["D"], rig, guardia_cruda["pos"]["Hips"])
    informe = {}
    for lado, (desde_pecho, hoja) in BLOQUEOS.items():
        puno, torsion_torso, mas = alejar(rig, guardia_cruda, agarre, pos["Chest"] + Vector(desde_pecho), hoja,
                                          espada_guardia[1])
        sube, espadas = llevar(rig, guardia_cruda, espada_guardia, puno, hoja, BLOQUEO_SUBE)
        inclinar(rig, sube, None, [torsion_torso * L["sstep"](i / BLOQUEO_SUBE) for i in range(len(sube))], "Z")
        espadas, falta_sube = con_espada(rig, sube, agarre, espadas, con_claviculas=True)
        vuelta, falta_vida = con_vida(rig, copia(sube[-1]), espadas[-1], guardia, agarre)
        U["escribir"](rig, nombre_espera(nombre_bloqueo(lado)), vuelta)
        baja, armas = llevar(rig, guardia_cruda, espada_guardia, puno, hoja, BLOQUEO_BAJA)
        inclinar(rig, baja, None, [torsion_torso * L["sstep"](i / BLOQUEO_BAJA) for i in range(len(baja))], "Z")
        baja, armas = list(reversed(baja)), list(reversed(armas))
        _, falta_baja = con_espada(rig, baja, agarre, armas, con_claviculas=True)
        escribir_por_fases(rig, nombre_bloqueo(lado), [("windup", sube), ("recover", baja)])
        sostenido = fk(sube[-1]["D"], rig, sube[-1]["pos"]["Hips"])
        informe[lado] = dict(falta_m=max(falta_sube, falta_vida, falta_baja), lejos_del_pecho_m=mas,
                             torso_grados=round(math.degrees(torsion_torso)),
                             codos_grados=[round(math.degrees(codo(sostenido, m))) for m in ("Right", "Left")])
    return informe


def punta(espada):
    return espada[0] + (espada[1] @ Y) * (LARGO - MANGO)


def hacia_atras(cuadros, espadas, desde, primero):
    """El cuerpo y la espada `REBOTE_M` metros de punta antes del cuadro `desde`, por el camino del golpe (cerca del
    final del tajo la punta corre casi un metro por cuadro: contar cuadros la devolvía hasta la espalda)."""
    falta = REBOTE_M
    for i in range(desde, primero, -1):
        paso = (punta(espadas[i]) - punta(espadas[i - 1])).length
        if paso >= falta:
            w = falta / paso
            return fundir(cuadros[i], cuadros[i - 1], w), mezclar_espadas(espadas[i], espadas[i - 1], w)
        falta -= paso
    return copia(cuadros[primero]), espadas[primero]


def rebote(rig, direccion, cuadros, espadas, alzada, fin, guardia_cruda, espada_guardia, agarre):
    pico = min(range(alzada, fin + 1), key=lambda i: punta(espadas[i]).y)
    atras, espada_atras = hacia_atras(cuadros, espadas, pico, alzada)
    salida, armas = [], []
    for i in range(REBOTE_CUADROS + 1):
        if i <= REBOTE_IDA:
            w = 1.0 - (1.0 - i / REBOTE_IDA) ** 3
            salida.append(fundir(cuadros[pico], atras, w))
            armas.append(mezclar_espadas(espadas[pico], espada_atras, w))
        else:
            w = L["sstep"]((i - REBOTE_IDA) / (REBOTE_CUADROS - REBOTE_IDA))
            salida.append(fundir(atras, guardia_cruda, w))
            armas.append(mezclar_espadas(espada_atras, espada_guardia, w))
    _, falta = con_espada(rig, salida, agarre, armas)
    U["escribir"](rig, nombre_rebote(direccion), salida)
    return dict(desde_cuadro=pico - alzada, falta_m=falta)
