"""El trote en pendiente, hecho con el trote elegido: 15 y 30 grados, cuesta arriba y cuesta abajo.

Una sola cuenta del ángulo (`pendiente`, + cuesta arriba) y una sola tabla de estilo (`ESTILO`), continua: a 0 grados sale el trote. Mismos cuadros y
misma fase de apoyo que el trote, así el juego mezcla entre vecinos. Los arranques y las frenadas en pendiente salen de la misma cuenta
(`pendientes_extremos.py`). La pose se resuelve sobre el plano inclinado (la real) y se guarda **aplanada**,
porque el juego le suma a cada pie el alto del suelo que tiene debajo:

- `Root` sólo avanza en horizontal; su avance por ciclo es la velocidad horizontal del clip.
- a cada pie se le resta el alto del plano (respecto de `Root`) y la inclinación, girando sobre la punta, que es lo que queda quieto al apoyar, o
  sobre el tobillo cuando llega de talón. El juego deshace justo eso (`real`).
- cadera, tronco, brazos y cabeza quedan como en la pose real; las piernas se resuelven de nuevo.
- salen del trote ya pasado por `plantar.py` y no vuelven a pasar: el pie quieto es el repuesto sobre el plano, no el guardado.

De dónde salen los signos de la tabla (las cantidades son de estilo: un goblin exagera y el juego pide pasos cortos):

| Carrera en pendiente | Dato | Fuente |
|---|---|---|
| Cuesta arriba, 7 % a 4,2 m/s | zancada -4 %, vuelo -14 %, cadencia +5 % | Padulo 2013, en la revisión Front. Bioeng. 2025 (PMC12592170) |
| Cuesta arriba | pisa con el mediopié o la punta, más flexión de cadera | Vernillo 2017 (doi 10.1007/s40279-016-0605-y); Gottschall y Kram 2005 |
| Cuesta abajo | pisa con el talón, tronco más erguido | Vernillo 2017; French 2018 (doi 10.1016/j.ptsp.2018.09.010, ±6°) |
| Cuesta abajo, -10° | más flexión de rodilla en el apoyo que en llano | Front. Sports Act. Living 2021 (doi 10.3389/fspor.2021.682401) |
"""
import math

import numpy as np

from doblar import ARRIBA, FRENTE, LADO, giro, marco, mover, sstep, suave

CLIPS = {"jog-uphill-loop": 15, "jog-uphill-steep-loop": 30, "jog-downhill-loop": -15, "jog-downhill-steep-loop": -30}
ANGULOS = (-30, -15, 0, 15, 30)
# Una columna por ángulo de `ANGULOS`. Grados y metros; lo demás, factores sobre el trote.
ESTILO = dict(
    velocidad=(0.80, 1.00, 1.0, 0.85, 0.65),      # avance horizontal por ciclo
    adelanta=(-0.03, -0.01, 0.0, -0.07, -0.12),   # cuánto se corre el paso hacia delante (-) respecto del cuerpo
    abre=(0.022, 0.012, 0.0, 0.004, 0.010),       # cada pie hacia afuera
    pisada=(28.0, 21.0, 0.0, -18.0, -24.0),       # punta arriba (+, talón primero) o abajo (-, antepié) al llegar
    empuje=(-18.0, -10.0, 0.0, 8.0, 13.0),           # talón más arriba al soltar
    alarga=(0.028, 0.030, 0.0, 0.0, 0.0),         # el pie que viene se adelanta de más antes de pisar
    recoge=(0.48, 0.70, 1.0, 0.95, 0.90),         # alto del talón que queda atrás al volar
    rodilla=(0.0, 0.0, 0.0, 0.045, 0.075),        # alto de más del pie que viene adelante
    inclina=(-24.0, -16.0, 0.0, 10.0, 18.0),      # tronco hacia delante (+), repartido de la cadera al pecho
    mirada=(-10.0, -6.0, 0.0, 7.0, 12.0),         # la cara hacia arriba (+) o abajo (-)
    cadera=(-0.022, -0.030, 0.0, -0.008, -0.015), # alto de la cadera
    atras=(0.020, 0.018, 0.0, 0.0, 0.0),          # cadera hacia atrás
    alcance=(0.955, 0.960, 0.985, 0.985, 0.985),  # parte de la pierna que se estira como mucho: cuesta abajo llega doblada
    sigue=(0.22, 0.20, 0.0, 0.25, 0.25),          # parte del sube o baja del pie apoyado que la cadera acompaña
    rebote=(0.65, 0.80, 1.0, 0.90, 0.80),         # parte del sube y baja del trote
    absorbe=(0.015, 0.012, 0.0, 0.0, 0.0),        # cadera de más que baja al recibir
    vaiven=(0.80, 0.88, 1.0, 1.28, 1.50),         # recorrido de los brazos
    codo=(-8.0, -4.0, 0.0, 11.0, 20.0),           # codo más doblado
    alas=(28.0, 19.0, 0.0, 2.0, 5.0),             # brazos abiertos para el equilibrio
    torsion=(1.15, 1.08, 1.0, 1.22, 1.40),        # giro del pecho del trote
)
INCLINA = {"Hips": 0.45, "Spine": 0.30, "Chest": 0.25}      # parte del tronco que pone cada hueso
MIRA = {"Neck": 0.45, "Head": 0.55}
COMPENSA = 0.55                # parte de la inclinación que los brazos no acompañan: braceando cerca de la vertical
TALON = 0.060                  # metros del tobillo al talón, hacia atrás
ENTRA = (0.50, 0.28)           # de cuándo a cuándo entra esa corrección, en fracción de ciclo antes de tener la suela abajo
TODO_APOYADO = 0.13            # fracción de ciclo desde que la punta pisa hasta que toda la suela está abajo
PUNTA_ARRIBA = 0.030           # metros que la punta va más alta que el talón para contar como llegada de talón (`heel_lift_range_m` del taller)


def curva(valores, grados):
    """Entre las columnas de la tabla, una cúbica que no se pasa de largo: la mezcla de dos vecinos queda en medio."""
    x, y = np.array(ANGULOS, float), np.array(valores, float)
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.r_[d[0], [0.0 if a * b <= 0 else 2 / (1 / a + 1 / b) for a, b in zip(d[:-1], d[1:])], d[-1]]
    i = int(np.clip(np.searchsorted(x, grados, "right") - 1, 0, len(x) - 2))
    s = (grados - x[i]) / h[i]
    return float((2 * s ** 3 - 3 * s * s + 1) * y[i] + (s ** 3 - 2 * s * s + s) * h[i] * m[i]
                 + (3 * s * s - 2 * s ** 3) * y[i + 1] + (s ** 3 - s * s) * h[i] * m[i + 1])


def campana(fase, centro, ancho, despues=None):
    """1 en `centro` y 0 a `ancho` de él, en fracciones de ciclo. Con `despues`, ese es el ancho de la bajada."""
    d = (fase - centro + 0.5) % 1.0 - 0.5
    ancho = despues if despues and d > 0 else ancho
    return 0.5 + 0.5 * math.cos(math.pi * d / ancho) if abs(d) < ancho else 0.0


def cabeceo(grados):
    """Giro que sube la punta (o la cara) `grados`."""
    return giro(LADO, -math.radians(grados))


class Pie:
    """Un pie de un cuadro, visto desde `Root`: tobillo, punta y cuánto están girados desde el reposo."""

    def __init__(self, marcha, lado, k):
        pie, dedos = (marcha.cuadro(lado + h, k) for h in ("Foot", "Toes"))
        self.tobillo, self.punta = pie[:3, 3].copy(), dedos[:3, 3].copy()
        self.D, self.Dd = (m[:3, :3] @ marcha.reposo[lado + h][:3, :3].T for m, h in ((pie, "Foot"), (dedos, "Toes")))
        self.alto = marcha.reposo[lado + "Foot"][2, 3], marcha.reposo[lado + "Toes"][2, 3]

    def talon(self):
        return self.tobillo + self.D @ np.array([0.0, TALON, -self.alto[0]])

    def bajo(self):
        """Lo más bajo de la suela."""
        yema = self.punta + self.Dd @ np.array([0.0, -0.065, -self.alto[1]])
        bola = self.punta + self.Dd @ np.array([0.0, 0.0, -self.alto[1]])
        return min(self.talon()[2], yema[2], bola[2])

    def talona(self):
        """0 si manda la punta, 1 si llega de talón: la misma cuenta con que el juego elige desde dónde apoyar el pie."""
        return min(max(((self.punta[2] - self.alto[1]) - (self.tobillo[2] - self.alto[0])) / PUNTA_ARRIBA, 0.0), 1.0)

    def corre(self, d):
        self.tobillo, self.punta = self.tobillo + d, self.punta + d

    def matrices(self, marcha, lado):
        fuera = {}
        for h, D, q in (("Foot", self.D, self.tobillo), ("Toes", self.Dd, self.punta)):
            m = np.eye(4)
            m[:3, :3], m[:3, 3] = D @ marcha.reposo[lado + h][:3, :3], q
            fuera[lado + h] = m
        return fuera


def forma(p, fase, grados, E, x, y):
    """Lo propio del paso en un pie, según en qué va (`fase`, en ciclos desde que pisa): talón, punta, recogida y rodilla; después se lo corre `x` de
    costado e `y` adelante o atrás. Cambia `p` y devuelve cuánto quedó hundido, que es lo que hay que subirlo."""
    antes = p.bajo()
    sube = (max(p.tobillo[2] - p.alto[0], 0.0) * (E["recoge"] - 1) * campana(fase, 0.47, 0.28)
            + E["rodilla"] * campana(fase, 0.72, 0.28))
    # al soltar: más talón arriba, o menos del que trae el trote (nunca por debajo de plano); gira sobre la punta
    empuja = E["empuje"] * campana(fase, 0.27, 0.25)
    if empuja < 0:
        empuja = -min(-empuja, 0.6 * max(talon_arriba(p), 0.0))
    empina(p, empuja)
    cabecea = E["pisada"] * campana(fase, -0.07, 0.27, 0.20)
    # punta arriba gira sobre el talón, que es lo que toca; talón arriba, sobre la punta, con los dedos en el suelo
    atras = sstep((cabecea + 4) / 8)
    eje = p.punta + (p.talon() - p.punta) * atras
    R = cabeceo(cabecea)
    p.tobillo, p.punta = eje + R @ (p.tobillo - eje), eje + R @ (p.punta - eje)
    p.D, p.Dd = R @ p.D, cabeceo(cabecea * atras) @ p.Dd
    p.corre(np.array([x, y - E["alarga"] * campana(fase, 0.79, 0.19),
                      sube + (p.alto[1] + (p.alto[0] - p.alto[1]) * p.talona()) * (1 / math.cos(math.radians(grados)) - 1)]))
    return max(0.0, min(antes, 0.0) - p.bajo())


def talon_arriba(p):
    """Grados que el pie va con el talón arriba."""
    return -math.degrees(math.asin(np.clip((p.D @ np.array([0.0, -1.0, 0.0]))[2], -1.0, 1.0)))


def empina(p, grados):
    """Sube el talón `grados`, girando sobre la punta; los dedos no se mueven."""
    R = cabeceo(-grados)
    p.tobillo, p.D = p.punta + R @ (p.tobillo - p.punta), R @ p.D


def pies(marcha, grados, E):
    """Los pies de todo el ciclo en coordenadas del plano (alto sobre él): lo que se guarda."""
    n = marcha.n
    pisa = {"Left": marcha.apoyos["Left"][0], "Right": marcha.apoyos["Left"][0] + n // 2}
    # el centro del apoyo: alrededor de él se acorta el paso, así el pie apoyado retrocede a la velocidad nueva
    centro = np.mean([marcha.cuadro(l + "Toes", k)[1, 3] for l in pisa for k in range(marcha.apoyos[l][0], marcha.apoyos[l][1] + 1)])
    fuera, talones = {}, {}
    for lado, propio in (("Left", 1), ("Right", -1)):
        hechos, falta = [], []
        for k in range(n):
            p = Pie(marcha, lado, k)
            y = marcha.cuadro(lado + "Toes", k)[1, 3]
            falta.append(forma(p, ((k - pisa[lado]) / n) % 1.0, grados, E, E["abre"] * propio,
                               (centro - y) * (1 - E["velocidad"]) + E["adelanta"]))
            hechos.append(p)
        for p, f in zip(hechos, suave(falta + falta[:1], True, 2)):
            p.corre(np.array([0.0, 0.0, f]))
        talones[lado] = clava_talon(hechos, pisa[lado], grados, n, lambda k: k % n)
        fuera[lado] = hechos
    return fuera, pisa, centro, talones


def clava_talon(hechos, pisa, grados, n, cual, fuera=(None, None)):
    """Mientras llega de talón, que el talón no patine sobre el plano: al reponer el pie, el que gira sobre la punta lo correría.

    `n`: cuadros del ciclo. `cual`: el índice en `hechos` del cuadro pedido, o nada si cae fuera. Devuelve (lo que el talón se corre al reponer el
    pie ya apoyado, cuánto llega de talón); `fuera` los da hechos para cuando sus cuadros caen fuera."""
    sobre, llega = fuera
    plano = pisa + round(TODO_APOYADO * n)          # ya con toda la suela abajo: de ahí no se mueve nada
    if cual(plano) is not None:
        ref = hechos[cual(plano)]
        sobre = real(ref, grados).talon()[1] - ref.talon()[1]
    desde = plano - round(ENTRA[0] * n)
    if cual(pisa) is not None:
        llega = hechos[cual(pisa)].talona()          # 1 si pisa de talón; de punta no hay nada que clavar
    for k in range(desde, plano):
        if cual(k) is None:
            continue
        p = hechos[cual(k)]
        peso = sstep((k - desde) / (ENTRA[1] * n)) * llega
        p.corre(np.array([0.0, (sobre - real(p, grados).talon()[1] + p.talon()[1]) * peso, 0.0]))
    return sobre, llega


def real(p, grados):
    """El pie sobre el plano inclinado, como lo repone el juego: sube el alto del suelo y se inclina, girando sobre la punta, que es lo que queda
    quieto al apoyar, o sobre el tobillo cuando llega de talón."""
    R = cabeceo(grados)
    alto = lambda punto: np.array([0.0, 0.0, -punto[1] * math.tan(math.radians(grados))])
    desde_punta = p.punta + alto(p.punta) - R @ (p.punta - p.tobillo)
    q = Pie.__new__(Pie)
    q.alto = p.alto
    q.tobillo = desde_punta + (p.tobillo + alto(p.tobillo) - desde_punta) * p.talona()
    q.punta = q.tobillo + R @ (p.punta - p.tobillo)
    q.D, q.Dd = R @ p.D, R @ p.Dd
    return q


def sagital(v):
    return math.atan2(v[1], -v[2])


def guinada(marcha, k):
    frente = marcha.cuadro("Chest", k)[:3, :3] @ marcha.reposo["Chest"][:3, :3].T @ np.array([0.0, -1.0, 0.0])
    return math.atan2(frente[0], -frente[1])


def cuerpo(marcha, X, k, fase, E, medias, sube):
    """Tronco, cabeza y brazos del cuadro `k` de `marcha`, que va en `fase` del ciclo (desde que pisa el izquierdo)."""
    cadera = marcha.cuadro("Hips", k)[:3, 3]
    recibe = campana(fase, 0.11, 0.19) + campana(fase, 0.61, 0.19)
    corre = np.array([0.0, E["atras"], E["cadera"] + (E["rebote"] - 1) * (cadera[2] - medias["alto"]) - E["absorbe"] * recibe
                     + sube * math.sin(4 * math.pi * (fase - 0.125))])
    torsion = (E["torsion"] - 1) * (guinada(marcha, k) - medias["guinada"])
    for hueso, parte in INCLINA.items():
        R = cabeceo(-E["inclina"] * parte)
        if hueso == "Chest":
            R = giro(ARRIBA, torsion) @ R
        mover(X, marcha.padres, hueso, R, corre if hueso == "Hips" else (0.0, 0.0, 0.0))
    for hueso, parte in MIRA.items():
        mover(X, marcha.padres, hueso, giro(ARRIBA, -torsion * 0.5) @ cabeceo((E["inclina"] + E["mirada"]) * parte))
    for lado, propio in (("Left", 1), ("Right", -1)):
        hombro, codo, mano = (lado + h for h in ("UpperArm", "LowerArm", "Hand"))
        vaiven = (E["vaiven"] - 1) * (sagital(marcha.cuadro(codo, k)[:3, 3] - marcha.cuadro(hombro, k)[:3, 3]) - medias[lado])
        a, b = X[codo][:3, 3] - X[hombro][:3, 3], X[mano][:3, 3] - X[codo][:3, 3]
        eje = np.cross(a, b)
        if np.linalg.norm(eje) > 1e-6:
            mover(X, marcha.padres, codo, giro(eje / np.linalg.norm(eje), math.radians(E["codo"])))
        mover(X, marcha.padres, hombro, giro(FRENTE, -math.radians(E["alas"]) * propio)
              @ giro(LADO, vaiven - math.radians(E["inclina"] * COMPENSA)))


def arco_corto(a, b):
    v, c = np.cross(a, b), a @ b
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def pierna(marcha, X, lado, k):
    """Muslo y canilla desde la cadera de `X` hasta su tobillo, con la rodilla hacia donde iba en el trote."""
    muslo, canilla, tobillo = (lado + h for h in ("UpperLeg", "LowerLeg", "Foot"))
    A, B, D = (marcha.cuadro(h, k) for h in (muslo, canilla, tobillo))
    l1, l2 = np.linalg.norm(B[:3, 3] - A[:3, 3]), np.linalg.norm(D[:3, 3] - B[:3, 3])
    eje = (D[:3, 3] - A[:3, 3]) / np.linalg.norm(D[:3, 3] - A[:3, 3])
    saca = (B[:3, 3] - A[:3, 3]) - eje * ((B[:3, 3] - A[:3, 3]) @ eje)
    saca = saca / np.linalg.norm(saca)
    p, q = X[muslo][:3, 3], X[tobillo][:3, 3]
    d = min(np.linalg.norm(q - p), 0.9995 * (l1 + l2))
    n = (q - p) / np.linalg.norm(q - p)
    frente = arco_corto(eje, n) @ saca
    frente = frente - n * (frente @ n)
    frente /= np.linalg.norm(frente)
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    rodilla = p + n * x + frente * math.sqrt(max(l1 * l1 - x * x, 0.0))
    lleva = marco(n, frente) @ marco(eje, saca).T
    for h, M, de, a in ((muslo, A, p, rodilla), (canilla, B, rodilla, p + n * d)):
        hijo = (B if h == muslo else D)[:3, 3] - M[:3, 3]
        gira = lleva @ M[:3, :3]
        # lo que falte para apuntar a la articulación siguiente (con los largos del trote): en el trote mismo, nada
        X[h][:3, :3], X[h][:3, 3] = arco_corto(lleva @ hijo / np.linalg.norm(hijo), (a - de) / np.linalg.norm(a - de)) @ gira, de


def falta_cadera(marcha, X, lado, k, tobillo, alcance):
    """Metros que hay que bajar la cadera para que la pierna llegue a `tobillo`, sin estirarse más que `alcance` (o que en el trote)."""
    A, B, D = (marcha.cuadro(lado + h, k)[:3, 3] for h in ("UpperLeg", "LowerLeg", "Foot"))
    largo = np.linalg.norm(B - A) + np.linalg.norm(D - B)
    tope = largo * max(alcance, np.linalg.norm(D - A) / largo)
    v = X[lado + "UpperLeg"][:3, 3] - tobillo
    return max(0.0, v[2] - math.sqrt(max(tope ** 2 - v[0] ** 2 - v[1] ** 2, 0.0)))


def promedios(marcha):
    """Lo que el trote tiene en promedio y alrededor de lo cual se exagera: alto de la cadera, giro del pecho y dirección de cada brazo."""
    n = marcha.n
    medias = dict(alto=np.mean([marcha.cuadro("Hips", k)[2, 3] for k in range(n)]), guinada=np.mean([guinada(marcha, k) for k in range(n)]))
    for lado in ("Left", "Right"):
        medias[lado] = np.mean([sagital(marcha.cuadro(lado + "LowerArm", k)[:3, 3] - marcha.cuadro(lado + "UpperArm", k)[:3, 3])
                                for k in range(n)])
    return medias


def pendiente(marcha, grados):
    """El ciclo a `grados` de pendiente (+ cuesta arriba).

    Devuelve dict(plano, real: {hueso: matrices desde Root}, raiz: matrices de Root, baja: lo que la cadera cedió para alcanzar, E: su estilo)."""
    E = {k: curva(v, grados) for k, v in ESTILO.items()}
    n = marcha.n
    planos, pisa, centro, talones = pies(marcha, grados, E)
    reales = {lado: [real(p, grados) for p in v] for lado, v in planos.items()}
    medias = promedios(marcha)
    # visto desde `Root`, el pie apoyado sube cuesta abajo y baja cuesta arriba: la cadera lo acompaña en parte (medio apoyo, 4/32 de ciclo)
    sube = -math.tan(math.radians(grados)) * marcha.v * E["velocidad"] * n / 8 * E["sigue"]
    todo, falta = [], []
    for k in range(n):
        X = {h: marcha.cuadro(h, k).copy() for h in marcha.G}
        cuerpo(marcha, X, k, ((k - pisa["Left"]) / n) % 1.0, E, medias, sube)
        todo.append(X)
        # la misma cadera sirve a las dos poses: llega al pie sobre el plano y al pie aplanado
        falta.append(max(falta_cadera(marcha, X, lado, k, v[lado][k].tobillo, E["alcance"]) for lado in planos for v in (planos, reales)))
    baja = suave(falta + falta[:1], True, 4)
    fuera = dict(plano=[], real=[])
    for k in range(n):
        X = todo[k]
        for m in X.values():
            m[2, 3] -= baja[k]
        for nombre, de in (("plano", planos), ("real", reales)):
            Y = {h: m.copy() for h, m in X.items()}
            for lado in ("Left", "Right"):
                Y.update(de[lado][k].matrices(marcha, lado))
                pierna(marcha, Y, lado, k)
            fuera[nombre].append(Y)
    v = marcha.v * E["velocidad"]
    raiz = []
    for k in range(n + 1):
        C = np.eye(4)
        C[1, 3] = -v * k
        raiz.append(C)
    return dict({nombre: {h: [X[h] for X in c] + [c[0][h]] for h in marcha.G} for nombre, c in fuera.items()}, raiz=raiz, baja=baja, E=E, centro=centro, talones=talones)


def aplanado(clip):
    """Si el clip es de pendiente: ya viene clavado y aplanado."""
    return any(p in ("uphill", "downhill") for p in clip.split("-"))


def trote(ob):
    """El trote elegido tal como sale exportado, ya pasado por `plantar.py`: así a 0 grados esto es `jog-loop`."""
    import bpy
    from mathutils import Matrix
    import doblar
    import plantar
    import trote as T
    elegida, espejo = T.correccion("jog-loop")
    marcha = T.marcha(ob, elegida or bpy.data.actions["jog-loop"])
    copia = bpy.data.actions["jog-loop"].copy()
    copia.name = "pendientes-fuente-loop"          # `plantar.py` mira el `-loop`
    if elegida:
        T.poner(ob, copia, elegida, espejo)
    T.M.activar(ob, False)                         # `plantar.py` lee los huesos del juego, no las manijas
    plantar.plantar(ob, [copia.name])
    T.poses.mostrar(ob, copia)
    G = T.poses.muestrear(ob, list(marcha.G), range(marcha.n + 1))
    bpy.data.actions.remove(copia)
    vista = {h: [np.array(Matrix.Translation((0, marcha.v * k, 0)) @ m) for k, m in enumerate(v)] for h, v in G.items()}
    return doblar.Marcha(vista, marcha.padres, marcha.reposo, marcha.v * marcha.n)


def hacer(ob):
    """{nombre: (vista, raiz)}, como los otros módulos de `trote.APARTE`: la pose aplanada, con las piernas resueltas."""
    import bpy
    import trote as T
    if not hasattr(bpy.types.Action, "golpe_poses"):
        T.corregir_animaciones.register()
    T.M.usar(ob)
    marcha = trote(ob)
    fuera = {}
    for nombre, grados in CLIPS.items():
        hecho = pendiente(marcha, grados)
        fuera[nombre] = hecho["plano"], hecho["raiz"]
        print("PENDIENTE %-26s %+3d°  %.2f m/s  cadera cede %.1f cm" % (nombre, grados, hecho["E"]["velocidad"] * marcha.v * 60,
                                                                       max(hecho["baja"]) * 100))
    return fuera
