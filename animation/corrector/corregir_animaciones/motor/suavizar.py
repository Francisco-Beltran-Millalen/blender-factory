"""Suaviza una corrección entera sobre una copia: quita tirones, clava los pies que apoyan y acerca la espada si una mano no llega.
Un frenazo en seco de la espada es a propósito: se conserva en su cuadro y en su lugar, y se suaviza a cada lado por separado.

Trabaja cuadro por cuadro en el espacio del cuerpo, y al final vuelve a dejar pocas poses, para seguir corrigiendo a mano.
"""
import numpy as np
from mathutils import Matrix

from . import convertir as V
from . import curvas as K
from . import manijas as M
from . import poses as P

FUERZA = 25.0            # cuánto pesa no dar tirones frente a parecerse a lo que había
PESO_POSE = {"NADA": 2.0, "CORTE": 8.0, "FIN": 4.0}
PESO_FRENAZO = 400.0
ASPERO = np.radians(5)    # giro que cambia más que esto de un cuadro al otro: ahí manda la suavidad
PESO_PUNTAS = 400.0      # la primera y la última pose no se mueven: ahí se une con otras animaciones
APOYO_M_S = .7           # dedos más lentos que esto y a ras del suelo: el pie está apoyado
APOYO_M = .025
APOYO_CUADROS = 6
ENTRA = 4                # cuadros en que un pie llega a su apoyo o lo deja
FRENA_M_S = 15.0         # más lento que esto no es un frenazo
FRENA = (.5, .25, 3)     # frenazo: de más de la mitad de la rapidez máxima de la punta a menos de un cuarto, en estos cuadros
SIGUEN_DE_LARGO = ("cadera", "cabeza", "pie-izq", "pie-der")          # el cuerpo absorbe el frenazo
DEL_MUNDO = ("cadera", "pecho", "cabeza", "espada", "pie-izq", "pie-der")
PIES = {"pie-izq": "LeftToes", "pie-der": "RightToes"}


def frenazos(punta):
    """Cuadros en que la espada queda clavada de golpe."""
    v = np.linalg.norm(np.diff(punta, axis=0), axis=1)
    alto, bajo, cuadros = FRENA[0] * v.max(), FRENA[1] * v.max(), FRENA[2]
    if v.max() * M.FPS < FRENA_M_S:
        return []
    return [k for k in range(1, len(v)) if v[k] < bajo <= v[k - 1] and v[max(0, k - cuadros):k].max() > alto and v[k:k + cuadros + 1].max() < bajo * 1.5]


def confianza(giros):
    """Cuánto creerle a cada cuadro, de 0 a 1: poco donde la espada o el pecho cambian de giro a los saltos."""
    n = len(giros[0])
    salto = np.zeros(n)
    for q in giros:
        v = [2 * np.arccos(min(1, abs(a @ b))) for a, b in zip(q[1:], q)]
        salto[1:-1] = np.maximum(salto[1:-1], np.abs(np.diff(v)))
    salto = np.max([np.roll(salto, k) for k in (-1, 0, 1)], axis=0)
    return 1 / (1 + (salto / ASPERO) ** 2)


def filtro(n, peso, fuerza, cortes=()):
    """La curva más pareja (sin saltos de aceleración) que sigue cerca de la original. En los `cortes` puede quebrarse."""
    d = np.diff(np.eye(n), 3, axis=0)
    d = d[[i for i in range(n - 3) if not any(i < c < i + 3 for c in cortes)]]
    return np.linalg.solve(np.diag(peso) + fuerza * d.T @ d, np.diag(peso))


def continuo(q):
    q = q.copy()
    for k in range(1, len(q)):
        if q[k] @ q[k - 1] < 0:
            q[k] = -q[k]
    return q


def alisar(v, f):
    """Lugar y giro (7 columnas) por el filtro."""
    fuera = f @ np.concatenate([v[:, :3], continuo(v[:, 3:])], 1)
    fuera[:, 3:] /= np.linalg.norm(fuera[:, 3:], axis=1)[:, None]
    return fuera


def a_matrices(v):
    return [Matrix(m) for m in K.matrices(v)]


def apoyos(alto, x):
    """Tramos [desde, hasta] en que el pie está quieto en el suelo."""
    v = np.linalg.norm(np.gradient(x[:, :2], axis=0), axis=1) * M.FPS
    quieto, tramos, ini = (v < APOYO_M_S) & (alto < APOYO_M), [], None
    for k, q in enumerate([*quieto, False]):
        if q and ini is None:
            ini = k
        elif not q and ini is not None:
            if k - ini >= APOYO_CUADROS:
                tramos.append((ini, k - 1))
            ini = None
    return tramos


def clavar_pies(ob, G, mundo, n):
    """Mientras un pie apoya, giran los talones pero la punta del pie no se corre."""
    fuera = {}
    for pie, dedos in PIES.items():
        hueso = M.copia(pie)
        x = np.array([m.translation for m in G[dedos]])
        palanca = (ob.data.bones[hueso].matrix_local.inverted() @ ob.data.bones[dedos].matrix_local).translation
        piso = ob.data.bones[dedos].head_local.z
        tramos = apoyos(x[:, 2] - piso, x)
        m = a_matrices(mundo[pie])
        ahora = np.array([a @ palanca for a in m])
        corre = np.zeros((n, 3))
        for a, b in tramos:
            clavo = np.median(ahora[a:b + 1], axis=0)
            for k in range(max(0, a - ENTRA), min(n, b + ENTRA + 1)):
                cerca = 1 - max(a - k, k - b, 0) / (ENTRA + 1)
                corre[k] = (clavo - ahora[k]) * cerca * cerca * (3 - 2 * cerca)
        mundo[pie][:, :3] += corre
        fuera[pie] = tramos
    return fuera


def densas_de(ob, accion, n):
    """Cada hueso con clave, cuadro por cuadro, con lo que dicen sus curvas."""
    fuera = {}
    for fc in K.curvas(accion):
        hueso = fc.data_path.split('"')[1]
        i = fc.array_index + (0 if fc.data_path.endswith("location") else 3)
        if hueso not in fuera:
            fuera[hueso] = np.tile([0, 0, 0, 1., 0, 0, 0], (n, 1))
        fuera[hueso][:, i] = [fc.evaluate(c) for c in range(n)]
    for v in fuera.values():
        v[:, 3:] = continuo(v[:, 3:] / np.linalg.norm(v[:, 3:], axis=1)[:, None])
    return fuera


def a_propias(ob, mundo, densas, n):
    """De lugares en el cuerpo a lo que guarda cada manija respecto de su padre."""
    huesos = ob.data.bones
    m = {h: a_matrices(v) for h, v in mundo.items()}
    cuello = a_matrices(densas["cuello"])
    for h in DEL_MUNDO:
        padre = "cuello" if h == "cabeza" else M.cuelga(h)
        rel = (huesos[padre].matrix_local.inverted() if padre else Matrix()) @ huesos[h].matrix_local
        base = [(huesos["cuello"].matrix_local @ cuello[k] if padre == "cuello" else m[padre][k]) @ rel if padre else rel for k in range(n)]
        densas[h] = K.numeros([b.inverted() @ x for b, x in zip(base, m[h])])
        if h in ("pecho", "cabeza"):
            densas[h][:, :3] = 0
        if h == "pecho":                       # el pecho cuelga de la cadera: su lugar sale de ella
            m[h] = [base[k] @ Matrix(K.matrices(densas[h][k:k + 1])[0]) for k in range(n)]


def con_tangentes(accion, densas, cortes):
    """Las asas de cada clave siguen la curva suavizada: con pocas poses se conserva la forma."""
    for fc in K.curvas(accion):
        hueso = fc.data_path.split('"')[1]
        i = fc.array_index + (0 if fc.data_path.endswith("location") else 3)
        v = densas[hueso][:, i]
        d = np.gradient(v)
        ks = fc.keyframe_points
        for j, k in enumerate(ks):
            x, y = k.co
            antes = (x - ks[j - 1].co.x) / 3 if j else 1
            despues = (ks[j + 1].co.x - x) / 3 if j + 1 < len(ks) else 1
            c = round(x)
            llega, sale = (v[c] - v[c - 1], v[c + 1] - v[c]) if c in cortes else (d[c], d[c])
            k.handle_left_type = k.handle_right_type = "FREE" if c in cortes else "ALIGNED"
            k.handle_left, k.handle_right = (x - antes, y - antes * llega), (x + despues, y + despues * sale)


def acercar(ob, accion, n):
    """Cuánto hay que correr la espada, en el cuerpo, para que las dos manos lleguen."""
    G = P.muestrear(ob, ["RightHand", M.AGARRE_DER, "LeftHand", M.AGARRE], range(n))
    falta = np.zeros((n, 3))
    for mano, meta in (("RightHand", M.AGARRE_DER), ("LeftHand", M.AGARRE)):
        falta += [a.translation - b.translation for a, b in zip(G[mano], G[meta])]
    return falta


def suavizar(ob, accion, fuerza=FUERZA, cuantas=14):
    """Devuelve la copia suavizada. La original no cambia."""
    P.mostrar(ob, accion)
    n = K.largo(accion) + 1
    G = P.muestrear(ob, [*DEL_MUNDO, "espada-filo", M.PUNTA, *PIES.values()], range(n))
    densas = densas_de(ob, accion, n)
    peso = np.ones(n)
    for p in accion.golpe_poses:
        peso[p.cuadro] = PESO_POSE[p.papel]
    peso *= confianza([K.numeros(G[h])[:, 3:] for h in ("espada-filo", "pecho")])
    peso[[p.cuadro for p in accion.golpe_poses if p.papel == "CORTE"]] = PESO_POSE["CORTE"]
    peso[[0, -1]] = PESO_PUNTAS
    cortes = frenazos(np.array([m.translation for m in G[M.PUNTA]]))
    seguido = filtro(n, peso, fuerza)
    peso[cortes] = PESO_FRENAZO
    f = filtro(n, peso, fuerza, cortes)
    mundo = {h: alisar(K.numeros(G["espada-filo" if h == "espada" else h]), seguido if h in SIGUEN_DE_LARGO else f) for h in DEL_MUNDO}
    for h in densas:
        if h not in DEL_MUNDO:
            densas[h] = alisar(densas[h], f)
    for h in M.DE_LA_ESPADA:                    # lo retocado ya está dentro de la espada
        densas[h] = np.tile([0, 0, 0, 1., 0, 0, 0], (n, 1))
    tramos = clavar_pies(ob, G, mundo, n)
    nueva = accion.copy()
    nueva.name, nueva.use_fake_user = P.nombre_libre(accion["origen"]), True
    papel = {p.cuadro: (p.name, p.papel) for p in accion.golpe_poses}
    for _ in range(4):
        a_propias(ob, mundo, densas, n)
        K.escribir(nueva, nueva.slots[0], densas, range(n))
        P.mostrar(ob, nueva)
        falta = acercar(ob, nueva, n)
        if np.linalg.norm(falta, axis=1).max() < .004:
            break
        mundo["espada"][:, :3] += filtro(n, np.ones(n), 3.0, cortes) @ falta * 1.3
    fijos = [c for c, (_, que) in papel.items() if que != "NADA"] + cortes
    for borde in sorted({c for t in tramos.values() for par in t for c in par}):          # el pie llega y sale justo en una pose
        if all(abs(borde - c) > 1 for c in [0, n - 1, *fijos]):
            fijos.append(borde)
    cuadros = V.elegir(ob, nueva, nueva.slots[0], densas, n, fijos, max(cuantas, len(fijos) + 6))
    con_tangentes(nueva, densas, cortes)
    nombrar(nueva, cuadros, papel, cortes)
    P.mostrar(ob, nueva)
    return nueva, tramos, cortes


def nombrar(accion, cuadros, papel, cortes):
    corte = next((c for c, (_, q) in papel.items() if q == "CORTE"), None)
    fin = next((c for c, (_, q) in papel.items() if q == "FIN"), None)
    accion.golpe_poses.clear()
    for c, titulo in zip(cuadros, V.nombrar(cuadros, corte, fin)):
        p = accion.golpe_poses.add()
        p.name, p.cuadro, p.papel = "Frena" if c in cortes else titulo, c, papel[c][1] if c in papel else "NADA"
