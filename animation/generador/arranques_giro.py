"""Arranques del trote hacia 45, 90, 135 y 180 grados, hechos con el arranque recto que se corrigió a mano.

El ritmo, los empujones, la inclinación y los brazos son los del recto; aquí sólo se decide lo propio del giro: hacia dónde va cada cosa y cuándo.
Con 0 grados sale el mismo clip recto. Si `jog-start` no tiene una corrección elegida, este módulo no hace nada y valen los de `arranques.py`.

Todo se calcula para el que sale con el izquierdo; el que sale con el derecho es su espejo. El cuerpo se va derecho hacia donde se pidió mientras
gira: primero la mirada; enseguida la cadera se deja caer hacia allá, más cuanto mayor es el giro; después giran el pecho, la cadera y al final
`Root`. El pie de atrás gira sobre los dedos hasta que se suelta.
"""
import math

import numpy as np

import arranques as A
from arranques import LADOS, OTRO, rz

# `mas`: cuadros que se agregan antes de la primera pisada. `gira`: cuadro en que `Root` termina de girar. `pivota`: parte del giro que da el pie
# de atrás antes de soltarse.
GIROS = {
    45: dict(mas=1, gira=13, pivota=0.8),
    90: dict(mas=2, gira=16, pivota=0.8),
    135: dict(mas=4, gira=19, pivota=0.8),
    180: dict(mas=7, gira=23, pivota=0.7),
}
OTRO_PIE = (45, 90)                              # más allá, salir con el otro pie cruza las piernas
ORDEN = {"Head": (0.0, 0.62), "Neck": (0.0, 0.7), "Chest": (0.1, 0.82), "Spine": (0.14, 0.88), "Hips": (0.18, 0.94)}      # en qué partes de `gira` empieza y termina de girar cada hueso
MIRA = math.radians(65)                          # lo más que la cabeza se adelanta al pecho; el cuello, la mitad
CAE = dict(corre=0.075, acuesta=math.radians(14), llega=9, vuelve=1.5)      # la cadera se deja caer hacia donde va: metros y ángulo en 180 grados (en los demás, en proporción), cuadro en que llega y en cuántas veces `gira` se le pasa
TOPE = math.radians(130)                         # lo más que gira un pie apoyado
LARGO = 9                                        # cuadros después de soltarse el pie de atrás en que el camino ya está corrido
LIBRE = 0.18                                     # metros entre los pies, a su mitad, cuando un pie pasa junto al otro
CRUZA = 0.2                                      # en 180 grados, parte del vuelo que espera el primer pie para pasar al otro lado
QUIETA = 0.004                                   # metros por cuadro: más lenta, la punta apoya
ESTIRA = 0.992
ESPEJO = np.diag([-1.0, 1.0, 1.0])


def s5(t):
    t = np.clip(t, 0.0, 1.0)
    return t ** 3 * (t * (6 * t - 15) + 10)


class Recto:
    """El arranque recto, cuadro a cuadro, separado en lo que aquí se gira."""

    def __init__(self, c, G, rumbo):
        self.c, self.n, self.G = c, len(rumbo), G
        self.camino = np.array([[0.0, m[1, 3] - rumbo[0][1, 3], 0.0] for m in rumbo])
        self.cuadros = [c.leer({h: G[h][k] for h in c.huesos}) for k in range(self.n)]
        self.bola = {l: np.array([c.bola(l, q["pies"][l]) for q in self.cuadros]) for l in "LR"}
        self.suelta = next(k for k in range(self.n) if np.linalg.norm((self.bola["R"][k] - self.bola["R"][0])[:2]) > 0.01) - 1
        v = np.linalg.norm(np.diff(self.bola["L"][:, :2], axis=0), axis=1)
        firme = [k for k in range(8, self.n - 1) if v[k] < QUIETA]
        self.pisa, self.despega = firme[0], firme[-1] + 1

    def en(self, t):
        """(la pose, las matrices de la cadera, el camino y las bolas de los pies) en el cuadro `t`, entre dos si hace falta."""
        i = min(int(t), self.n - 2)
        u = t - i
        una = lambda v: v[i] * (1 - u) + v[i + 1] * u
        q = A.mezcla(self.cuadros[i], self.cuadros[i + 1], u) if u > 1e-9 else self.cuadros[i]
        return q, una(self.camino), {l: una(self.bola[l]) for l in "LR"}


def ladeo(D):
    """Una orientación partida en (cuánto y hacia dónde se acuesta, como eje por ángulo; hacia dónde mira)."""
    frente = D @ np.array([0.0, -1.0, 0.0])
    mira = math.atan2(frente[0], -frente[1])
    q = A.cuaternion(D @ rz(-mira))
    q = q if q[0] >= 0 else -q
    seno = np.linalg.norm(q[1:])
    return q[1:] / max(seno, 1e-9) * 2 * math.atan2(seno, q[0]), mira


def acostar(v):
    a = np.linalg.norm(v)
    return A.matriz(np.array([math.cos(a / 2), *(v / max(a, 1e-9) * math.sin(a / 2))]))


def arranque(c, r, grados, signo):
    """Sale con el izquierdo hacia `signo * grados`."""
    k = GIROS.get(grados, dict(mas=0, gira=13, pivota=0.0))
    th, n = math.radians(grados) * signo, r.n + k["mas"]
    t_ = np.arange(n, dtype=float)
    quiebra = r.pisa + k["mas"]                                              # lo que se agrega va todo antes de pisar, de a poco
    tau = np.where(t_ >= quiebra + 3, t_ - k["mas"], t_ - k["mas"] * s5(t_ / (quiebra + 3)))
    R, izq = rz(th), rz(th) @ np.array([1.0, 0, 0])
    suelta, pisa = (float(np.interp(x, tau, t_)) for x in (r.suelta, r.pisa))
    quieto = {l: r.bola[l][0] * (1, 1, 0) for l in "LR"}
    corre = quieto["R"] - R @ quieto["R"]
    # el camino se acerca al pie de atrás: al soltarse, empuja desde donde empuja en el recto
    frente = rz(th) @ np.array([0, -1.0, 0])
    llega = np.linalg.norm(r.en(min(r.suelta + LARGO, r.n - 1))[1])

    def corrido(d, t, camino):
        """Cuánto va corrido `d`. De costado, de a poco; a lo largo, en proporción a lo que avanza: si no, el cuerpo se queda parado y después salta."""
        avance = 1 - (1 - min(1.0, np.linalg.norm(camino) / llega)) ** 1.5
        return d * (0, 0, 1) + izq * (d @ izq) * s5(t / suelta) + frente * (d @ frente) * avance

    def gira(t, h):
        """Qué parte del giro lleva hecha `h` en el cuadro `t`."""
        va = lambda x: s5((t / k["gira"] - ORDEN[x][0]) / (ORDEN[x][1] - ORDEN[x][0]))
        adelanta = {"Head": MIRA, "Neck": MIRA / 2}.get(h)
        if not adelanta or not grados:
            return va(h)
        sobra = (va(h) - va("Chest")) * abs(th)
        return va("Chest") + adelanta * math.tanh(sobra / adelanta) / abs(th)

    cae = lambda t: grados / 180 * s5(t / CAE["llega"]) * (1 - s5((t - CAE["llega"]) / (CAE["vuelve"] * k["gira"] - CAE["llega"])))
    hacia = np.cross([0, 0, 1.0], frente)                                    # el eje con que algo se acuesta hacia donde va
    cuadros, raiz, al_salir = [], [], {}
    for t in range(n):
        q, camino, bola = r.en(tau[t])
        C = np.eye(4)
        C[:3, :3], C[:3, 3] = rz(th * s5((t - 0.5) / k["gira"])), R @ camino + corrido(corre, t, camino)
        raiz.append(C)
        # el tronco: se acuesta hacia donde va y mira hacia donde ya giró
        P, D = {}, {}
        for h in c.tronco:
            L = q["tronco"][h]
            if h == "Hips":
                cad0 = r.cuadros[0]["cadera"] * (1, 1, 0)
                P[h] = L.copy()
                P[h][:3, 3] = cad0 + R @ (L[:3, 3] - cad0) + corrido(corre + R @ cad0 - cad0, t, camino) + frente * CAE["corre"] * cae(t)
                D[h] = L[:3, :3]
            else:
                P[h] = P[c.padres[h]] @ L
                D[h] = D[c.padres[h]] @ L[:3, :3]
            if h in ORDEN:
                acuesta, mira = ladeo(D[h] @ c.rest[h][:3, :3].T)
                de_pie = al_salir.setdefault(h, acuesta)                     # la postura del reposo gira con él; lo que se inclina al salir, hacia donde va
                acuesta = rz(th * gira(t, h)) @ de_pie + R @ (acuesta - de_pie)
                if h == "Hips":
                    acuesta = acuesta + hacia * CAE["acuesta"] * cae(t)
                P[h][:3, :3] = acostar(acuesta) @ rz(th * gira(t, h) + mira) @ c.rest[h][:3, :3]
        vuelta = np.linalg.inv(C)
        P = {h: vuelta @ m for h, m in P.items()}
        # los pies
        aire = {"L": s5((t - 1) / (pisa - 1)), "R": s5((t - suelta) / (n - 1 - suelta))}
        tarde = CRUZA * max(0.0, grados - 90) / 90                           # en media vuelta cruza detrás del otro: primero lo pasa, después se corre
        cruza = {**aire, "L": s5((t / pisa - tarde) / (1 - tarde))}
        giro_ = {"L": th * aire["L"],
                 "R": max(-TOPE, min(TOPE, th * k["pivota"])) * s5((t - 1) / (suelta - 1))}
        giro_["R"] += (th - giro_["R"]) * s5((t - suelta) / (0.7 * (n - 1 - suelta)))
        pies, rodillas = {}, {}
        for l in "LR":
            p, b = q["pies"][l], bola[l]
            d = corre + R @ quieto[l] - quieto[l]
            lugar = quieto[l] + R @ (b - quieto[l]) + d * aire[l] + izq * (d @ izq) * (cruza[l] - aire[l])
            g = rz(giro_[l])
            pies[l] = {**p, "tobillo": lugar + g @ (p["tobillo"] - b), "rumbo": p["rumbo"] + giro_[l],
                       "suelo": t <= suelta if l == "R" else pisa <= t <= np.interp(r.despega, tau, t_)}
            pie = q["piernas"][l]
            entre = 0.25 * (th * gira(t, "Hips") - giro_[l])
            rodillas[l] = dict(saca=pie["saca"], rumbo=pies[l]["rumbo"] + entre, muslo=pie["muslo"], canilla=pie["canilla"])
        cuadros.append(dict(tronco=P, pies=pies, rodillas=rodillas))
    if grados:
        pasa(c, cuadros, "L", izq, frente, range(2, int(pisa)))
        pasa(c, cuadros, "R", izq, frente, range(int(suelta) + 1, n - 2))
    return A.resolver(c, cuadros, raiz, A.TALON, ESTIRA)


def pasa(c, cuadros, l, izq, frente, vuela):
    """El pie que vuela rodea al que apoya: lo que le falte entra y sale con el vuelo. Se aparta de costado, o hacia donde va si tiene que cruzar."""
    medio = lambda t, x: (cuadros[t]["pies"][x]["tobillo"] + c.bola(x, cuadros[t]["pies"][x])) / 2
    entre = lambda t: (medio(t, l) - medio(t, OTRO[l])) * (1, 1, 0)
    lado, pide = A.SIGNO[l] * izq, 0.0
    if entre(0) @ lado < -0.01:
        lado = frente
    vuela = list(vuela)
    peso = {t: math.sin(math.pi * (i + 1) / (len(vuela) + 1)) ** 2 for i, t in enumerate(vuela)}
    for t in vuela:
        d = entre(t)
        largo = d - lado * (d @ lado)
        if np.linalg.norm(largo) < LIBRE and peso[t] > 0.2:
            pide = max(pide, (math.sqrt(LIBRE ** 2 - largo @ largo) - d @ lado) / peso[t])
    for t in vuela:
        p = cuadros[t]["pies"][l]
        p["tobillo"] = p["tobillo"] + lado * min(pide, 0.2) * peso[t]


def espejo(c, hecho):
    """El mismo clip hacia el otro lado y con el otro pie."""
    vista, raiz = hecho
    par = lambda h: h.replace("Left", "#").replace("Right", "Left").replace("#", "Right")
    fuera = {}
    for h in vista:
        fuera[par(h)] = []
        for m in vista[h]:
            x = np.eye(4)
            x[:3, :3] = ESPEJO @ m[:3, :3] @ c.rest[h][:3, :3].T @ ESPEJO @ c.rest[par(h)][:3, :3]
            x[:3, 3] = ESPEJO @ m[:3, 3]
            fuera[par(h)].append(x)
    M = np.diag([-1.0, 1.0, 1.0, 1.0])
    return fuera, [M @ C @ M for C in raiz]


def recto(ob):
    """(el cuerpo, el arranque recto elegido), o nada si no hay uno corregido."""
    import bpy
    import trote as T
    if not hasattr(bpy.types.Action, "golpe_poses"):
        T.corregir_animaciones.register()
    T.M.usar(ob)
    accion, al_reves = T.correccion("jog-start")
    if accion is None or al_reves:
        return None
    c = A.Cuerpo(T.marcha(ob, T.correccion("jog-loop")[0]), A.reposo_del_goblin(ob))
    T.poses.mostrar(ob, accion)
    G = T.poses.muestrear(ob, [*T.M.del_juego(ob), T.M.RUMBO], range(T.curvas.largo(accion) + 1))
    G = {h: [np.array(m) for m in v] for h, v in G.items()}
    return c, Recto(c, G, G[T.M.RUMBO])


def hacer(ob):
    """{nombre: (vista, raiz)}, como `arranques.hacer`."""
    hay = recto(ob)
    if hay is None:
        return {}
    c, r = hay
    fuera = {}
    for grados in GIROS:
        for signo, lado in ((1, "left"), (-1, "right")):
            abre = signo > 0                                                # sale con el izquierdo: hacia su lado, o cruzando
            if abre or grados in OTRO_PIE:
                hecho = arranque(c, r, grados, signo)
                otro = "right" if abre else "left"
                fuera["jog-start-turn-%s-%d%s" % (lado, grados, "" if abre else "-r")] = hecho
                fuera["jog-start-turn-%s-%d%s" % (otro, grados, "" if abre else "-r")] = espejo(c, hecho)
    return fuera
