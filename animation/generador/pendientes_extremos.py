"""Arrancar y frenar en pendiente, hechos con los arranques y frenadas rectos y con la misma cuenta que el trote en pendiente (`pendientes.py`).

Por cada clip plano de `EXTREMOS` salen `<clip>-uphill`, `-uphill-steep`, `-downhill` y `-downhill-steep` (el `-r`, al final del nombre). Mismos
cuadros y misma fase de apoyo que el plano, así el juego mezcla entre vecinos, y el mismo contrato: la pose se resuelve sobre el plano inclinado y
se guarda aplanada. A 0 grados sale el clip plano.

- El estilo del trote en pendiente entra con la velocidad del cuerpo (`peso`): nada en el reposo, entero en el trote. Así la punta que empalma con
  el trote es la del trote en pendiente, en pose y en velocidad.
- Lo propio de arrancar y de frenar (`PROPIO`) va con lo que la velocidad cambia (`empuje`): cero en las dos puntas.
- En el reposo: suelas en el plano, cuerpo vertical y la cadera sólo tan abajo como pida la pierna de más abajo.
- Una pierna apoyada que no alcanza primero levanta el talón, empujando desde la punta, y sólo si todavía no llega baja la cadera.

De dónde salen los signos de `PROPIO`: cuesta arriba se arranca echado hacia la loma, empujando con el antepié y a pasos cortos, y se frena poco
porque la gravedad ayuda; cuesta abajo se arranca dejándose caer de a poco y se frena sentándose atrás, con el tronco derecho y de talón.
"""
import math

import numpy as np

import pendientes as P
from doblar import mover, sstep, suave5

# clip plano: qué extremo tiene contra el trote ("arranque": termina en él; "frenada": empieza en él)
EXTREMOS = {"jog-start": "arranque", "jog-start-r": "arranque", "jog-stop": "frenada", "jog-stop-r": "frenada"}
PENDIENTES = {c.removeprefix("jog-").removesuffix("-loop"): g for c, g in P.CLIPS.items()}
# Lo que se suma al estilo en pleno arranque o frenada. Una columna por ángulo de `pendientes.ANGULOS`; las claves de `pendientes.ESTILO`, más
# `paso` (factor del avance) y `suelo` (parte en que la cadera sigue la altura del suelo que tiene debajo).
PROPIO = dict(
    arranque=dict(
        inclina=(9.0, 6.0, 0.0, 6.0, 12.0),
        atras=(-0.020, -0.012, 0.0, -0.020, -0.035),
        cadera=(0.0, 0.0, 0.0, 0.015, 0.028),
        empuje=(0.0, 0.0, 0.0, 12.0, 20.0),
        paso=(-0.05, -0.03, 0.0, -0.10, -0.18),
        alas=(4.0, 3.0, 0.0, 3.0, 6.0),
        suelo=(0.5, 0.5, 0.0, 0.2, 0.2),
    ),
    frenada=dict(
        inclina=(-9.0, -6.0, 0.0, 5.0, 9.0),
        atras=(0.015, 0.010, 0.0, -0.060, -0.100),
        cadera=(-0.004, -0.003, 0.0, 0.035, 0.060),
        pisada=(16.0, 11.0, 0.0, 0.0, 0.0),
        paso=(-0.05, -0.03, 0.0, -0.05, -0.08),
        alas=(7.0, 5.0, 0.0, 2.0, 4.0),
        suelo=(1.0, 1.0, 0.0, 0.2, 0.2),
    ),
)
SOLO_PROPIO = ("paso", "suelo")
TALON_MAX = 55.0                  # grados de talón arriba con que, como mucho, un pie apoyado empuja para alcanzar
RESORTE = 2.6                     # Hz con que el cuerpo responde a lo que la velocidad cambia
ENTRA, SALE = 4, 7                # cuadros en que lo propio entra y sale
APOYA, QUIETA = 0.020, 0.020      # metros sobre su altura y metros por cuadro: más abajo y más lenta, la punta apoya
RELOJ = 5                         # cuadros junto al trote en que manda el reloj del trote
UNE = 8                           # cuadros en que la cadera llega a la altura que tiene en la punta
PLANTA = 0.13                     # fase, en ciclos desde que pisa, en que un pie en reposo no cabecea
NEUTRO = {k: P.curva(v, 0.0) for k, v in P.ESTILO.items()}


def nombre(plano, pendiente):
    otro = "-r" if plano.endswith("-r") else ""
    return "%s-%s%s" % (plano.removesuffix("-r"), pendiente, otro)


class Tramo:
    """Un clip que no cierra: como `doblar.Marcha` para lo que `pendientes` lee de ella."""

    def __init__(self, G, raiz, marcha):
        self.G = {h: np.array(v) for h, v in G.items()}
        self.raiz = np.array([m[:3, 3] for m in raiz])
        self.padres, self.reposo = marcha.padres, marcha.reposo
        self.largo = len(self.raiz)

    def cuadro(self, hueso, k):
        return self.G[hueso][min(max(k, 0), self.largo - 1)]


def reloj(marcha, clip, k):
    """El cuadro del trote que más se parece al cuadro `k` del clip, por las piernas."""
    huesos = [l + h for l in ("Left", "Right") for h in ("LowerLeg", "Foot", "Toes")]
    lejos = [max(np.linalg.norm(clip.cuadro(h, k)[:3, 3] - marcha.cuadro(h, q)[:3, 3]) for h in huesos) for q in range(marcha.n)]
    return int(np.argmin(lejos))


def apoyos(clip, lado):
    """[(primer cuadro, último)] en que la punta está abajo y quieta en el mundo."""
    punta = clip.G[lado + "Toes"][:, :3, 3] + clip.raiz
    suelo = clip.reposo[lado + "Toes"][2, 3] + APOYA
    fuera = []
    for k in range(clip.largo - 1):
        if max(punta[k, 2], punta[k + 1, 2]) < suelo and np.linalg.norm((punta[k + 1] - punta[k])[:2]) < QUIETA:
            if fuera and fuera[-1][1] == k:
                fuera[-1] = (fuera[-1][0], k + 1)
            else:
                fuera.append((k, k + 1))
    return fuera


def fases(marcha, clip, lado, tramos, junto, q):
    """Por cuadro, en qué va el pie, en ciclos desde que pisa (sin dar la vuelta). `junto`: el cuadro que empalma con el trote, y es su cuadro `q`.
    Cada apoyo empieza en una fase entera y suelta donde suelta en el trote; junto al trote manda su reloj."""
    n, T = marcha.n, clip.largo - 1
    suelta = (marcha.apoyos["Left"][1] - marcha.apoyos["Left"][0]) / n
    pisa = marcha.apoyos["Left"][0] + (n // 2 if lado == "Right" else 0)
    hacia = -1 if junto else 1                       # del empalme hacia dentro del clip
    anclas = {junto + hacia * i: ((q + hacia * i - pisa) / n) for i in (0, RELOJ)}
    eventos = sorted([(a, 0.0) for a, _ in tramos if a > 0] + [(b, suelta) for _, b in tramos if b < T])
    cerca = junto + hacia * RELOJ
    for k, fase in sorted(eventos, reverse=junto > 0):
        if (k - cerca) * hacia <= 2:
            continue
        # la fase más cercana a la ya puesta con esta fracción, en el sentido en que se va
        vecina = anclas[(max if hacia > 0 else min)(anclas)]
        vuelta = math.floor(vecina - fase) + 1 if hacia > 0 else math.ceil(vecina - fase) - 1
        anclas[k] = fase + vuelta
    x = sorted(anclas)
    fuera = np.interp(np.arange(T + 1), x, [anclas[k] for k in x])
    # lejos del trote, el pie está en reposo: apoyado desde antes, o ya plantado para siempre
    for k in range(T + 1):
        if k > x[-1]:
            fuera[k] = min(anclas[x[-1]] + (k - x[-1]) / n, math.floor(anclas[x[-1]]) + max(PLANTA, anclas[x[-1]] % 1.0))
        elif k < x[0]:
            fuera[k] = max(anclas[x[0]] - (x[0] - k) / n, math.floor(anclas[x[0]]) + min(PLANTA, anclas[x[0]] % 1.0))
    return fuera


def pesos(marcha, clip, junto):
    """(peso, empuje) por cuadro. `peso`: la velocidad del cuerpo contra la del trote, 0 en el reposo y 1 en el empalme. `empuje`: lo que esa
    velocidad cambia, visto con un resorte sin rebote; 0 en las dos puntas y 1 en lo más fuerte."""
    T = clip.largo - 1
    anda = np.linalg.norm(np.diff(clip.raiz[:, :2], axis=0), axis=1) / marcha.v
    v = np.r_[anda[0], (anda[1:] + anda[:-1]) / 2, anda[-1]]
    sube = v if junto else v[::-1]
    reposo, trote = sube[0], sube[-1]
    sube = np.maximum.accumulate(np.clip((sube - reposo) / (trote - reposo), 0.0, 1.0))
    peso = sube if junto else sube[::-1]
    cambia = np.abs(np.r_[0.0, np.diff(peso)])
    w, x, dx, empuje = 2 * math.pi * RESORTE / 60.0, 0.0, 0.0, []
    for c in cambia:
        for _ in range(4):
            dx += (w * w * (c - x) - 2 * w * dx) / 4
            x += dx / 4
        empuje.append(x)
    k = np.arange(T + 1)
    empuje = np.array(empuje) / max(empuje) * [sstep(i / ENTRA) * sstep((T - i) / SALE) for i in k]
    return peso, empuje


def estilos(tipo, grados, peso, empuje):
    """El estilo de cada cuadro."""
    entero = {k: P.curva(v, grados) for k, v in P.ESTILO.items()}
    propio = {k: P.curva(v, grados) for k, v in PROPIO[tipo].items()}
    fuera = []
    for w, b in zip(peso, empuje):
        E = {k: NEUTRO[k] + (v - NEUTRO[k]) * w + propio.get(k, 0.0) * b for k, v in entero.items()}
        E.update({k: propio.get(k, 0.0) * b for k in SOLO_PROPIO})
        E["velocidad"] += E["paso"]
        fuera.append(E)
    return fuera


def nueva_raiz(clip, E):
    """`Root` por cuadro con el avance de la pendiente."""
    fuera = [clip.raiz[0].copy()]
    for k in range(clip.largo - 1):
        fuera.append(fuera[-1] + (clip.raiz[k + 1] - clip.raiz[k]) * (E[k]["velocidad"] + E[k + 1]["velocidad"]) / 2)
    return np.array(fuera)


def corrimientos(clip, lado, tramos, E, raiz, centro, junto):
    """Por cuadro, lo que se corre el pie visto desde `Root` (x, y). Cada pisada se decide una vez, así el pie apoyado no se mueve en el mundo; en
    el vuelo se pasa de una a la otra. Junto a una punta sin pisada vale la cuenta de ese cuadro, que en el empalme es la del trote.

    La pisada se decide en el reposo si llega a él; si llega junto al trote, en su cuadro más cercano al trote; si no, a la mitad."""
    T, propio = clip.largo - 1, 1 if lado == "Left" else -1
    punta = clip.G[lado + "Toes"][:, :3, 3]

    def de(k, huella):
        """El corrimiento en el cuadro `k` de la pisada decidida en el cuadro `huella`."""
        y = punta[huella, 1]
        s = E[huella]
        en_mundo = raiz[huella] - clip.raiz[huella] + np.array(
            [s["abre"] * propio, (y - centro) * (s["velocidad"] - 1) + s["adelanta"], 0.0])
        return en_mundo + clip.raiz[k] - raiz[k]

    def decide(a, b):
        if a <= T - junto <= b:
            return T - junto
        cerca = min(max(junto, a), b)
        return cerca if abs(cerca - junto) <= RELOJ else (a + b) // 2

    huellas = [(a, b, decide(a, b)) for a, b in tramos]
    fuera = []
    for k in range(T + 1):
        dentro = next((h for h in huellas if h[0] <= k <= h[1]), None)
        if dentro:
            fuera.append(de(k, dentro[2]))
            continue
        antes = max((h for h in huellas if h[1] < k), default=None, key=lambda h: h[1])
        despues = min((h for h in huellas if h[0] > k), default=None, key=lambda h: h[0])
        desde, hasta = (antes[1] if antes else 0), (despues[0] if despues else T)
        a = de(k, antes[2] if antes else k)
        b = de(k, despues[2] if despues else k)
        fuera.append(a + (b - a) * suave5((k - desde) / (hasta - desde)))
    return fuera


def repartir(x, r):
    """Cada valor, al menos el mayor de sus vecinos a `r` cuadros, y promediado: sin saltos y sin quedarse corto en el medio."""
    n = len(x)
    toma = lambda y, i: y[min(max(i, 0), n - 1)]
    alto = [max(toma(x, i + j) for j in range(-r, r + 1)) for i in range(n)]
    return np.array([sum(toma(alto, i + j) for j in range(-r, r + 1)) / (2 * r + 1) for i in range(n)])


def pies(marcha, clip, grados, E, raiz, tramos, fase, ciclo, junto):
    """Los pies en coordenadas del plano, como `pendientes.pies`."""
    T, n = clip.largo - 1, marcha.n
    fuera = {}
    for lado, propio in (("Left", 1), ("Right", -1)):
        corre = corrimientos(clip, lado, tramos[lado], E, raiz, ciclo["centro"], junto)
        hechos, falta = [], []
        for k in range(T + 1):
            p = P.Pie(clip, lado, k)
            falta.append(P.forma(p, fase[lado][k] % 1.0, grados, E[k], corre[k][0], corre[k][1]))
            hechos.append(p)
        for p, f in zip(hechos, repartir(falta, 2)):
            p.corre(np.array([0.0, 0.0, f]))
        # cada vez que pisa, también la que cae justo después del final: de ella sólo se ve la llegada
        pisadas = [k for k in range(1, T + 1) if math.floor(fase[lado][k]) > math.floor(fase[lado][k - 1])]
        pisadas.append(T + round((1 - fase[lado][T] % 1.0) * n))
        for pisa in pisadas:
            P.clava_talon(hechos, pisa, grados, n, lambda k: k if 0 <= k <= T else None, ciclo["talones"][lado])
        fuera[lado] = hechos
    return fuera


def cuerpos(marcha, clip, grados, E, fase, medias):
    """Tronco, cabeza y brazos de cada cuadro, con las piernas todavía sin resolver."""
    n, t = marcha.n, math.tan(math.radians(grados))
    idle = clip.cuadro("Hips", fase["reposo"])[1, 3]
    todo = []
    for k in range(clip.largo):
        X = {h: clip.cuadro(h, k).copy() for h in marcha.G}
        sube = -t * marcha.v * E[k]["velocidad"] * n / 8 * E[k]["sigue"]
        P.cuerpo(clip, X, k, fase["cuerpo"][k] % 1.0, E[k], medias, sube)
        # la cadera que se va adelante o atrás de donde la tienen el reposo y el trote sigue la altura del suelo que pisa
        i = math.floor(fase["trote"][k])
        u = fase["trote"][k] - i
        trote = marcha.cuadro("Hips", i)[1, 3] * (1 - u) + marcha.cuadro("Hips", i + 1)[1, 3] * u
        donde = idle + (trote - idle) * fase["peso"][k]
        mover(X, marcha.padres, "Hips", np.eye(3), (0.0, 0.0, -(X["Hips"][1, 3] - donde) * t * E[k]["suelo"]))
        todo.append(X)
    return todo


def empuja_talon(clip, grados, planos, todo, E, tramos, junto):
    """Un pie apoyado que la pierna no alcanza, detrás de la cadera, levanta el talón girando sobre la punta. Vale para las dos poses."""
    T = clip.largo - 1
    for lado in ("Left", "Right"):
        A, B, D = (lado + h for h in ("UpperLeg", "LowerLeg", "Foot"))
        pide = [0.0] * (T + 1)
        for a, b in tramos[lado]:
            for k in range(a, b + 1):
                cadera = todo[k][A][:3, 3]
                largo = sum(np.linalg.norm(clip.cuadro(y, k)[:3, 3] - clip.cuadro(x, k)[:3, 3]) for x, y in ((A, B), (B, D)))
                tope = max(E[k]["alcance"] * largo, np.linalg.norm(clip.cuadro(D, k)[:3, 3] - clip.cuadro(A, k)[:3, 3]))
                p = P.real(planos[lado][k], grados)
                if p.punta[1] <= cadera[1]:
                    continue
                lejos = lambda g: np.linalg.norm(p.punta + P.cabeceo(-g) @ (p.tobillo - p.punta) - cadera) > tope
                if not lejos(0.0):
                    continue
                poco, mucho = 0.0, max(0.0, TALON_MAX - P.talon_arriba(p))
                for _ in range(16):
                    m = (poco + mucho) / 2
                    poco, mucho = (m, mucho) if lejos(m) else (poco, m)
                pide[k] = mucho
        # en las puntas no hay nada de más: el reposo se apoya entero y el empalme es el del trote
        gana = repartir(pide, 3) * [sstep(k / UNE) * sstep((T - k) / UNE) for k in range(T + 1)]
        for k in range(T + 1):
            if gana[k] > 1e-6:
                P.empina(planos[lado][k], gana[k])


def transicion(marcha, clip, tipo, grados, ciclo):
    """El clip a `grados` de pendiente (+ cuesta arriba): dict como el de `pendientes.pendiente`, más `peso` y `empuje`."""
    T, n = clip.largo - 1, marcha.n
    junto = T if tipo == "arranque" else 0
    q = reloj(marcha, clip, junto)
    peso, empuje = pesos(marcha, clip, junto)
    E = estilos(tipo, grados, peso, empuje)
    raiz = nueva_raiz(clip, E)
    tramos = {l: apoyos(clip, l) for l in ("Left", "Right")}
    trote = [q + k - junto for k in range(T + 1)]
    fase = {l: fases(marcha, clip, l, tramos[l], junto, q) for l in ("Left", "Right")}
    fase.update(trote=trote, cuerpo=[(k - marcha.apoyos["Left"][0]) / n for k in trote], peso=peso, reposo=T - junto)
    planos = pies(marcha, clip, grados, E, raiz, tramos, fase, ciclo, junto)
    todo = cuerpos(marcha, clip, grados, E, fase, P.promedios(marcha))
    empuja_talon(clip, grados, planos, todo, E, tramos, junto)
    reales = {lado: [P.real(p, grados) for p in v] for lado, v in planos.items()}
    falta = [max(P.falta_cadera(clip, todo[k], lado, k, v[lado][k].tobillo, E[k]["alcance"]) for lado in planos for v in (planos, reales))
             for k in range(T + 1)]
    baja = repartir(falta, 4)
    # las puntas bajan justo lo suyo: el reposo, lo que pida su pierna; el empalme, lo que baje ahí el trote en pendiente
    extremos = {junto: ciclo["baja"][q % n], T - junto: falta[T - junto]}
    for donde, vale in extremos.items():
        baja = baja + (vale - baja[donde]) * np.array([1 - sstep(abs(k - donde) / UNE) for k in range(T + 1)])
    baja = np.maximum(baja, repartir(np.maximum(np.array(falta) - baja, 0.0), 2) + baja)
    fuera = dict(plano=[], real=[])
    for k in range(T + 1):
        for m in todo[k].values():
            m[2, 3] -= baja[k]
        for pose, de in (("plano", planos), ("real", reales)):
            Y = {h: m.copy() for h, m in todo[k].items()}
            for lado in ("Left", "Right"):
                Y.update(de[lado][k].matrices(clip, lado))
                P.pierna(clip, Y, lado, k)
            fuera[pose].append(Y)
    C = []
    for lugar in raiz:
        m = np.eye(4)
        m[:3, 3] = lugar
        C.append(m)
    return dict({pose: {h: [X[h] for X in v] for h in marcha.G} for pose, v in fuera.items()}, raiz=C, baja=baja, E=E, peso=peso,
                empuje=empuje, falta=falta, reloj=q)


def leer(ob, marcha):
    """Los clips planos de `EXTREMOS` tal como salen exportados (corregidos y clavados junto con el trote): {nombre: Tramo}."""
    import bpy
    from mathutils import Matrix
    import plantar
    import trote as T
    copias = {}
    for clip in ("jog-loop", *(c for c in EXTREMOS if c in bpy.data.actions)):
        elegida, espejo = T.correccion(clip)
        copia = bpy.data.actions[clip].copy()
        copia.name = "pendientes-fuente-" + clip
        if elegida:
            T.poner(ob, copia, elegida, espejo)
        copias[clip] = copia
    T.M.activar(ob, False)                         # `plantar.py` lee los huesos del juego, no las manijas
    plantar.plantar(ob, [c.name for c in copias.values()])
    vuelta = ob.data.bones["Root"].matrix_local.inverted()
    fuera = {}
    for clip, copia in copias.items():
        if clip in EXTREMOS:
            T.poses.mostrar(ob, copia)
            G = T.poses.muestrear(ob, ["Root", *marcha.G], range(T.curvas.largo(copia) + 1))
            raiz = [m @ vuelta for m in G.pop("Root")]
            fuera[clip] = Tramo({h: [np.array(r.inverted() @ m) for r, m in zip(raiz, v)] for h, v in G.items()},
                                [np.array(r) for r in raiz], marcha)
        bpy.data.actions.remove(copia)
    return fuera


def hacer(ob):
    """{nombre: (vista, raiz)}, como los otros módulos de `trote.py`; usa los clips planos que ya estén en el archivo."""
    import bpy
    import trote as T
    if not hasattr(bpy.types.Action, "golpe_poses"):
        T.corregir_animaciones.register()
    T.M.usar(ob)
    marcha = P.trote(ob)
    planos = leer(ob, marcha)
    fuera = {}
    for pendiente, grados in PENDIENTES.items():
        ciclo = P.pendiente(marcha, grados)
        for plano, clip in planos.items():
            hecho = transicion(marcha, clip, EXTREMOS[plano], grados, ciclo)
            fuera[nombre(plano, pendiente)] = hecho["plano"], hecho["raiz"]
            print("PENDIENTE %-30s %+3d°  %.2f m/s en el trote  cadera cede %.1f cm" % (
                nombre(plano, pendiente), grados, ciclo["E"]["velocidad"] * marcha.v * 60, max(hecho["baja"]) * 100))
    return fuera
