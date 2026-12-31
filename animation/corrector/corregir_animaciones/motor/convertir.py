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
    for nombre in M.CODOS:
        fuera[nombre] = [codo_propio(ob, nombre, mundo["pecho"][k], [G[h][k] for h in M.brazo_de(nombre)]) for k in range(n)]
    for h in G:
        padre = huesos[h].parent
        reposo = huesos[h].matrix_local
        relativo = padre.matrix_local.inverted() @ reposo if padre else reposo
        fuera[h] = [(((G[padre.name][k] @ relativo) if padre else relativo).inverted() @ G[h][k]) if h != "Root" else Matrix() for k in range(n)]
    fuera[M.ARMA] = fuera["Weapon"]
    fuera[M.RUMBO] = [(huesos["Root"].matrix_local.inverted() @ m).to_quaternion().to_matrix().to_4x4() for m in G["Root"]]
    return fuera


def codo_propio(ob, nombre, pecho, brazo):
    huesos = ob.data.bones
    base = pecho @ huesos["pecho"].matrix_local.inverted() @ huesos[nombre].matrix_local
    return Matrix.Translation(base.inverted() @ M.lugar_del_codo(nombre, *brazo))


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
