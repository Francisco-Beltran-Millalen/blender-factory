"""Deja clavada en el mundo la punta de cada pie mientras apoya: un filtro sobre clips ya hechos, vengan del generador o de una corrección a mano.

`trote.py` lo aplica al exportar, sobre las acciones en memoria: el `.blend` no cambia.

Sólo se corre la punta por el suelo (y con ella el pie entero): la altura, la orientación del pie y la rodada talón-punta quedan; la pierna se
resuelve otra vez con la rodilla hacia donde iba, y la cadera baja lo justo si no alcanza. Tronco, brazos y cabeza no cambian.

El apoyo sale de los datos: punta cerca del suelo y casi quieta en el mundo (y, mientras sólo el talón toca, el talón). Un pie que entra rasante y rápido no apoya todavía: al llegar se le
deja frenar unos cuadros. La corrección de todo el clip sale de una sola cuenta de mínimos cuadrados: fija en los apoyos y lo más suave posible
en los vuelos. Los ciclos (`-loop`) cierran sobre sí mismos y se resuelven primero; un clip que empieza o termina en la pose de uno toma ahí su
corrección y la velocidad de su punta, así el empalme no da un tirón, y el que empieza o termina en otra pose (el reposo) entra o sale sin ninguna.
"""
import bpy
import numpy as np
from mathutils import Matrix, Vector

from corregir_animaciones.motor import curvas, poses

PIES = ("Left", "Right")
PIERNA = ("UpperLeg", "LowerLeg", "Foot", "Toes")
APOYA = 0.012          # metros de la punta (o del talón) sobre su altura de reposo: más arriba no apoya
TALON = 0.060          # metros del tobillo al talón, hacia atrás
LENTA = 0.020          # metros por cuadro en el suelo: más rápido está llegando o saliendo
RASANTE = 0.050        # ya abajo y más lento que esto, está tocando: de ahí cuenta el frenado
TRAMO = 2              # pasos seguidos, como poco, para contar un apoyo
FRENO = 0.035          # metros, como mucho, que frena un pie que llega rápido
EMBALADO = (0.03, 0.07)    # metros por cuadro al llegar: de no frenar nada a frenar todo
FRENA = 3              # cuadros que tarda en quedar quieto
ALCANCE = 0.985        # parte de la pierna que se estira como mucho (o la que ya traía el cuadro, hasta `YA`)
YA = 0.995
IGUAL = 0.005          # metros: un extremo a menos de esto de un cuadro de un ciclo es ese cuadro
# pesos de la cuenta: tirón, aceleración, tamaño de la corrección, apoyo, clavo donde el pie se quedaba, extremo y su velocidad
TIRON, ACELERA, TAMANO, CLAVA, ANCLA, EXTREMO, LLEGA = 1.0, 0.3, 0.02, 300.0, 3.0, 3000.0, 5.0
RUEDA = 3.0            # el talón quieto mientras es lo único que apoya


def sstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Clip:
    """Las matrices de un clip, en el espacio del esqueleto, y lo que de ellas se mide."""

    def __init__(self, ob, nombre):
        self.nombre, self.ciclo = nombre, poses.es_ciclo(nombre)
        accion = bpy.data.actions[nombre]
        datos = ob.animation_data
        datos.action, datos.action_slot = accion, accion.slots[0]
        huesos = ["Root", "Hips", *(lado + h for lado in PIES for h in PIERNA)]
        G = poses.muestrear(ob, huesos, range(curvas.largo(accion) + 1))
        self.G = {h: np.array([np.array(m) for m in v]) for h, v in G.items()}
        self.largo = len(self.G["Root"])
        self.n = self.largo - 1 if self.ciclo else self.largo      # cuadros con corrección propia: el último de un ciclo es el primero
        raiz = self.G["Root"] @ np.linalg.inv(np.array(ob.data.bones["Root"].matrix_local))
        self.raiz = raiz
        self.talon = {}                                            # el talón, visto desde el hueso del pie
        for lado in PIES:
            reposo = ob.data.bones[lado + "Foot"].matrix_local
            x, y, _ = reposo.translation
            self.talon[lado] = np.array(reposo.inverted() @ Vector((x, y + TALON, 0.0)))
        self.R = raiz[:, :2, :2]                                   # rumbo: de lo visto desde `Root` al mundo, en el suelo
        self.vuelta = raiz[-1] @ np.linalg.inv(raiz[0])            # lo que avanza un ciclo

    def local(self, hueso, k):
        return np.linalg.inv(self.raiz[k]) @ self.G[hueso][k]

    def punta(self, lado, k):
        """La punta en el mundo, también antes y después de un ciclo."""
        return self.mundo(k, lambda q: self.G[lado + "Toes"][q][:3, 3])

    def talon_en(self, lado, k):
        return self.mundo(k, lambda q: (self.G[lado + "Foot"][q] @ np.append(self.talon[lado], 1.0))[:3])

    def mundo(self, k, de):
        if not self.ciclo:
            return de(k)
        vueltas, q = divmod(k, self.n)
        return (np.linalg.matrix_power(self.vuelta, vueltas) @ np.append(de(q), 1.0))[:3]

    def paso(self, lado, k):
        return np.linalg.norm((self.punta(lado, k + 1) - self.punta(lado, k))[:2])


def apoyos(clip, lado, suelo):
    """[(cuadro en que toca, último)] en que la punta apoya. En un ciclo el último puede pasar del final."""
    m = clip.largo - 1
    baja = [clip.punta(lado, k)[2] < suelo for k in range(m + 1)]
    firme = [baja[k] and baja[k + 1] and clip.paso(lado, k) < LENTA for k in range(m)]
    if clip.ciclo and all(firme):
        return [(0, m)]
    corre = next(k for k in range(m) if not firme[k]) if clip.ciclo else 0      # que ningún apoyo quede partido por el cierre
    fuera, desde = [], None
    for i in range(m + 1):
        k = corre + i
        si = i < m and firme[k % m if clip.ciclo else k]
        if si and desde is None:
            desde = k
        elif not si and desde is not None:
            if k - desde >= TRAMO or (not clip.ciclo and (desde == 0 or k == m)):
                antes = fuera[-1][1] if fuera else (corre - 1 if clip.ciclo else 0)
                # ya abajo y sin embalo el pie está tocando, aunque todavía no quieto: desde ahí frena
                while desde > antes and clip.punta(lado, desde - 1)[2] < suelo and clip.paso(lado, desde - 1) < RASANTE:
                    desde -= 1
                if fuera and desde <= fuera[-1][1]:
                    desde = fuera.pop()[0]
                fuera.append((desde, k))
            desde = None
    return [(a % m, a % m + b - a) for a, b in fuera] if clip.ciclo else fuera


def frenado(clip, lado, a, b):
    """{cuadro: cuánto queda la punta por detrás de su clavo} desde que toca: vacío si no venía rápido."""
    if not (clip.ciclo or a > 0):
        return {}
    embalado = sstep((clip.paso(lado, a - 1) - EMBALADO[0]) / (EMBALADO[1] - EMBALADO[0]))
    fin = min(a + FRENA, b)
    anda = (clip.punta(lado, fin) - clip.punta(lado, a))[:2]
    largo = np.linalg.norm(anda)
    if largo < 1e-4 or embalado <= 0:
        return {}
    cuanto = min(FRENO, sum(clip.paso(lado, k) for k in range(a, fin))) * embalado
    return {a + j: -anda / largo * cuanto * (1 - j / FRENA) ** 2 for j in range(FRENA) if a + j <= b}


def correccion(clip, lado, suelo, extremos):
    """(n, 2): cuánto correr el pie en cada cuadro, visto desde `Root`."""
    n = clip.n
    tramos = apoyos(clip, lado, suelo)
    filas, valores = [], []
    ancho = 2 * n + 2 * len(tramos)

    def fila(terminos, valor, peso):
        """Una ecuación de dos componentes. `terminos`: [(índice de la incógnita, matriz 2x2)]."""
        f = np.zeros((2, ancho))
        for i, m in terminos:
            f[:, 2 * i:2 * i + 2] += m
        filas.append(f * peso)
        valores.append(np.asarray(valor, float) * peso)

    uno, cero = np.eye(2), np.zeros(2)
    for k in range(n):
        fila([(k, uno)], cero, TAMANO)
        for plantilla, peso in (((1, -2, 1), ACELERA), ((-1, 3, -3, 1), TIRON)):
            if clip.ciclo or k + len(plantilla) <= n:
                fila([((k + j) % n, uno * c) for j, c in enumerate(plantilla)], cero, peso)
    for i, (a, b) in enumerate(tramos):
        queda = frenado(clip, lado, a, b)
        # el clavo va donde el clip dejaba el pie la mayor parte del apoyo: es la pose que se quiso
        puntas = [(np.linalg.matrix_power(clip.vuelta, -(K // n)) @ np.append(clip.punta(lado, K), 1.0) if clip.ciclo
                   else np.append(clip.punta(lado, K), 1.0))[:2] for K in range(a, b + 1)]
        fila([(n + i, uno)], np.median(puntas, axis=0), ANCLA)
        for K in range(a, b + 1):
            k = K % n if clip.ciclo else K
            vueltas = K // n if clip.ciclo else 0
            V = np.linalg.matrix_power(clip.vuelta, vueltas)
            Vr = V[:2, :2].T                                   # del mundo de la vuelta en que está al de la primera
            r = queda.get(K, cero)
            # punta propia + corrección = clavo (menos lo que falta frenar)
            fila([(k, clip.R[k]), (n + i, -Vr)], Vr @ (r - V[:2, 3]) - clip.G[lado + "Toes"][k][:2, 3], CLAVA)
    # antes de que llegue la punta, o cuando ya salió, puede apoyar el talón: tampoco patina
    con_punta = {K % n if clip.ciclo else K for a, b in tramos for K in range(a, b)}
    for k in range(clip.largo - 1):
        antes, despues = clip.talon_en(lado, k), clip.talon_en(lado, k + 1)
        anda = (despues - antes)[:2]
        if k not in con_punta and max(antes[2], despues[2]) < APOYA and np.linalg.norm(anda) < RASANTE:
            j = (k + 1) % n if clip.ciclo else k + 1
            # al cerrar el ciclo, lo visto desde `Root` en el último cuadro es lo del primero, una vuelta después
            fila([(j, clip.R[k + 1]), (k, -clip.R[k])], -anda, RUEDA)
    for (k, junto), (valor, velocidad) in extremos.items():
        fila([(k, uno)], valor, EXTREMO)
        fila([(junto, uno), (k, -uno)], velocidad, LLEGA)
    x = np.linalg.lstsq(np.concatenate(filas), np.concatenate(valores), rcond=None)[0]
    return x[:2 * n].reshape(n, 2), tramos


def gemelo(clip, k, ciclos):
    """El cuadro de un ciclo con las mismas piernas que el cuadro `k`, o nada."""
    mejor, donde = IGUAL, None
    huesos = [lado + h for lado in PIES for h in ("LowerLeg", "Foot", "Toes")]
    mias = np.array([clip.local(h, k)[:3, 3] for h in huesos])
    for c in ciclos:
        for q in range(c.n):
            d = np.linalg.norm(mias - np.array([c.local(h, q)[:3, 3] for h in huesos]), axis=1).max()
            if d < mejor:
                mejor, donde = d, (c, q)
    return donde


def largos(G, lado, k):
    cadera, rodilla, tobillo = (G[lado + h][k][:3, 3] for h in ("UpperLeg", "LowerLeg", "Foot"))
    return np.linalg.norm(rodilla - cadera), np.linalg.norm(tobillo - rodilla)


def hundir(clip, corre, gemelos):
    """(n,): cuánto bajar la cadera para que las dos piernas alcancen, sin saltos y con el valor de los ciclos en los extremos."""
    n = clip.n
    falta = np.zeros(n)
    for lado in PIES:
        for k in range(n):
            cadera, tobillo = clip.G[lado + "UpperLeg"][k][:3, 3], clip.G[lado + "Foot"][k][:3, 3]
            l1, l2 = largos(clip.G, lado, k)
            meta = tobillo + np.append(clip.R[k] @ corre[lado][k], 0.0)
            if np.linalg.norm(corre[lado][k]) < 1e-4:
                continue
            tope = (l1 + l2) * max(ALCANCE, min(YA, np.linalg.norm(tobillo - cadera) / (l1 + l2)))
            v = cadera - meta
            if np.linalg.norm(v) > tope:
                falta[k] = max(falta[k], v[2] - np.sqrt(max(tope ** 2 - v[0] ** 2 - v[1] ** 2, 0.0)))
    r = 4
    indice = (lambda i: i % n) if clip.ciclo else (lambda i: min(max(i, 0), n - 1))

    def repartir(x):
        alto = [max(x[indice(i + j)] for j in range(-r, r + 1)) for i in range(n)]
        for _ in range(2):
            alto = [sum(alto[indice(i + j)] for j in range(-r // 2, r // 2 + 1)) / (r + 1) for i in range(n)]
        return np.array(alto)

    baja = repartir(falta)
    for k, valor in gemelos.items():
        lejos = np.abs(np.arange(n) - k)
        baja = baja + (valor - baja[k]) * (1 - sstep(lejos / 8))
        # lo que el extremo fijo deja corto se reparte en los cuadros vecinos: asomado en uno solo sería un tirón de todo el cuerpo
        baja = baja + repartir(np.maximum(falta - baja, 0.0)) * sstep(lejos / 4)
    return baja


def marco(eje, bisagra):
    x = eje / np.linalg.norm(eje)
    z = bisagra - x * (bisagra @ x)
    z /= np.linalg.norm(z)
    return np.column_stack([x, np.cross(z, x), z])


def arco_corto(a, b):
    """El giro mínimo que lleva la dirección `a` a la `b`."""
    v, c = np.cross(a, b), a @ b
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


def pierna(clip, lado, k, mueve, baja):
    """Las cuatro matrices de la pierna con la punta corrida `mueve` (metros, en el mundo) y la cadera `baja` metros más abajo."""
    M = {h: clip.G[lado + h][k].copy() for h in PIERNA}
    if np.linalg.norm(mueve) < 1e-6 and baja < 1e-6:
        return M
    a, b, c = (clip.G[lado + h][k][:3, 3] for h in ("UpperLeg", "LowerLeg", "Foot"))
    l1, l2 = largos(clip.G, lado, k)
    desde = (c - a) / np.linalg.norm(c - a)
    saca = (b - a) - desde * ((b - a) @ desde)
    if np.linalg.norm(saca) < 1e-4:                                   # pierna recta: la rodilla va hacia donde apunta el pie
        saca = M["Toes"][:3, 3] - M["Foot"][:3, 3]
        saca = saca - desde * (saca @ desde)
    saca /= np.linalg.norm(saca)
    p, q = a - (0, 0, baja), c + mueve
    d = min(np.linalg.norm(q - p), 0.999 * (l1 + l2))
    hacia = (q - p) / np.linalg.norm(q - p)
    frente = arco_corto(desde, hacia) @ saca
    frente = frente - hacia * (frente @ hacia)
    frente /= np.linalg.norm(frente)
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    rodilla = p + hacia * x + frente * np.sqrt(max(l1 * l1 - x * x, 0.0))
    tobillo = p + hacia * d
    antes, ahora = np.cross(desde, saca), np.cross(hacia, frente)
    for h, de, al, eje, nuevo in (("UpperLeg", p, rodilla, b - a, rodilla - p), ("LowerLeg", rodilla, tobillo, c - b, tobillo - rodilla)):
        M[h][:3, :3] = marco(nuevo, ahora) @ marco(eje, antes).T @ M[h][:3, :3]
        M[h][:3, 3] = de
    M["Foot"][:3, 3] = tobillo
    M["Toes"][:3, 3] += tobillo - c
    return M


def resolver(ob, clip, hechos):
    """La corrección de un clip. `hechos`: {ciclo: (corrección de cada pie, cadera)}; de ellos salen los extremos."""
    suelo = {lado: ob.data.bones[lado + "Toes"].matrix_local.translation.z + APOYA for lado in PIES}
    extremos, hondo = {lado: {} for lado in PIES}, {}
    if not clip.ciclo:
        for k, junto, signo in ((0, 1, 1), (clip.n - 1, clip.n - 2, -1)):
            par = gemelo(clip, k, hechos)
            for lado in PIES:
                if par:
                    c, q = par
                    d = hechos[c][0][lado]
                    r = (q + signo) % c.n
                    anda = lambda de, i, j: de.local(lado + "Toes", j)[:2, 3] - de.local(lado + "Toes", i)[:2, 3]
                    # la punta pasa de un clip al otro a la misma velocidad, no sólo por el mismo lugar
                    extremos[lado][k, junto] = d[q], anda(c, q, r) + d[r] - d[q] - anda(clip, k, junto)
                else:
                    extremos[lado][k, junto] = np.zeros(2), np.zeros(2)
            hondo[k] = hechos[par[0]][1][par[1]] if par else 0.0
    corre, tramos = {}, {}
    for lado in PIES:
        corre[lado], tramos[lado] = correccion(clip, lado, suelo[lado], extremos[lado])
    return corre, hundir(clip, corre, hondo), tramos


def escribir(ob, clip, corre, baja):
    """Cambia en la acción las curvas de las piernas y, si bajó, la de la cadera."""
    N, n = clip.largo, clip.n
    nuevas = {h: [clip.G[h][k].copy() for k in range(N)] for h in clip.G}
    for k in range(N):
        q = k % n
        nuevas["Hips"][k][2, 3] -= baja[q]
        for lado in PIES:
            mueve = np.append(clip.R[k] @ corre[lado][q], 0.0)
            for h, m in pierna(clip, lado, k, mueve, baja[q]).items():
                nuevas[lado + h][k] = m
    huesos = ob.data.bones
    accion = bpy.data.actions[clip.nombre]
    cambian = [lado + h for lado in PIES for h in PIERNA] + (["Hips"] if baja.max() > 1e-6 else [])
    valores = {}
    for h in cambian:
        padre = huesos[h].parent
        relativo = padre.matrix_local.inverted() @ huesos[h].matrix_local
        G = nuevas[padre.name] if padre.name in nuevas else None
        valores[h] = curvas.numeros([(Matrix(G[k].tolist()) @ relativo).inverted() @ Matrix(nuevas[h][k].tolist()) for k in range(N)])
    for fc in [fc for fc in curvas.curvas(accion) if fc.data_path.split('"')[1] in cambian
               and fc.data_path.rsplit(".", 1)[-1] in ("location", "rotation_quaternion")]:
        curvas.curvas(accion).remove(fc)
    curvas.densa(accion, valores)


def plantar(ob, nombres):
    """Aplica el filtro a las acciones `nombres`."""
    datos = ob.animation_data
    silencio = [pista.mute for pista in datos.nla_tracks]
    for pista in datos.nla_tracks:
        pista.mute = True
    clips = []
    for nombre in nombres:
        for pb in ob.pose.bones:
            pb.matrix_basis.identity()
        clips.append(Clip(ob, nombre))
    datos.action = None
    for pb in ob.pose.bones:
        pb.matrix_basis.identity()
    for pista, mute in zip(datos.nla_tracks, silencio):
        pista.mute = mute
    hechos = {}
    for clip in sorted(clips, key=lambda c: not c.ciclo):
        corre, baja, tramos = resolver(ob, clip, hechos)
        if clip.ciclo:
            hechos[clip] = corre, baja
        escribir(ob, clip, corre, baja)
        print("PLANTADO %-28s corre %4.1f cm  cadera %4.1f cm  apoyos %s" % (
            clip.nombre, max(np.linalg.norm(v, axis=1).max() for v in corre.values()) * 100, baja.max() * 100,
            " ".join("%s:%s" % (lado[0], ",".join("%d-%d" % t for t in tramos[lado])) for lado in PIES)))
