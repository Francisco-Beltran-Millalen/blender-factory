"""Las manos en el mango: IK de dos huesos por brazo con el codo hacia afuera, las muñecas sin torcerse de más, los
antebrazos fuera del torso y las clavículas que suben con los brazos (ritmo escápulo-humeral, Inman 1944). Se ejecuta
dentro de `espada_2h.py`, que la carga primera entre sus partes.
"""
import math

import numpy as np
from mathutils import Matrix, Vector

VUELTAS_CODO = 12
PASOS_FINOS = 15
PESO_POLO = 0.3
PESO_SEGUIR = 6.0
PESO_MUNECA = 1.0
PESO_CUERPO = 100.0
PESO_ABRIR = 100.0
TORSO_ANCHO = 0.115 + 0.035 + 0.04
TORSO_FONDO = 0.10 + 0.035 + 0.04
TORSO_ALTO = (-0.24, 0.19)
CODO_AFUERA = 0.20
CODO_ANTERIOR = {}
CLAVICULA_DESDE = math.radians(30.0)
CLAVICULA_PARTE = 1.0 / 3.0
CLAVICULA_ASENTADA = math.radians(0.1)
LADOS_CLAVICULA = ("Right", "Left")
ACERCAR = 12
# el camino del codo en un clip entero (`camino_de_codos`)
CODOS = 60                              # posiciones que se prueban alrededor de la línea hombro-muñeca
PESO_CAMINO = 20.0                      # cuánto cuesta que el codo gire de un cuadro al otro
GIRO_MAX = math.radians(20.0)           # más que esto en un cuadro se ve como un salto
LIMITES = (math.radians(80.0), math.radians(80.0), math.radians(72.0))     # giro del antebrazo, giro del brazo y muñeca (`cuerpo.toml`, con margen)
PESO_LIMITE = 40.0
SUAVE_CAMINO = 2.5                      # cuadros
YA_AGARRADA = (0.003, math.radians(1.5))     # metros y ángulo con que una mano que llega puesta en el mango ya está bien


def fk(D, rig, cadera):
    pos = {}
    for b in rig.order:
        p = rig.par[b]
        pos[b] = cadera if p is None else pos[p] + D[p] @ (rig.H[b] - rig.H[p])
    return pos


def puno(rig, lado):
    """Centro del puño en el espacio del hueso de la mano: el promedio de los vértices que mueve la mano."""
    malla = bpy.data.objects["Goblin"]
    a_mano = (rig.ob.matrix_world @ rig.ob.data.bones[lado + "Hand"].matrix_local).inverted() @ malla.matrix_world
    for fuente, espejo in ((lado, 1.0), ("Right" if lado == "Left" else "Left", -1.0)):
        grupo = malla.vertex_groups[fuente + "Hand"].index
        puntos = [a_mano @ Vector((v.co.x * espejo, v.co.y, v.co.z)) for v in malla.data.vertices
                  if any(g.group == grupo and g.weight > 0.5 for g in v.groups)]
        if puntos:
            return sum(puntos, Vector()) / len(puntos)


def orientar(D, rig, b, largo, bisagra):
    """Gira el hueso para que apunte a `largo` con su eje X local (la bisagra del codo del goblin) en `bisagra`."""
    y = largo.normalized()
    x = bisagra - y * bisagra.dot(y)
    x.normalize()
    D[b] = Matrix((x, y, x.cross(y))).transposed() @ rig.R[b].transposed()


def brazo_a(D, pos, rig, lado, muneca, mano):
    """Lleva la muñeca a `muneca` con la mano girada a `mano`. El codo es una bisagra y se elige dónde va (girándolo
    alrededor de la línea hombro-muñeca) para que muñeca y hombro se tuerzan lo menos posible y no salte entre
    cuadros."""
    ua, la, ha, sh = lado + "UpperArm", lado + "LowerArm", lado + "Hand", lado + "Shoulder"
    hombro = pos[ua]
    l1 = (rig.H[la] - rig.H[ua]).length
    l2 = (rig.H[ha] - rig.H[la]).length
    eje = (muneca - hombro).normalized()
    polo = pos[la] - hombro

    def probar(giro):
        prueba = dict(D)
        codo, llega, _ = L["two_bone_ik"](hombro, muneca, l1, l2, Matrix.Rotation(giro, 3, eje) @ polo)
        brazo, antebrazo = codo - hombro, llega - codo
        bisagra = brazo.cross(antebrazo)
        if bisagra.length < 0.05 * brazo.length * antebrazo.length:
            bisagra = Matrix.Rotation(giro, 3, eje) @ (D[la] @ rig.R[la].col[0])
        orientar(prueba, rig, ua, brazo, bisagra)
        orientar(prueba, rig, la, antebrazo, bisagra)
        prueba[ha] = mano @ rig.R[ha].transposed()
        costo = torsion(prueba, rig, la, ha) ** 2 + torsion(prueba, rig, sh, ua) ** 2 + PESO_POLO * giro ** 2
        costo += PESO_MUNECA * antebrazo.angle(mano.col[1], 0.0) ** 2
        costo += molestia(D, pos, hombro, codo, llega, lado)
        if lado in CODO_ANTERIOR:
            costo += PESO_SEGUIR * bisagra.angle(CODO_ANTERIOR[lado], 0.0) ** 2
        return (costo, prueba, llega, bisagra, giro)

    paso_grueso = math.pi / VUELTAS_CODO
    mejor = min((probar(paso * paso_grueso) for paso in range(-VUELTAS_CODO, VUELTAS_CODO + 1)), key=lambda r: r[0])
    centro = mejor[4]
    for k in range(-PASOS_FINOS, PASOS_FINOS + 1):
        r = probar(centro + k * paso_grueso / PASOS_FINOS)
        if r[0] < mejor[0]:
            mejor = r
    _, prueba, llega, bisagra, _ = mejor
    for b in (ua, la, ha):
        D[b] = prueba[b]
    CODO_ANTERIOR[lado] = bisagra
    return llega - muneca


def molestia(D, pos, hombro, codo, muneca, lado):
    """Lo que le molesta al cuerpo de un brazo: que entre al torso (`hundido`, en tres puntos), que el codo quede a
    menos de `CODO_AFUERA` del centro del pecho hacia su propio costado (22-dic: contaba también el
    costado ajeno, y el codo izquierdo se cruzaba por delante del pecho)."""
    local = D["Chest"].transposed() @ (codo - pos["Chest"])
    costo = PESO_CUERPO * sum(hundido(D, pos, p) ** 2 for p in ((hombro + codo) / 2, codo, (codo + muneca) / 2))
    return costo + PESO_ABRIR * max(0.0, CODO_AFUERA - (local.x if lado == "Left" else -local.x)) ** 2


def hundido(D, pos, punto):
    """Cuánto entra `punto` en el torso, un óvalo alrededor del pecho medido en la malla (medio ancho 11,5 cm, 10 cm
    hacia adelante) más el grosor del brazo (3,5 cm) y un margen de aire (4 cm, nuestro): 0 afuera, 1 en el eje de la
    columna."""
    r = D["Chest"].transposed() @ (punto - pos["Chest"])
    if not TORSO_ALTO[0] <= r.z <= TORSO_ALTO[1]:
        return 0.0
    return max(0.0, 1.0 - math.hypot(r.x / TORSO_ANCHO, r.y / TORSO_FONDO))


def torsion(D, rig, padre, hijo):
    """Cuánto está girado el hijo respecto del padre sobre su propio largo, en radianes (0 en el reposo)."""
    en_pose = (D[padre] @ rig.R[padre]).transposed() @ (D[hijo] @ rig.R[hijo])
    en_reposo = rig.R[padre].transposed() @ rig.R[hijo]
    q = (en_reposo.transposed() @ en_pose).to_quaternion()
    return math.remainder(2.0 * math.atan2(q.y, q.w), 2.0 * math.pi)


def subir_claviculas(D, rig, claviculas):
    """Pasados los primeros 30° de elevación del brazo, la clavícula pone un tercio (Inman, Saunders y Abbott 1944)."""
    for lado, quieta in claviculas.items():
        sh, ua, la = lado + "Shoulder", lado + "UpperArm", lado + "LowerArm"
        brazo = (D[ua] @ (rig.H[la] - rig.H[ua])).normalized()
        elevacion = brazo.angle(Vector((0.0, 0.0, -1.0)))
        sube = max(0.0, elevacion - CLAVICULA_DESDE) * CLAVICULA_PARTE
        clavicula = (quieta @ (rig.H[ua] - rig.H[sh])).normalized()
        eje = clavicula.cross(Vector((0.0, 0.0, 1.0)))
        D[sh] = Matrix.Rotation(sube, 3, eje.normalized()) @ quieta if eje.length > 1e-6 else quieta.copy()


def agarrar(cuadro, rig, agarre, espada, con_claviculas=True):
    """Pone las dos manos en el mango de `espada` (puño derecho, giro), en el espacio del personaje. Si un brazo no
    llega, acerca la espada. Devuelve la espada y cuánto no alcanzó el peor brazo."""
    D = cuadro["D"]
    arriba, giro = espada
    mano_d, mano_i = giro @ agarre["R"].transposed(), giro @ agarre["L"].transposed()
    cuadro["quietas"] = {lado: m.copy() for lado, m in quietas_de(cuadro).items()}
    claviculas = {lado: m.copy() for lado, m in cuadro["quietas"].items()} if con_claviculas else {}
    previo = dict(CODO_ANTERIOR)
    for _ in range(ACERCAR):
        CODO_ANTERIOR.clear()
        CODO_ANTERIOR.update(previo)
        subir_claviculas(D, rig, claviculas)
        pos = fk(D, rig, cuadro["pos"]["Hips"])
        abajo = arriba - (giro @ Y) * agarre["separacion"]
        falta_d = brazo_a(D, pos, rig, "Right", arriba - mano_d @ agarre["puno_R"], mano_d)
        pos = fk(D, rig, cuadro["pos"]["Hips"])
        falta_i = brazo_a(D, pos, rig, "Left", abajo - mano_i @ agarre["puno_L"], mano_i)
        otra = dict(D)
        subir_claviculas(otra, rig, claviculas)
        quieta = all(D[lado + "Shoulder"].to_quaternion().rotation_difference(otra[lado + "Shoulder"].to_quaternion())
                     .angle < CLAVICULA_ASENTADA for lado in claviculas)
        if max(falta_d.length, falta_i.length) < 0.002 and quieta:
            break
        arriba = arriba + (falta_d + falta_i) * 0.7
    return (arriba, giro), max(falta_d.length, falta_i.length)


def poner_brazo(D, pos, rig, lado, muneca, mano, afuera):
    """El brazo con la muñeca en `muneca` y el codo hacia `afuera` (perpendicular a la línea hombro-muñeca)."""
    ua, la, ha = lado + "UpperArm", lado + "LowerArm", lado + "Hand"
    hombro = pos[ua]
    codo, llega, _ = L["two_bone_ik"](hombro, muneca, (rig.H[la] - rig.H[ua]).length, (rig.H[ha] - rig.H[la]).length, afuera)
    bisagra = afuera.cross((muneca - hombro).normalized())
    orientar(D, rig, ua, codo - hombro, bisagra)
    orientar(D, rig, la, llega - codo, bisagra)
    D[ha] = mano @ rig.R[ha].transposed()
    return codo, llega, bisagra


def afuera_de(pos, lado):
    hombro, codo, muneca = pos[lado + "UpperArm"], pos[lado + "LowerArm"], pos[lado + "Hand"]
    eje = (muneca - hombro).normalized()
    d = codo - hombro
    return (d - eje * d.dot(eje)).normalized()


def camino_de_codos(rig, cuadros, antes, con_claviculas=True, lados=("Right", "Left")):
    """Hacia dónde va cada codo en un clip, decidido mirándolo entero. `brazo_a` elige cuadro a cuadro: cuando la mejor
    posición pasaba al otro lado, el codo saltaba hasta 157° en un cuadro (22-dic). Aquí se busca el camino más barato
    entre todos los cuadros, con las muñecas donde ya están. `antes` son el primer y el último cuadro como llegaron:
    si traían la mano en el mango vienen de otro clip y no se mueven; si no, van donde menos molesta, igual en
    todos los clips que pasan por esa pose."""
    n = len(cuadros)
    if n < 3:
        return
    # un ciclo termina en la misma pose en que empieza
    cicla = all(max(abs(x) for f in antes[0]["D"][b] - antes[1]["D"][b] for x in f) < 2e-3 for b in antes[0]["D"])
    for lado in lados:
        ha, ua, sh, la = lado + "Hand", lado + "UpperArm", lado + "Shoulder", lado + "LowerArm"
        costos, bisagras, ejes, metas = np.zeros((n, CODOS)), np.zeros((n, CODOS, 3)), [], []
        for i, cuadro in enumerate(cuadros):
            D, pos = cuadro["D"], fk(cuadro["D"], rig, cuadro["pos"]["Hips"])
            mano, muneca = D[ha] @ rig.R[ha], pos[ha].copy()
            eje = (muneca - pos[ua]).normalized()
            # el ángulo se cuenta desde una dirección que acompaña al brazo; una fija se da vuelta si el brazo pasa por ella
            if ejes:
                cero = ejes[-1][0].rotation_difference(eje) @ ejes[-1][1]
            else:
                cero = Vector((0.0, 0.0, -1.0)) if abs(eje.z) < 0.95 else Vector((0.0, 1.0, 0.0))
            cero = (cero - eje * cero.dot(eje)).normalized()
            metas.append((muneca, mano))
            ejes.append((eje, cero))
            for k in range(CODOS):
                prueba = dict(D)
                codo, llega, bisagra = poner_brazo(prueba, pos, rig, lado, muneca, mano,
                                                   Matrix.Rotation(2.0 * math.pi * k / CODOS, 3, eje) @ cero)
                antebrazo = llega - codo
                gira, tuerce = torsion(prueba, rig, la, ha), torsion(prueba, rig, sh, ua)
                dobla = antebrazo.angle(mano.col[1], 0.0)
                costos[i, k] = (gira ** 2 + tuerce ** 2 + PESO_MUNECA * dobla ** 2
                                + PESO_LIMITE * sum(max(0.0, abs(v) - tope) ** 2 for v, tope in
                                                    ((gira, LIMITES[0]), (tuerce, LIMITES[1]), (dobla, LIMITES[2])))
                                + molestia(D, pos, pos[ua], codo, llega, lado))
                bisagras[i, k] = bisagra
        exacto = {}
        for i, cuadro in ((0, antes[0]), (n - 1, antes[1])):
            pos = fk(cuadro["D"], rig, cuadro["pos"]["Hips"])
            muneca, mano = metas[i]
            quieta = (cuadro["D"][ha] @ rig.R[ha]).to_quaternion().rotation_difference(mano.to_quaternion()).angle
            if cicla and i:
                va, (eje, cero) = Matrix.Rotation(exacto[0], 3, ejes[0][0]) @ ejes[0][1], ejes[i]
                exacto[i] = math.atan2(eje.cross(cero).dot(va), cero.dot(va))
                fijo = round(exacto[i] * CODOS / (2.0 * math.pi)) % CODOS
            elif (pos[ha] - muneca).length < YA_AGARRADA[0] and min(quieta, 2 * math.pi - quieta) < YA_AGARRADA[1]:
                va, (eje, cero) = afuera_de(pos, lado), ejes[i]
                exacto[i] = math.atan2(eje.cross(cero).dot(va), cero.dot(va))
                fijo = round(exacto[i] * CODOS / (2.0 * math.pi)) % CODOS
            else:     # el mínimo entre los puntos de la grilla, para que no dependa de dónde empieza
                fijo = int(np.argmin(costos[i]))
                a, b, c = (costos[i, (fijo + d) % CODOS] for d in (-1, 0, 1))
                exacto[i] = (fijo + 0.5 * (a - c) / max(a - 2.0 * b + c, 1e-9)) * 2.0 * math.pi / CODOS
            costos[i] += 1e6
            costos[i, fijo] -= 1e6
        total, viene = costos[0].copy(), np.zeros((n, CODOS), int)
        for i in range(1, n):
            angulo = np.arccos(np.clip(bisagras[i - 1] @ bisagras[i].T, -1.0, 1.0))
            paso = total[:, None] + PESO_CAMINO * angulo ** 2 + 1e3 * np.maximum(angulo - GIRO_MAX, 0.0) ** 2
            viene[i] = paso.argmin(0)
            total = paso.min(0) + costos[i]
        camino = [int(total.argmin())]
        for i in range(n - 1, 0, -1):
            camino.append(int(viene[i][camino[-1]]))
        giros = np.unwrap(np.array(camino[::-1]) * 2.0 * math.pi / CODOS)
        for i, angulo in exacto.items():
            giros[i] += math.remainder(angulo - giros[i], 2.0 * math.pi)
        if cicla:     # en una espera el codo acompaña al cuerpo, no busca un lugar mejor
            giros[-1] = giros[0] + math.remainder(exacto[n - 1] - giros[0], 2.0 * math.pi)
            giros = np.linspace(giros[0], giros[-1], n)
        for _ in range(round(2 * SUAVE_CAMINO ** 2)):     # quita los escalones de la grilla; los extremos no se mueven
            giros[1:-1] += 0.25 * (giros[:-2] - 2.0 * giros[1:-1] + giros[2:])
        for i, cuadro in enumerate(cuadros):
            D = cuadro["D"]
            if cicla and i == n - 1:
                for b in (sh, ua, la, ha):
                    D[b] = cuadros[0]["D"][b].copy()
                continue
            if i in (0, n - 1):
                # el extremo que venía de otro clip se copia exacto
                viejo = antes[0 if i == 0 else 1]
                pos = fk(viejo["D"], rig, viejo["pos"]["Hips"])
                if (pos[ha] - metas[i][0]).length < YA_AGARRADA[0]:
                    for b in (sh, ua, la, ha):
                        D[b] = viejo["D"][b].copy()
                    continue
            afuera = Matrix.Rotation(giros[i], 3, ejes[i][0]) @ ejes[i][1]
            for _ in range(3 if con_claviculas else 1):
                pos = fk(D, rig, cuadro["pos"]["Hips"])
                poner_brazo(D, pos, rig, lado, *metas[i], afuera)
                if con_claviculas:
                    subir_claviculas(D, rig, {lado: cuadro["quietas"][lado]})
                    pos = fk(D, rig, cuadro["pos"]["Hips"])
                    eje = (metas[i][0] - pos[ua]).normalized()
                    afuera = (afuera - eje * afuera.dot(eje)).normalized()
                    poner_brazo(D, pos, rig, lado, *metas[i], afuera)


def espada_de(rig, cuadro, agarre):
    """La espada que tiene en la mano derecha un cuadro ya armado: la inversa de `agarrar`."""
    pos = fk(cuadro["D"], rig, cuadro["pos"]["Hips"])
    mano = cuadro["D"]["RightHand"] @ rig.R["RightHand"]
    return pos["RightHand"] + mano @ agarre["puno_R"], mano @ agarre["R"]
