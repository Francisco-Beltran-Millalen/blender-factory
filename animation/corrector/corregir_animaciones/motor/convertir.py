"""Un clip del juego, con una clave por cuadro, pasa a manijas con pocas poses."""
import json

import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import curvas as K
from . import manijas as M
from . import poses as P

SEPARA = 2             # cuadros, como mínimo, entre dos poses
PRINCIPALES = ("cadera", "pecho", "espada", "pie-izq", "pie-der")
PRINCIPALES_LIBRE = ("cadera", "pecho", "mano-izq", "mano-der", "pie-izq", "pie-der")
RECTO = np.radians(1)              # un ciclo que dobla menos que esto va derecho
QUE_AVANZAN = ("cadera", "pie-izq", "pie-der", M.RUMBO)       # las que no cuelgan de otra
PARTE_DOBLADA = np.radians(30)     # con la pierna casi recta, el IK puede doblar la rodilla al revés: se le da un comienzo ya doblado
RODILLA = .04          # metros: lo más que una rodilla se aparta entre dos poses
PESO = {"punta": .5, "pie-izq": 1.5, "pie-der": 1.5}      # la punta barre metros: medio de ella pesa como uno del cuerpo


def principales(ob):
    return PRINCIPALES if M.con_arma(ob) else PRINCIPALES_LIBRE


def propias(ob, G):
    """La pose propia (`matrix_basis`) de cada hueso y manija en cada cuadro, para que el cuerpo quede como en `G`."""
    huesos, n = ob.data.bones, len(G["Hips"])
    mundo = {h: list(v) for h, v in G.items()}
    fuera = {}
    for nombre in M.armazon():
        padre = M.cuelga(nombre)
        reposo = huesos[nombre].matrix_local
        relativo = huesos[padre].matrix_local.inverted() @ reposo if padre else reposo
        mundo[nombre], fuera[nombre] = [], []
        for k in range(n):
            base = (mundo[padre][k] @ relativo) if padre else relativo
            meta = G[M.copia(nombre)][k].copy()
            if nombre == "cabeza" and not M.con_arma(ob):      # sólo gira: guardar su lugar haría creer que el ciclo salta
                meta = meta.to_quaternion().to_matrix().to_4x4()
                meta.translation = base.translation
            if nombre == "pecho":
                meta = Matrix.Translation(base.translation) @ meta.to_quaternion().to_matrix().to_4x4()
            mundo[nombre].append(meta)
            fuera[nombre].append(base.inverted() @ meta)
    for nombre in ("muneca-izq", "palma-der", "cuello", *(M.DE_LA_ESPADA if M.con_arma(ob) else ())):
        fuera[nombre] = [Matrix() for _ in range(n)]
    for nombre in M.DOBLECES:
        fuera[nombre] = [codo_propio(ob, nombre, mundo[M.cuelga(nombre)][k], [G[h][k] for h in M.brazo_de(nombre)]) for k in range(n)]
    for h in G:
        padre = huesos[h].parent
        reposo = huesos[h].matrix_local
        relativo = padre.matrix_local.inverted() @ reposo if padre else reposo
        fuera[h] = [(((G[padre.name][k] @ relativo) if padre else relativo).inverted() @ G[h][k]) if h != "Root" else Matrix() for k in range(n)]
    for lado, _ in M.RODILLAS.values():
        fuera[lado + "LowerLeg"] = ya_doblada(fuera[lado + "LowerLeg"])
    for nombre, lado in M.HOMBROS.items():
        fuera[nombre] = [hombro_propio(ob, nombre, b) for b in fuera[lado + "Shoulder"]]
    fuera[M.RUMBO] = [huesos["Root"].matrix_local.inverted() @ m for m in G["Root"]]
    if M.con_arma(ob):
        fuera[M.ARMA] = fuera["Weapon"]
        fuera[M.RUMBO] = [m.to_quaternion().to_matrix().to_4x4() for m in fuera[M.RUMBO]]
    return fuera


def ya_doblada(propias):
    """La misma canilla, con la rodilla doblada al menos `PARTE_DOBLADA` hacia donde dobla en este clip. No se ve: la pierna la resuelve el IK."""
    giros = []
    for m in propias:
        q = m.to_quaternion()
        eje, angulo = (q if q.w >= 0 else -q).to_axis_angle()
        giros.append(np.array(eje) * angulo)
    dobladas = [v for v in giros if np.linalg.norm(v) > PARTE_DOBLADA]
    if not dobladas:
        return propias
    hacia = np.sum(dobladas, axis=0)
    hacia = hacia / np.linalg.norm(hacia)
    fuera = []
    for m, v in zip(propias, giros):
        v = v + hacia * max(0, PARTE_DOBLADA - v @ hacia)
        n = Matrix.Rotation(np.linalg.norm(v), 4, v / np.linalg.norm(v))
        n.translation = m.translation
        fuera.append(n)
    return fuera


def codo_propio(ob, nombre, padre, brazo):
    huesos = ob.data.bones
    base = padre @ huesos[M.cuelga(nombre)].matrix_local.inverted() @ huesos[nombre].matrix_local
    return Matrix.Translation(base.inverted() @ M.lugar_del_codo(nombre, *brazo))


def hombro_propio(ob, nombre, clavicula):
    """La manija, donde nace el brazo con esa pose propia de la clavícula. Las dos cuelgan del pecho."""
    huesos, lado = ob.data.bones, M.HOMBROS[nombre]
    reposo = huesos[lado + "Shoulder"].matrix_local
    return Matrix.Translation(huesos[nombre].matrix_local.inverted() @ reposo @ clavicula @ reposo.inverted() @ huesos[lado + "UpperArm"].head_local)


def con_hombros(ob, claves):
    """Le agrega las manijas de los hombros a poses guardadas antes de que existieran. `claves`: {hueso: lugar y giro}, de una pose o de varias."""
    for nombre, lado in M.HOMBROS.items():
        if nombre not in claves:
            v = np.atleast_2d(claves[lado + "Shoulder"])
            nuevas = K.numeros([hombro_propio(ob, nombre, Matrix(m)) for m in K.matrices(v)])
            claves[nombre] = nuevas if np.ndim(claves[lado + "Shoulder"]) == 2 else nuevas[0]
    return claves


def apuntar(ob, nombre, meta):
    """Gira la manija de un codo o una rodilla, en la pose que está en pantalla, hasta que la articulación queda en `meta`."""
    pb, (raiz, medio, punta) = ob.pose.bones[nombre], (ob.pose.bones[h] for h in M.brazo_de(nombre))
    for _ in range(6):
        eje = (punta.head - raiz.head).normalized()
        plano = lambda p: (p - raiz.head) - eje * (p - raiz.head).dot(eje)
        a, b = plano(medio.head), plano(meta)
        if min(a.length, b.length) < .003 or (a - b).length < 1e-4:
            break
        giro = Matrix.Rotation(np.arctan2(eje.dot(a.cross(b)), a.dot(b)), 3, eje)
        m = pb.matrix.copy()
        m.translation = raiz.head + giro @ (m.translation - raiz.head)
        pb.matrix = m
        bpy.context.view_layer.update()


def con_rodillas(ob, claves):
    """Lo mismo que `con_hombros`, con las rodillas. Mira cada pose puesta en el cuerpo: dónde queda la rodilla depende de la cadera y del pie."""
    if all(r in claves for r in M.RODILLAS):
        return claves
    una = np.ndim(claves["cadera"]) == 1
    v = {h: np.atleast_2d(x) for h, x in claves.items()}
    nuevas = {r: np.tile([0, 0, 0, 1.0, 0, 0, 0], (len(v["cadera"]), 1)) for r in M.RODILLAS}
    ata = {r: next(c for c in ob.pose.bones[M.copia(r)].constraints if c.type == "IK") for r in M.RODILLAS}
    M.activar(ob, True)
    if ob.animation_data:
        ob.animation_data.action = None
    for k in range(len(v["cadera"])):
        for h, x in v.items():
            ob.pose.bones[h].location, ob.pose.bones[h].rotation_quaternion = x[k][:3], x[k][3:]
        for r in ata.values():
            r.pole_target = None
        bpy.context.view_layer.update()
        metas = {r: ob.pose.bones[M.copia(r)].head.copy() for r in ata}
        lugar = {r: codo_propio(ob, r, ob.pose.bones[M.cuelga(r)].matrix, [ob.pose.bones[h].matrix for h in M.brazo_de(r)]).translation for r in ata}
        for r, c in ata.items():
            c.pole_target, c.pole_subtarget = ob, r
            ob.pose.bones[r].location = lugar[r]
        bpy.context.view_layer.update()
        for r in ata:
            apuntar(ob, r, metas[r])
            nuevas[r][k][:3] = ob.pose.bones[r].location
    claves.update({r: x[0] if una else x for r, x in nuevas.items()})
    return claves


def lugares(ob, v):
    """Dónde quedan de verdad la punta, el puño, la cadera, el pecho y los pies, encadenando las manijas."""
    huesos, mundo, fuera = ob.data.bones, {}, {}
    for nombre in principales(ob):
        padre = M.cuelga(nombre)
        reposo = np.array(huesos[nombre].matrix_local)
        relativo = np.linalg.inv(np.array(huesos[padre].matrix_local)) @ reposo if padre else reposo
        mundo[nombre] = (mundo[padre] @ relativo if padre else relativo) @ K.matrices(v[nombre])
        fuera[nombre] = mundo[nombre][:, :3, 3]
    if "espada" not in mundo:
        for nombre, dedos in (("pie-izq", "LeftToes"), ("pie-der", "RightToes")):          # un pie resbala por la punta aunque el tobillo esté bien
            punta = huesos[nombre].matrix_local.inverted() @ huesos[dedos].head_local
            fuera[nombre + "-punta"] = (mundo[nombre] @ np.array([*punta, 1]))[:, :3]
    else:
        punta = np.linalg.inv(np.array(huesos["espada"].matrix_local)) @ np.array(huesos[M.PUNTA].matrix_local)
        fuera["punta"] = (mundo["espada"] @ punta)[:, :3, 3]
    fuera["frente"] = (mundo["pecho"] @ np.array([P.PALANCA, 0, P.PALANCA, 1]))[:, :3]
    return fuera


def desvio(ob, accion, densas, n):
    """Cuánto se aparta del original, en metros, lo peor de cada cuadro."""
    leidas = {h: np.zeros((n, 7)) for h in principales(ob)}
    for fc in K.curvas(accion):
        hueso = fc.data_path.split('"')[1]
        if hueso in leidas:
            leidas[hueso][:, fc.array_index + (0 if fc.data_path.endswith("location") else 3)] = [fc.evaluate(c) for c in range(n)]
    a, b = lugares(ob, leidas), lugares(ob, densas)
    return np.max([np.linalg.norm(a[k] - b[k], axis=1) * PESO.get(k, 1.0) for k in a], axis=0)


def rodillas(ob, accion, n):
    """Dónde queda cada rodilla en cada cuadro, ya con la pierna resuelta."""
    M.activar(ob, True)                      # todavía no tiene poses: `mostrar` la tomaría por un original
    K.asignar(ob, accion)
    return [np.array([m.translation for m in v]) for v in P.muestrear(ob, [M.copia(r) for r in M.RODILLAS], range(n)).values()]


def elegir(ob, accion, ranura, densas, n, fijos, cuantas):
    """Poses en los cuadros `fijos` y, de a una, donde el movimiento más se aparta del original. En un cuerpo que avanza se agregan, aunque
    pasen de `cuantas`, las que hagan falta para que ninguna rodilla se aparte más de `RODILLA`."""
    if not P.viaja(accion):
        return por_desvio(ob, accion, ranura, densas, n, fijos, cuantas)
    K.escribir(accion, ranura, densas, range(n))
    meta = rodillas(ob, accion, n)
    cuadros = por_desvio(ob, accion, ranura, densas, n, fijos, cuantas)
    while len(cuadros) < n:
        peor = np.max([np.linalg.norm(a - b, axis=1) for a, b in zip(meta, rodillas(ob, accion, n))], axis=0)
        peor[cuadros] = 0
        if peor.max() < RODILLA:
            break
        cuadros = sorted([*cuadros, int(peor.argmax())])
        K.escribir(accion, ranura, densas, cuadros)
        K.tangentes(accion, densas)
    return cuadros


def por_desvio(ob, accion, ranura, densas, n, fijos, cuantas):
    cuadros = sorted({0, n - 1, *(c for c in fijos if 0 < c < n - 1)})
    separa = 1 if P.viaja(accion) else SEPARA          # un paso cambia en dos cuadros: el pie rueda, planta y suelta
    while True:
        K.escribir(accion, ranura, densas, cuadros)
        if P.viaja(accion):
            K.tangentes(accion, densas)
        if len(cuadros) >= cuantas:
            return cuadros
        peor = desvio(ob, accion, densas, n)
        for c in cuadros:
            peor[max(0, c - separa):c + separa + 1] = 0
        if peor.max() < .005:
            return cuadros
        cuadros = sorted([*cuadros, int(peor.argmax())])


def nombrar(cuadros, corte, recupera, propios=None):
    """Cómo se llama cada pose según la fase en que cae. `propios`: {cuadro: nombre}, si el clip los trae."""
    fuera, cuenta = [], {}
    for i, c in enumerate(cuadros):
        if propios is not None:
            titulo = propios.get(c, "Pose")
        elif i == 0:
            titulo = "Guardia"
        elif i == len(cuadros) - 1:
            titulo = "Otra vez en guardia"
        elif corte is None:
            titulo = "Pose"
        elif c == corte:
            titulo = "Sale el corte"
        elif c == recupera:
            titulo = "Fin del corte"
        else:
            titulo = "Carga" if c < corte else "Corte" if c < recupera else "Vuelta"
        cuenta[titulo] = cuenta.get(titulo, 0) + 1
        fuera.append(titulo if cuenta[titulo] == 1 else f"{titulo} {cuenta[titulo]}")
    return fuera


def camino(ob, densas):
    """Lo que avanza el cuerpo de la primera pose a la última, en los ejes de cada manija que no cuelga de otra."""
    giro = {h: ob.data.bones[h].matrix_local.to_3x3() for h in QUE_AVANZAN}
    d = giro[M.RUMBO] @ Matrix.Translation(densas[M.RUMBO][-1][:3] - densas[M.RUMBO][0][:3]).translation
    return {h: list(g.inverted() @ d) for h, g in giro.items()}


def vuelta(ob, densas):
    """Lo mismo que `camino` en un ciclo que dobla: (cuánto gira en total, {manija: lo que lleva su primera pose a la última})."""
    reposo = {h: ob.data.bones[h].matrix_local for h in (*QUE_AVANZAN, "cabeza")}
    a, b = (Matrix(m.tolist()) for m in K.matrices(densas[M.RUMBO][[0, -1]]))
    todo = reposo[M.RUMBO] @ b @ a.inverted() @ reposo[M.RUMBO].inverted()
    dobla = todo.to_euler().z
    if abs(dobla) < RECTO:
        return 0.0, {}
    lleva = {h: todo if h != "cabeza" else todo.to_3x3().to_4x4() for h in reposo}         # la cabeza sólo gira
    sin_lugar = {h: reposo[h].to_3x3().to_4x4() if h == "cabeza" else reposo[h] for h in reposo}
    return dobla, {h: np.array(sin_lugar[h].inverted() @ lleva[h] @ sin_lugar[h]).ravel().tolist() for h in reposo}


def parejo(raiz, dobla):
    """El mismo camino a velocidad constante: derecho o, si `dobla`, sobre un arco."""
    a, b, n = raiz[0].copy(), raiz[-1].translation.copy(), len(raiz) - 1
    todo = b - a.translation
    for k, m in enumerate(raiz):
        u = k / n
        if not dobla:
            m.translation = a.translation.lerp(b, u)
            continue
        parte = np.sin(dobla * u / 2) / np.sin(dobla / 2)
        va = Matrix.Rotation(dobla * (u - 1) / 2, 3, "Z") @ Vector((todo.x, todo.y, 0)) * parte + Vector((0, 0, todo.z * u))
        raiz[k] = Matrix.Translation(a.translation + va) @ Matrix.Rotation(dobla * u, 4, "Z") @ a.to_3x3().to_4x4()


ESPEJO = Matrix.Diagonal((-1, 1, 1, 1))


def reflejar(ob, G):
    """El mismo movimiento hacia el otro lado: cada hueso toma, en espejo, lo que hace su par."""
    par = {h: h.replace("Left", "Right") if "Left" in h else h.replace("Right", "Left") for h in G}
    reposo = {h: ob.data.bones[h].matrix_local for h in G}
    return {h: [ESPEJO @ m @ reposo[par[h]].inverted() @ ESPEJO @ reposo[h] for m in G[par[h]]] for h in G}


def otro_pie(raiz, G):
    """Un ciclo empezado en la otra pisada, medio ciclo después: en espejo queda en la misma fase que los demás."""
    largo = len(raiz) - 1
    medio, vuelta = largo // 2, raiz[-1] @ raiz[0].inverted()
    atras = (raiz[medio] @ raiz[0].inverted()).inverted()
    return {h: [atras @ (v[medio + k] if medio + k <= largo else vuelta @ v[medio + k - largo]) for k in range(largo + 1)] for h, v in G.items()}


def al_juego(ob, accion, espejo=False):
    """La corrección, hueso por hueso y cuadro por cuadro, con el avance otra vez en `Root`. Devuelve {hueso: lugar y giro propios}."""
    huesos, n = ob.data.bones, K.largo(accion) + 1
    P.mostrar(ob, accion)
    G = P.muestrear(ob, [*M.del_juego(ob), M.RUMBO], range(n))
    raiz = G.pop(M.RUMBO)
    if P.es_ciclo(accion.name):                    # en un ciclo se avanza siempre a la misma velocidad
        parejo(raiz, accion.get("dobla", 0.0))
    G["Root"] = raiz
    if espejo:
        G = reflejar(ob, otro_pie(raiz, G) if P.es_ciclo(accion.name) else G)
    fuera = {}
    for h in G:
        padre, reposo = huesos[h].parent, huesos[h].matrix_local
        relativo = padre.matrix_local.inverted() @ reposo if padre else reposo
        fuera[h] = K.numeros([((G[padre.name][k] @ relativo) if padre else relativo).inverted() @ G[h][k] for k in range(n)])
    return fuera


def corregir(ob, original, marcas, cuantas):
    """Una acción nueva con manijas, a K.partir de un clip del juego. El original no cambia."""
    M.activar(ob, False)
    K.asignar(ob, original)
    n = K.largo(original) + 1
    G = P.muestrear(ob, M.del_juego(ob), range(n))
    densas = {h: K.numeros(b) for h, b in propias(ob, G).items()}
    clip = original.get("clip", original.name)
    accion = bpy.data.actions.new(P.nombre_libre(clip))
    accion.use_fake_user = True
    accion["origen"] = original.name
    propios = None
    if not M.con_arma(ob):
        propios = {0: "Empieza", n - 1: "Termina", **{int(c): t for c, t in json.loads(original.get("poses", "{}")).items()}}
        accion["avance"] = camino(ob, densas) if P.es_ciclo(clip) else {}
        dobla, gira = vuelta(ob, densas) if P.es_ciclo(clip) else (0.0, {})
        if dobla:
            accion["dobla"], accion["vuelta"] = dobla, gira
    ranura = accion.slots.new("OBJECT", ob.name)
    corte, recupera = marcas.get("release"), marcas.get("recover")
    cuadros = elegir(ob, accion, ranura, densas, n, [*(propios or ()), *(c for c in (corte, recupera) if c is not None)], cuantas)
    accion.golpe_poses.clear()
    for c, titulo in zip(cuadros, nombrar(cuadros, corte, recupera, propios)):
        p = accion.golpe_poses.add()
        p.name = titulo
        p.cuadro = c
        p.papel = "CORTE" if c == corte else "FIN" if c == recupera else "NADA"
    P.mostrar(ob, accion)
    return accion
