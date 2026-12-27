"""Golpes desde la guardia viva, con el cuerpo entero. Se ejecuta dentro de `espada_2h.py` (comparte `colocar`,
`torso`, `con_pies`, `pies_izquierdo`...) y `armar` llama a `tajos`.

Los golpes son dinámicos y vuelven a la guardia viva (`2h-stance-center-loop`),
con las piernas más abiertas y las rodillas dobladas, en tres partes compuestas: el inicio, el commit y el fin que
deja listo para encadenar. El inicio se puede sostener cargado (como en
Bannerlord); dos fines, uno que vuelve a la neutral y otro corto que deja la espada del otro lado. Los pies:
el golpe trae piernas firmes con el peso que pasa del pie de atrás al de adelante (quieto se ve entero; en
marcha el juego y el visor toman sólo de la columna para arriba). Todos los números son nuestros. Fases
(`espada_2h_nombres.py`): inicio `windup`, commit `release`, fin `recover`; el fin encadenado es `chain-<lado>`.

Cada clave es (nombre, clave de espada como en `POSTURAS`, cambios a los pies de la guardia, cuadros desde la clave
anterior, ritmo, cuánto pesa el codo izquierdo). Reglas: las piernas se mueven;
las manos no se cruzan y al terminar la mano derecha queda arriba con el hombro derecho adelante; en la carga el pie de
atrás se pone en puntillas (`PUNTILLAS_ATRAS`) y el peso pasa a la pierna de adelante; el paso lo da el pie de atrás
(`PASO_ATRAS_M`, sube en arco con `alza`) y el que queda atrás se pone en puntillas; el codo izquierdo va a unos 90° todo el
golpe (`CODO_DOBLADO`, `codo_doblado`), así la espada no se da vuelta; la espada no
gira en las manos mientras barre: las muñecas van trabadas (`traba`, `trabar`) y la hoja sólo gira con los brazos y el
torso, hasta que el golpe termina; se sueltan en el fin. Por eso la espada alzada ya queda en el plano del golpe
(atrás a la derecha y casi horizontal) y el golpe barre parejo. Para una punta más violenta y con más recorrido:
el torso se tuerce más en la carga y gira más en el seguimiento, el golpe dura menos cuadros, y el fin pasa por
`encima` (la espada arriba al frente) para que las muñecas no se tuerzan al volver. Después: el fin cortaba el
movimiento de golpe. Ahora el golpe termina todavía en movimiento y el fin sigue el mismo arco hasta `remate` (la
espada sobre el hombro izquierdo), frenando desde la velocidad con que venía; el encadenado frena igual hacia la
guardia izquierda. En esos tramos (ritmo "arco") el tiempo no sale de los cuadros de cada clave sino de lo que
recorre la punta (`tiempos_por_arco`, `RAPIDEZ`): sube hasta `SUBIDA` del golpe y se mantiene, sin los bajones que
dejaban los cambios de clave. Y en la carga el glúteo izquierdo se doblaba sobre sí mismo: medido en la malla, el
surco bajo la nalga se aplastaba por lo agachado de la carga (el giro de la cadera no influía); ahora la cadera
sube en la carga (`hips_z`) y baja en el golpe.

Variantes: de 10 probadas para dar más velocidad a la punta, se usa la que junta la
carga más atrás con la cadera más enroscada (`ENROSCADO`: con más de 60° de torsión de pecho la muñeca izquierda
pasaba de 95°), los brazos más estirados (`BRAZOS_LARGOS`), el latigazo de las muñecas después del contacto
(`LATIGO`) y el golpe de 7 cuadros que acelera antes. Lo que más subía la velocidad de la punta era acortar el golpe
y que la velocidad siguiera subiendo hasta el contacto; estirar los brazos o enroscar más, por sí solos, poco. El
informe trae la velocidad más alta de la punta.

El golpe izquierdo y cómo encadenar los dos. Usa el mismo agarre (la mano derecha sigue arriba
en el mango) con el cuerpo en espejo del derecho (`espejar_tajo`): la espada sale de atrás a la izquierda, el pie
derecho queda adelante (`LADOS`), el torso parte de la guardia girada al otro lado (`giro_base`: la guardia gira
`GUARDIA_GIRO` a la derecha y el golpe izquierdo la giraba en espejo encima, 30° de pecho que el espejo no tenía), el
codo que se dobla a 90° es el derecho, las muñecas se traban con el antebrazo izquierdo y la rodilla que sigue a la
cadera es la izquierda. El paso lo da el pie de atrás, así que encadenar avanza
un paso por golpe. El fin encadenado sigue el arco hasta la carga del otro golpe (no a la guardia): commit derecho,
fin encadenado, commit izquierdo, fin encadenado, commit derecho. El encadenado pasa por el `remate` (la espada sobre el
hombro): directo a la otra carga, la muñeca izquierda se doblaba 155°. Como los clips van en el lugar, en ese fin el pie
que quedó atrás vuelve a la postura del otro lado con un paso (`CADENA_ALZA`) y el de adelante, en vez de resbalar
15 cm, se acomoda con un paso corto después (`CADENA_AJUSTE`).

20-dic, probado en el juego: se perdía el peso. La punta terminaba el commit a 38 m/s y frenaba a 1 en 3 cuadros, y el
fin encadenado iba a la otra carga en 0,12 s. Ahora la espada sigue de largo envolviéndose sobre el hombro
(`frenado`: `envuelta` y `remate`) y frena rápido al principio y lento al final (`FRENADA_CURVA`); el fin y el fin
encadenado comparten ese frenado, y el encadenado carga el otro lado al ritmo de una carga (`CADENA_CUADROS`).
"""

RITMOS = {
    "suave": lambda u: L["sstep"](u),
    "acelera": lambda u: u * u,
    "parejo": lambda u: u,
    "frena": lambda u: 1.0 - (1.0 - u) ** 2,
}
PASO_ATRAS_M = 0.55
PUNTILLAS_ATRAS = dict(R_pitch=25.0, R_toe=-25.0, R_z=0.035, R_f=0.03)
PUNTILLAS_IZQUIERDO = dict(L_pitch=20.0, L_toe=-20.0, L_z=0.03, L_f=0.02)
CODO_DOBLADO = 90.0
FRENADA_CURVA = 3.0
CADENA_CUADROS = 16
PASO_ENTERO = (0.0, 1.0)
VUELTAS_TRABA = 3
DENSO = 8
DENSO_PERFIL = 200
SUBIDA = 0.5
GOLPE_CUADROS = 10


def rapidez_golpe(subida):
    return lambda x: L["sstep"](min(1.0, x / subida)) + 0.02


def frena(x):
    return (1.0 - x) ** FRENADA_CURVA


TAJO_DERECHO = dict(
    alzar=[
        ("alzada", ("Chest", (-0.20, -0.10, 0.18), (-0.50, 0.80, 0.33), -6.0, -60.0),
         dict(hips_f=0.06, yaw=-30.0, hips_z=0.03, **PUNTILLAS_ATRAS), 16, "suave", 1.0, 1.0),
    ],
    golpe=[
        ("entrada", ("Chest", (-0.22, -0.26, 0.06), (-0.70, -0.60, 0.30), 4.0, -45.0),
         dict(hips_f=0.12, yaw=-10.0, hips_z=-0.03, R_f=PASO_ATRAS_M, alza={"R": (0.06, PASO_ENTERO)}), None, "arco",
         1.0, 1.0),
        ("contacto", ("Chest", (-0.02, -0.42, 0.0), (0.35, -0.93, 0.0), 10.0, 20.0),
         dict(hips_f=0.20, yaw=30.0, hips_z=-0.06, R_f=PASO_ATRAS_M, **PUNTILLAS_IZQUIERDO), None, "arco", 1.0, 1.0),
        ("seguimiento", ("Chest", (0.30, -0.10, 0.05), (0.35, 0.10, 0.93), 14.0, 100.0),
         dict(hips_f=0.23, yaw=70.0, hips_z=-0.06, R_f=PASO_ATRAS_M, **PUNTILLAS_IZQUIERDO), None, "arco", 1.0, 1.0),
    ],
    frenado=[
        ("envuelta", ("Chest", (0.32, -0.12, 0.12), (0.80, 0.30, 0.52), 12.0, 100.0),
         dict(hips_f=0.22, yaw=70.0, hips_z=-0.06, R_f=PASO_ATRAS_M), None, "arco", 0.0, 0.0),
        ("remate", ("Chest", (0.20, -0.05, 0.22), (0.40, 0.85, 0.35), 8.0, 90.0),
         dict(hips_f=0.20, yaw=60.0, hips_z=-0.05, R_f=PASO_ATRAS_M), None, "arco", 0.0, 0.0),
    ],
    fin=[
        ("encima", ("Chest", (0.04, -0.34, 0.10), (0.10, -0.15, 0.98), 6.0, 45.0),
         dict(hips_f=0.12, yaw=30.0, hips_z=-0.04, R_f=PASO_ATRAS_M / 2), 10, "suave", 0.0, 0.0),
        ("neutral", POSTURAS["center"], dict(alza={"R": (0.06, PASO_ENTERO)}), 14, "suave", 0.0, 0.0),
    ],
)
CADENA_ALZA = 0.06
CADENA_AJUSTE = 0.03
LADOS = {
    "right": dict(codo="Left", antebrazo="Right", rodillas=ATRAS_DERECHA, atras="R", giro_base=0.0,
                  neutral=POSTURAS["center"], pies=lambda rig: pies_izquierdo(rig)),
    "left": dict(codo="Right", antebrazo="Left", rodillas=ATRAS_IZQUIERDA, atras="L",
                 giro_base=-2.0 * GUARDIA_GIRO,
                 neutral=espejar_clave(POSTURAS["center"]), pies=lambda rig: L["mirror_spec"](pies_izquierdo(rig))),
}
OTRO = {"right": "left", "left": "right"}


def variante(tajo, cuadros=GOLPE_CUADROS, subida=SUBIDA, **claves):
    """El tajo con otro largo de golpe (`cuadros`), otra subida de velocidad y cambios por clave: para cada nombre de
    clave, `puno`, `hoja`, `adelante`, `giro` (de la clave de espada), `pies` (se suman a los cambios a los pies),
    `cuadros` y `traba`."""
    def cambiar(clave):
        nombre, (hueso, puno, hoja, adelante, giro), pies, n, ritmo, codo, traba = clave
        c = claves.get(nombre, {})
        return (nombre, (hueso, c.get("puno", puno), c.get("hoja", hoja), c.get("adelante", adelante),
                         c.get("giro", giro)), dict(pies, **c.get("pies", {})), c.get("cuadros", n), ritmo, codo,
                c.get("traba", traba))
    return dict({parte: [cambiar(clave) for clave in lista] for parte, lista in tajo.items()},
                golpe_cuadros=cuadros, subida=subida)


ENROSCADO = dict(alzada=dict(puno=(-0.16, -0.18, 0.20), hoja=(-0.35, 0.90, 0.25), pies=dict(yaw=-40.0)),
                 entrada=dict(giro=-55.0))
BRAZOS_LARGOS = dict(entrada=dict(puno=(-0.26, -0.32, 0.06)), contacto=dict(puno=(-0.02, -0.50, 0.0)),
                     seguimiento=dict(puno=(0.34, -0.16, 0.05)))
LATIGO = dict(seguimiento=dict(traba=0.0, hoja=(0.70, -0.55, 0.45)))


def juntar(*cambios):
    salida = {}
    for c in cambios:
        for nombre, campos in c.items():
            salida[nombre] = dict(salida.get(nombre, {}), **campos)
    return salida


DERECHO_ELEGIDO = variante(TAJO_DERECHO, cuadros=7, subida=0.4, **juntar(ENROSCADO, BRAZOS_LARGOS, LATIGO))
TAJOS = {"right": DERECHO_ELEGIDO, "left": espejar_tajo(DERECHO_ELEGIDO)}


def catmull(p0, p1, p2, p3, u):
    return 0.5 * (2.0 * p1 + (p2 - p0) * u + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u * u
                  + (3.0 * p1 - p0 - 3.0 * p2 + p3) * u * u * u)


def girar_hoja(a, b, u):
    """Entre dos giros de espada: la hoja va por el arco más corto entre sus dos direcciones y el filo se mezcla
    aparte (mezclar el giro entero dejaba caer la punta entre claves muy distintas)."""
    hoja = (a @ Y).slerp(b @ Y, u)
    mezcla = a.to_quaternion().slerp(b.to_quaternion(), u).to_matrix()
    return (mezcla @ Y).rotation_difference(hoja).to_matrix() @ mezcla


def pies_con(base, cambios):
    sp = dict(base)
    for k, v in cambios.items():
        if k != "alza":
            sp[k] = sp[k] + v
    return sp


def con_alza(sp, desde, hacia, alza, u):
    """Cada pie de `alza` = {lado: (metros, (desde, hasta))} hace su paso sólo dentro de esa parte del tramo: avanza
    ahí y sube en arco, y apoya al final: el paso no se arrastra."""
    sp = dict(sp)
    for lado, (alto, ventana) in (alza or {}).items():
        w = tramo(u, ventana)
        for k in sp:
            if k.startswith(lado + "_"):
                sp[k] = desde[k] + (hacia[k] - desde[k]) * w
        sp[lado + "_z"] += alto * math.sin(math.pi * w)
    return sp


def claves_resueltas(rig, cuerpo, agarre, lado, claves):
    """Cada clave resuelta como diccionario, con los pies sobre la postura de su `lado` (`LADOS`)."""
    base = lado["pies"](rig)
    salida = []
    for nombre, clave, cambios, cuadros, ritmo, codo, traba in claves:
        clave = clave[:4] + (clave[4] + lado["giro_base"],)
        _, espada = colocar(rig, cuerpo, agarre, clave)
        salida.append(dict(espada=espada, adelante=clave[3], giro=clave[4], pies=pies_con(base, cambios),
                           cuadros=cuadros, ritmo=ritmo, alza=cambios.get("alza"), codo=codo, traba=traba,
                           lado=lado))
    return salida


def muneca_en(agarre, espada, brazo):
    arriba, giro = espada
    if brazo == "Right":
        return arriba - giro @ agarre["R"].transposed() @ agarre["puno_R"]
    return arriba - (giro @ Y) * agarre["separacion"] - giro @ agarre["L"].transposed() @ agarre["puno_L"]


def codo_doblado(rig, cuadro, agarre, espada, peso, brazo):
    """Corre la espada desde el hombro de `brazo` hasta que su codo quede en `CODO_DOBLADO` grados, con `peso` entre 0
    (la espada queda donde estaba) y 1."""
    arriba, giro = espada
    hombro = fk(cuadro["D"], rig, cuadro["pos"]["Hips"])[brazo + "UpperArm"]
    l1 = (rig.H[brazo + "LowerArm"] - rig.H[brazo + "UpperArm"]).length
    l2 = (rig.H[brazo + "Hand"] - rig.H[brazo + "LowerArm"]).length
    quiere = math.sqrt(l1 * l1 + l2 * l2 - 2.0 * l1 * l2 * math.cos(math.radians(CODO_DOBLADO)))
    hacia = muneca_en(agarre, espada, brazo) - hombro
    return arriba + hacia.normalized() * (quiere - hacia.length) * peso, giro


def trabar(rig, arriba, agarre, manos, giros, codos, trabas, lado):
    """Muñecas trabadas: la espada guarda con el antebrazo de `lado` el mismo giro que tenía en el primer cuadro, así
    sólo gira porque giran los brazos y el torso; con `traba` 0 vuelve al giro de la clave. Cada cuadro se resuelve
    `VUELTAS_TRABA` veces porque el antebrazo depende de dónde quedó la espada."""
    CODO_ANTERIOR.clear()
    brazo = lado["codo"]
    primera = codo_doblado(rig, arriba[0], agarre, (manos[0], giros[0]), codos[0], brazo)
    agarrar(copia(arriba[0]), rig, agarre, primera)
    antebrazo = None
    salida = []
    for cuadro, mano, giro, codo, traba in zip(arriba, manos, giros, codos, trabas):
        previo = dict(CODO_ANTERIOR)
        llevada = salida[-1][1] if salida else giro
        for _ in range(VUELTAS_TRABA):
            CODO_ANTERIOR.clear()
            CODO_ANTERIOR.update(previo)
            espada = codo_doblado(rig, cuadro, agarre, (mano, girar_hoja(giro, llevada, traba)), codo, brazo)
            prueba = copia(cuadro)
            agarrar(prueba, rig, agarre, espada)
            trabado = prueba["D"][lado["antebrazo"] + "LowerArm"]
            antebrazo = antebrazo or (trabado, espada[1])
            llevada = trabado @ antebrazo[0].transposed() @ antebrazo[1]
        salida.append(codo_doblado(rig, cuadro, agarre, (mano, girar_hoja(giro, llevada, traba)), codo, brazo))
    return salida


def entradas(rig, cuerpo, resueltas, ts, trabada, antes, despues):
    """Lo que piden las claves en cada `t` (la parte entera es el tramo entre claves, la fracción cuánto avanzó)."""
    puntos = [r["espada"][0] for r in resueltas]
    puntos = [antes or puntos[0]] + puntos + [despues or puntos[-1]]
    salida = dict(arriba=[], manos=[], giros=[], codos=[], trabas=[], pies=[], rodillas=[], lado=resueltas[0]["lado"])
    for t in ts:
        k = min(int(t), len(resueltas) - 2) + 1
        a, b, u = resueltas[k - 1], resueltas[k], min(1.0, max(0.0, t - (k - 1)))
        salida["arriba"].append(torso(rig, cuerpo, a["adelante"] + (b["adelante"] - a["adelante"]) * u,
                                      a["giro"] + (b["giro"] - a["giro"]) * u))
        salida["giros"].append(girar_hoja(a["espada"][1], b["espada"][1], u))
        salida["manos"].append(catmull(puntos[k - 1], puntos[k], puntos[k + 1], puntos[k + 2], u))
        salida["codos"].append(a["codo"] + (b["codo"] - a["codo"]) * u)
        salida["trabas"].append((a["traba"] + (b["traba"] - a["traba"]) * u) if trabada else 0.0)
        salida["pies"].append(con_alza(L["blend"](a["pies"], b["pies"], u), a["pies"], b["pies"], b["alza"], u))
        ra, rb = a["lado"]["rodillas"], b["lado"]["rodillas"]
        salida["rodillas"].append({k: ra.get(k, 0.0) * (1.0 - u) + rb.get(k, 0.0) * u for k in {*ra, *rb}})
    return salida


def espadas_en(rig, agarre, pedido):
    espadas = trabar(rig, pedido["arriba"], agarre, pedido["manos"], pedido["giros"], pedido["codos"],
                     pedido["trabas"], pedido["lado"])
    return con_espada(rig, pedido["arriba"], agarre, espadas)


def punta(espada):
    return espada[0] + (espada[1] @ Y) * LARGO


def tiempos_por_clave(resueltas):
    ts = [0.0]
    for k in range(1, len(resueltas)):
        n = resueltas[k]["cuadros"]
        ts += [(k - 1) + RITMOS[resueltas[k]["ritmo"]](i / n) for i in range(1, n + 1)]
    return ts


def tiempos_por_arco(rig, cuerpo, agarre, resueltas, rapidez, n, rapidez_inicial, trabada, antes, despues):
    """Reparte los cuadros según lo que recorre la punta: su velocidad sigue `rapidez` (una función de 0 a 1 del
    avance). Con `n` None, los cuadros salen de `rapidez_inicial` (metros por cuadro al empezar), para seguir con la
    velocidad con que terminó el tramo anterior. Devuelve los tiempos y la velocidad de la punta al terminar."""
    tramos = len(resueltas) - 1
    densos = [tramos * j / (tramos * DENSO) for j in range(tramos * DENSO + 1)]
    espadas, _ = espadas_en(rig, agarre, entradas(rig, cuerpo, resueltas, densos, trabada, antes, despues))
    puntas = [punta(e) for e in espadas]
    hecho = [0.0]
    for p, q in zip(puntas, puntas[1:]):
        hecho.append(hecho[-1] + (q - p).length)
    pasos = [rapidez((j + 0.5) / DENSO_PERFIL) for j in range(DENSO_PERFIL)]
    media = sum(pasos) / len(pasos)
    n = n or max(2, round(hecho[-1] * rapidez(0.0) / (media * rapidez_inicial)))
    acumulado = [0.0]
    for v in pasos:
        acumulado.append(acumulado[-1] + v / sum(pasos))
    ts = []
    for i in range(n + 1):
        x = i / n * DENSO_PERFIL
        j = min(int(x), DENSO_PERFIL - 1)
        quiere = (acumulado[j] + (acumulado[j + 1] - acumulado[j]) * (x - j)) * hecho[-1]
        m = max(0, min(len(hecho) - 2, next((m for m in range(len(hecho) - 1) if hecho[m + 1] >= quiere),
                                            len(hecho) - 2)))
        tramo = hecho[m + 1] - hecho[m]
        ts.append(densos[m] + (densos[m + 1] - densos[m]) * ((quiere - hecho[m]) / tramo if tramo > 0 else 0.0))
    return ts, hecho[-1] * rapidez(1.0) / (media * n)


def recorrer(rig, cuerpo, agarre, resueltas, trabada=False, antes=None, despues=None, rapidez=None, n=None,
             rapidez_inicial=None):
    """Los cuadros de cuerpo entero entre claves resueltas, con las manos en el mango. `antes` y `despues` son el
    puño del tramo vecino: la curva sigue de largo al pasar de un tramo al otro en vez de detenerse. Con `rapidez`,
    el tiempo lo reparte lo que recorre la punta (`tiempos_por_arco`); si no, los cuadros y ritmos de cada clave.
    Devuelve los cuadros, lo que no alcanzó un brazo, la última espada, la velocidad de la punta al terminar (metros
    por cuadro) y la más alta que tuvo (metros por segundo)."""
    ts, final = ((tiempos_por_clave(resueltas), 0.0) if rapidez is None else
                 tiempos_por_arco(rig, cuerpo, agarre, resueltas, rapidez, n, rapidez_inicial, trabada, antes,
                                  despues))
    pedido = entradas(rig, cuerpo, resueltas, ts, trabada, antes, despues)
    logradas, falta = espadas_en(rig, agarre, pedido)
    cuadros = [con_pies(rig, a, cuadro_de(rig, p, r))
               for a, p, r in zip(pedido["arriba"], pedido["pies"], pedido["rodillas"])]
    pico = max((punta(q) - punta(p)).length * FPS for p, q in zip(logradas, logradas[1:]))
    return cuadros, falta, logradas, final, pico


def resolver_tajo(rig, cuerpo, agarre, direccion):
    """Las claves de un tajo resueltas; empieza en la neutral de su lado (la del derecho, o en espejo)."""
    partes, lado = TAJOS[direccion], LADOS[direccion]
    inicio = ("neutral", lado["neutral"], {}, 0, "suave", 0.0, 0.0)
    alzar = claves_resueltas(rig, cuerpo, agarre, lado, [inicio] + partes["alzar"])
    return dict(alzar=alzar, alzada=alzar[-1], partes=partes, lado=lado,
                golpe=[alzar[-1]] + claves_resueltas(rig, cuerpo, agarre, lado, partes["golpe"]),
                frenado=claves_resueltas(rig, cuerpo, agarre, lado, partes["frenado"]),
                vuelta=claves_resueltas(rig, cuerpo, agarre, lado, partes["fin"]))


def sostenida(rig, cuerpo, agarre, alzada):
    """El cuerpo y la espada de la carga como los deja el primer cuadro del commit: el codo ya doblado."""
    cuadro = torso(rig, cuerpo, alzada["adelante"], alzada["giro"])
    return cuadro, codo_doblado(rig, cuadro, agarre, alzada["espada"], alzada["codo"], alzada["lado"]["codo"])


def hacia_la_carga(rig, cuerpo, agarre, otra):
    """La carga `otra` (la del otro tajo) como clave final del fin encadenado: la espada donde la deja su codo doblado
    (así el encadenado termina justo donde empieza el otro commit) y el pie de atrás de ese lado vuelve con un paso."""
    _, espada = sostenida(rig, cuerpo, agarre, otra)
    return dict(otra, espada=espada, codo=0.0, traba=0.0, cuadros=CADENA_CUADROS, ritmo="suave",
                alza={otra["lado"]["atras"]: (CADENA_ALZA, PIE_PRIMERO),
                      OTRO_PIE[otra["lado"]["atras"]]: (CADENA_AJUSTE, PIE_SEGUNDO)})


def tajos(rig, cuerpo, guardia, espada_guardia, agarre):
    """Escribe los clips de cada tajo; devuelve el informe y, por dirección, lo que `transiciones` necesita para las
    cadenas a los otros ataques: cuerpo y espada al final del `release` y en la carga, y los cuadros de la carga."""
    informe, extremos = {}, {}
    resueltos = {direccion: resolver_tajo(rig, cuerpo, agarre, direccion) for direccion in TAJOS}
    for direccion, t in resueltos.items():
        alzar, alzada, golpe, frenado, vuelta, partes = (t[k] for k in ("alzar", "alzada", "golpe", "frenado",
                                                                          "vuelta", "partes"))
        def escribir(clip, cuadros, falta):
            U["escribir"](rig, clip, cuadros)
            informe[clip + "_falta_m"] = falta

        cuadros, falta, _, _, _ = recorrer(rig, cuerpo, agarre, alzar)
        informe[nombre_ataque(direccion) + "_windup_falta_m"] = falta
        alzando, cuadros_carga = cuadros, len(cuadros) - 1
        golpeando, falta, espadas, sigue, pico = recorrer(
            rig, cuerpo, agarre, golpe, True, despues=frenado[0]["espada"][0], rapidez=rapidez_golpe(partes["subida"]),
            n=partes["golpe_cuadros"])
        informe[nombre_ataque(direccion) + "_punta_m_s"] = round(pico, 1)
        informe[nombre_ataque(direccion) + "_release_falta_m"] = falta
        seguimiento = dict(golpe[-1], espada=espadas[-1])
        hasta_remate, falta_a, en_remate, *_ = recorrer(
            rig, cuerpo, agarre, [seguimiento] + frenado, antes=golpe[-2]["espada"][0],
            despues=vuelta[0]["espada"][0], rapidez=frena, rapidez_inicial=sigue)
        remate = dict(frenado[-1], espada=en_remate[-1])
        desde_remate = dict(antes=frenado[-2]["espada"][0])
        de_vuelta, falta_b, *_ = recorrer(rig, cuerpo, agarre, [remate] + vuelta, **desde_remate)
        informe[nombre_ataque(direccion) + "_recover_falta_m"] = max(falta_a, falta_b)
        escribir_por_fases(rig, nombre_ataque(direccion), [
            ("windup", alzando), ("release", golpeando), ("recover", hasta_remate + de_vuelta[1:])])
        carga = hacia_la_carga(rig, cuerpo, agarre, resueltos[OTRO[direccion]]["alzada"])
        a_la_carga, falta_c, *_ = recorrer(rig, cuerpo, agarre, [remate, carga], **desde_remate)
        escribir(nombre_cadena(direccion, OTRO[direccion]), hasta_remate + a_la_carga[1:], max(falta_a, falta_c))
        cuerpo_alzado, espada = sostenida(rig, cuerpo, agarre, alzada)
        vuelta_viva, falta = con_vida(rig, cuerpo_alzado, espada, guardia, agarre)
        pies = cuadro_de(rig, alzada["pies"], t["lado"]["rodillas"])
        escribir(nombre_espera(nombre_ataque(direccion)), [con_pies(rig, c, pies) for c in vuelta_viva], falta)
        en_mano = [espada_de(rig, c, agarre) for c in golpeando]
        informe[nombre_rebote(direccion)] = rebote(rig, direccion, golpeando, en_mano, 0, len(golpeando) - 1, cuerpo,
                                                   espada_guardia, agarre)
        extremos[direccion] = (copia(golpeando[-1]), en_mano[-1], copia(golpeando[0]), en_mano[0], cuadros_carga)
    return informe, extremos
