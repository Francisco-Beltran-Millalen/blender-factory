"""Un clip del juego, con una clave por cuadro, pasa a manijas con pocas poses."""
import bpy
import numpy as np
from mathutils import Matrix

from . import curvas as K
from . import manijas as M
from . import poses as P

SEPARA = 2             # cuadros, como mínimo, entre dos poses
PRINCIPALES = ("cadera", "pecho", "espada", "pie-izq", "pie-der")
PESO = {"punta": .5, "pie-izq": 1.5, "pie-der": 1.5}      # la punta barre metros: medio de ella pesa como uno del cuerpo


def propias(ob, G):
    """La pose propia (`matrix_basis`) de cada hueso y manija en cada cuadro, para que el cuerpo quede como en `G`."""
    huesos, n = ob.data.bones, len(G["Hips"])
    mundo = {h: list(v) for h, v in G.items()}
    fuera = {}
    for nombre in [*M.PRIMERAS, "mano-der", *M.OCULTAS]:
        padre = M.cuelga(nombre)
        reposo = huesos[nombre].matrix_local
        relativo = huesos[padre].matrix_local.inverted() @ reposo if padre else reposo
        mundo[nombre], fuera[nombre] = [], []
        for k in range(n):
            base = (mundo[padre][k] @ relativo) if padre else relativo
            meta = G[M.copia(nombre)][k].copy()
            if nombre == "pecho":
                meta = Matrix.Translation(base.translation) @ meta.to_quaternion().to_matrix().to_4x4()
            mundo[nombre].append(meta)
            fuera[nombre].append(base.inverted() @ meta)
    for nombre in ("muneca-izq", "palma-der", "cuello", *M.DE_LA_ESPADA):
        fuera[nombre] = [Matrix() for _ in range(n)]
    for nombre in M.DOBLECES:
        fuera[nombre] = [codo_propio(ob, nombre, mundo[M.cuelga(nombre)][k], [G[h][k] for h in M.brazo_de(nombre)]) for k in range(n)]
    for h in G:
        padre = huesos[h].parent
        reposo = huesos[h].matrix_local
        relativo = padre.matrix_local.inverted() @ reposo if padre else reposo
        fuera[h] = [(((G[padre.name][k] @ relativo) if padre else relativo).inverted() @ G[h][k]) if h != "Root" else Matrix() for k in range(n)]
    for nombre, lado in M.HOMBROS.items():
        fuera[nombre] = [hombro_propio(ob, nombre, b) for b in fuera[lado + "Shoulder"]]
    fuera[M.ARMA] = fuera["Weapon"]
    fuera[M.RUMBO] = [(huesos["Root"].matrix_local.inverted() @ m).to_quaternion().to_matrix().to_4x4() for m in G["Root"]]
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
    for nombre in ("cadera", "pecho", "espada", "pie-izq", "pie-der"):
        padre = M.cuelga(nombre)
        reposo = np.array(huesos[nombre].matrix_local)
        relativo = np.linalg.inv(np.array(huesos[padre].matrix_local)) @ reposo if padre else reposo
        mundo[nombre] = (mundo[padre] @ relativo if padre else relativo) @ K.matrices(v[nombre])
        fuera[nombre] = mundo[nombre][:, :3, 3]
    punta = np.linalg.inv(np.array(huesos["espada"].matrix_local)) @ np.array(huesos[M.PUNTA].matrix_local)
    fuera["punta"] = (mundo["espada"] @ punta)[:, :3, 3]
    fuera["frente"] = (mundo["pecho"] @ np.array([P.PALANCA, 0, P.PALANCA, 1]))[:, :3]
    return fuera


def desvio(ob, accion, densas, n):
    """Cuánto se aparta del original, en metros, lo peor de cada cuadro."""
    leidas = {h: np.zeros((n, 7)) for h in PRINCIPALES}
    for fc in K.curvas(accion):
        hueso = fc.data_path.split('"')[1]
        if hueso in leidas:
            leidas[hueso][:, fc.array_index + (0 if fc.data_path.endswith("location") else 3)] = [fc.evaluate(c) for c in range(n)]
    a, b = lugares(ob, leidas), lugares(ob, densas)
    return np.max([np.linalg.norm(a[k] - b[k], axis=1) * PESO.get(k, 1.0) for k in a], axis=0)


def elegir(ob, accion, ranura, densas, n, fijos, cuantas):
    """Poses en los cuadros `fijos` y, de a una, donde el movimiento más se aparta del original."""
    cuadros = sorted({0, n - 1, *(c for c in fijos if 0 < c < n - 1)})
    while True:
        K.escribir(accion, ranura, densas, cuadros)
        if len(cuadros) >= cuantas:
            return cuadros
        peor = desvio(ob, accion, densas, n)
        for c in cuadros:
            peor[max(0, c - SEPARA):c + SEPARA + 1] = 0
        if peor.max() < .005:
            return cuadros
        cuadros = sorted([*cuadros, int(peor.argmax())])


def nombrar(cuadros, corte, recupera):
    """Cómo se llama cada pose según la fase en que cae."""
    fuera, cuenta = [], {}
    for i, c in enumerate(cuadros):
        if i == 0:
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
    ranura = accion.slots.new("OBJECT", ob.name)
    corte, recupera = marcas.get("release"), marcas.get("recover")
    cuadros = elegir(ob, accion, ranura, densas, n, [c for c in (corte, recupera) if c is not None], cuantas)
    accion.golpe_poses.clear()
    for c, titulo in zip(cuadros, nombrar(cuadros, corte, recupera)):
        p = accion.golpe_poses.add()
        p.name = titulo
        p.cuadro = c
        p.papel = "CORTE" if c == corte else "FIN" if c == recupera else "NADA"
    P.mostrar(ob, accion)
    return accion
