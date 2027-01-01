"""Suaviza la corrección de un cuerpo que avanza, sobre una copia. No alisa el movimiento: alisa lo que la persona cambió respecto del original.

Así el paso conserva su ritmo y las poses corregidas casi toda su fuerza, y lo que se corrigió en pocos cuadros entra y sale de a poco.
"""
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from . import convertir as V
from . import curvas as K
from . import manijas as M
from . import orejas
from . import poses as P

FUERZA = 25.0             # la del panel: con ella, `SUAVE` queda como está
SUAVE = .5                # cuánto pesa no dar tirones frente a respetar las poses corregidas
SIN_TOCAR = .06           # peso de una pose sin corregir que está entre poses corregidas: casi siempre es un olvido
ALREDEDOR = .02           # y de cada cuadro que no es pose: tira de a poco hacia el original
VUELTA = .12              # después de la última pose corregida se vuelve antes al original, sin rebotar
FIRME = 300.0             # la primera y la última no se mueven: ahí se une con el trote
CAMBIO = .004, np.radians(1.5)       # metros y giro desde los que una pose cuenta como corregida
APOYO = .012, .045        # metros por cuadro y alto de los dedos en el original: el pie está apoyado
RASANTE = .035            # metros: en el aire, los dedos no bajan de aquí, salvo que el original lo haga
SUELTA = 5                # cuadros en que un pie toma o deja el lugar donde se corrigió
LEVANTA = .015            # metros: una pose que sube los dedos más que esto sobre el original saca ese pie del suelo
CORRE = .04               # metros: y una que lo corre más que esto de donde el clip lo tiene sujeto (su primera o última pose), también
LLEGA = .01               # metros que puede faltarle a una pierna antes de bajar la cadera
PIES = {"pie-izq": ("LeftToes", "LeftFoot"), "pie-der": ("RightToes", "RightFoot")}


def vector(q):
    """Un giro como eje por ángulo, por el camino corto."""
    q = q if q.w >= 0 else -q
    eje, angulo = q.to_axis_angle()
    return np.array(eje) * angulo


def giro(v):
    v = Vector(v)
    return Quaternion(v.normalized(), v.length) if v.length > 1e-8 else Quaternion()


def en_rumbo(v, rumbos):
    """Vectores del mundo, un cuadro por fila, vistos desde un camino que lleva girado `rumbos`. Con `-rumbos`, de vuelta."""
    c, s = np.cos(rumbos), np.sin(rumbos)
    return np.column_stack([v[:, 0] * c + v[:, 1] * s, v[:, 1] * c - v[:, 0] * s, v[:, 2]])


def pesos(cambio, claves, n, minimo):
    """Cuánto creerle a cada cuadro. `cambio`: cuánto se apartó del original en cada uno."""
    w = np.full(n, ALREDEDOR)
    tocadas = [c for c in claves if cambio[c] > minimo]
    for c in claves:
        w[c] = 1 if c in tocadas else SIN_TOCAR if tocadas and tocadas[0] < c < tocadas[-1] else ALREDEDOR
    entre = [c for c in range(n) if tocadas and tocadas[0] < c < tocadas[-1] and c not in claves]
    w[entre] = 0
    if tocadas:
        w[tocadas[-1] + 1:] = VUELTA
    return w


def alisar(x, w, suave, ciclo):
    """La curva más pareja que pasa cerca de `x` donde `w` pesa."""
    n = len(x)
    x = x * (w > 0)[:, None]
    if ciclo:
        m = n - 1
        d = np.array([np.roll([1, -2, 1] + [0] * (m - 3), k) for k in range(m)])
        y = np.linalg.solve(np.diag(w[:m]) + suave * d.T @ d, w[:m, None] * x[:m])
        return np.vstack([y, y[:1]])
    w = w.copy()
    x[[0, -1]], w[[0, -1]] = 0, FIRME
    d = np.diff(np.eye(n), 2, axis=0)
    return np.linalg.solve(np.diag(w) + suave * d.T @ d, w[:, None] * x)


def leer(accion, densas, n):
    """Lo que vale cada manija en cada cuadro; lo que no tiene curva, como en `densas`."""
    fuera = {h: v.copy() for h, v in densas.items()}
    for fc in K.curvas(accion):
        fuera[fc.data_path.split('"')[1]][:, fc.array_index + (0 if fc.data_path.endswith("location") else 3)] = [fc.evaluate(c) for c in range(n)]
    return fuera


def apoyos(dedos):
    """Tramos (desde, hasta) en que ese pie apoya en el original."""
    v = np.linalg.norm(np.diff(dedos, axis=0), axis=1)
    quieto = (np.minimum(np.append(v, 9), np.insert(v, 0, 9)) < APOYO[0]) & (dedos[:, 2] < APOYO[1])
    tramos, desde = [], None
    for k, q in enumerate([*quieto, False]):
        if q and desde is None:
            desde = k
        if not q and desde is not None:
            tramos, desde = [*tramos, (desde, k - 1)] if k - desde > 2 else tramos, None
    return tramos


def sueltos(tramos, corre, claves, n, ciclo):
    """(los mismos tramos sin las poses en que la persona sacó el pie del suelo, esas poses). De cada tramo queda el pedazo más largo, que
    termina a medio camino de la pose levantada: lo demás es para despegar o llegar."""
    fuera, todas = [], []
    for a, b in tramos:
        fijo = not ciclo and (a == 0 or b == n - 1)
        vuela = [c for c in claves if a <= c <= b and (corre[c][2] > LEVANTA or fijo and np.linalg.norm(corre[c][:2]) > CORRE)]
        todas += vuela
        antes = lambda c: max([k for k in claves if k < c], default=0)
        luego = lambda c: min([k for k in claves if k > c], default=n - 1)
        desdes, hastas = [a, *((c + luego(c) + 1) // 2 for c in vuela)], [*((c + antes(c)) // 2 for c in vuela), b]
        desde, hasta = max(zip(desdes, hastas), key=lambda t: t[1] - t[0])
        if hasta > desde:
            fuera.append((desde, hasta))
    return fuera, todas


def suelo(tramos, n, ciclo, corridos=None):
    """1 mientras apoya, y de a poco hasta 0 a los lados. En un ciclo, el último cuadro es otra vez el primero."""
    w = np.zeros(n)
    for a, b in tramos:
        for k in range(n):
            lejos = min(max(a - j, j - b, 0) for j in ([k + d * (n - 1) for d in corridos or (0, -1, 1)] if ciclo else (k,)))
            x = np.clip(1 - lejos / SUELTA, 0, 1)
            w[k] = max(w[k], x * x * (3 - 2 * x))
    return w


def pie(ob, nombre, base, suya, claves, suave, ciclo, rumbos):
    """Las matrices del pie en el mundo: mientras apoya queda en un solo lugar y sólo gira sobre la punta; en el aire sigue a la corrección."""
    huesos, n = ob.data.bones, len(base)
    reposo = huesos[nombre].matrix_local
    punta = reposo.inverted() @ huesos[PIES[nombre][0]].head_local
    A, B = ([reposo @ Matrix(m) for m in K.matrices(v)] for v in (base, suya))
    pa, pb = (np.array([m @ punta for m in X]) for X in (A, B))
    corre = pb - pa
    gira = np.array([vector(b.to_quaternion() @ a.to_quaternion().inverted()) for a, b in zip(A, B)])
    w = np.maximum(pesos(np.linalg.norm(corre, axis=1), claves, n, CAMBIO[0]), pesos(np.linalg.norm(gira, axis=1), claves, n, CAMBIO[1]))
    tramos, vuela = sueltos(apoyos(pa), corre, claves, n, ciclo)
    firme = suelo(tramos, n, ciclo)
    for c in vuela:                    # en una pose levantada manda la persona: el suelo la suelta antes de llegar a ella
        cerca = min((max(a - c, c - b) for a, b in tramos if not a <= c <= b), default=1)
        x = np.clip(np.abs(np.arange(n) - c) / cerca, 0, 1)
        firme *= x * x * (3 - 2 * x)
    fijo = np.zeros((n, 3))
    for a, b in tramos:
        cerca = [c for c in claves if a - 1 <= c <= b + 2 and c not in vuela and np.linalg.norm(corre[c]) > CAMBIO[0]]
        if cerca:
            lugar = np.array([*np.mean([corre[c][:2] for c in cerca], axis=0), 0])
            for d in (0, -1, 1) if ciclo else (0,):          # el mismo apoyo, visto una vuelta antes o después
                fijo += en_rumbo(lugar[None], np.array([d * rumbos[-1]])) * suelo([(a, b)], n, ciclo, [d])[:, None]
    lisa, vuelta = (en_rumbo(alisar(en_rumbo(v, rumbos), w, suave, ciclo), -rumbos) for v in (corre, gira))
    vuelta[:, :2] *= 1 - firme[:, None]
    lugar = pa + fijo * firme[:, None] + lisa * (1 - firme[:, None])
    if not ciclo:                      # por si apoya justo en la unión
        rampa = np.clip(np.minimum(np.arange(n), np.arange(n)[::-1]) / 2, 0, 1)[:, None]
        lugar = pa + (lugar - pa) * rampa
    hundido = np.minimum(pa[:, 2], RASANTE) - lugar[:, 2]
    lugar[:, 2] = np.maximum(lugar[:, 2], np.minimum(pa[:, 2], RASANTE)) if hundido.max() > 0 else lugar[:, 2]
    fuera = []
    for k in range(n):
        q = giro(vuelta[k]) @ A[k].to_quaternion()
        m = q.to_matrix().to_4x4()
        m.translation = Vector(lugar[k]) - q @ punta
        fuera.append(m)
    return K.numeros([reposo.inverted() @ m for m in fuera]), tramos


def referencia(accion, original):
    """Contra qué se mira lo que corrigió la persona: la versión de la que partió, si la hay (`une`), o el original. Nada, si ninguna dura lo mismo."""
    for otra in (bpy.data.actions.get(accion.get("une", "")), original):
        if otra is not None and otra != accion and K.largo(otra) == K.largo(accion):
            return otra
    return None


def guardar_base(accion):
    """Una copia quieta de `accion`, para comparar con ella lo que la persona le corrija encima. No sale en las listas."""
    nombre = "base-" + accion.name
    if nombre in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[nombre])
    base = accion.copy()
    base.name, base.use_fake_user = nombre, True
    base.golpe_poses.clear()
    for dato in ("origen", "clip", "une"):
        if dato in base:
            del base[dato]
    accion["une"] = base.name
    return base


def suavizar(ob, accion, original, fuerza=FUERZA, cuantas=12):
    """Devuelve (la copia suavizada, los tramos en que apoya cada pie). La corrección no cambia."""
    n, ciclo, suave = K.largo(accion) + 1, P.es_ciclo(accion.name), SUAVE * fuerza / FUERZA
    P.mostrar(ob, original)
    base = {h: K.numeros(v) for h, v in V.propias(ob, P.muestrear(ob, M.del_juego(ob), range(n))).items()}
    parte = referencia(accion, original)
    if parte is not None and parte != original:               # sus puntas ya están unidas al trote: valen las de ella
        base, original = leer(parte, base, n), parte
    suya = leer(accion, base, n)
    claves = sorted({p.cuadro for p in accion.golpe_poses} | set(P.sueltos(accion)))
    rumbos = P.rumbos(accion, n)
    nueva = {h: v.copy() for h, v in base.items()}
    tramos = {}
    for h in M.VISIBLES:
        if h in PIES:
            nueva[h], tramos[h] = pie(ob, h, base[h], suya[h], claves, suave, ciclo, rumbos)
            continue
        corre = suya[h][:, :3] - base[h][:, :3]
        gira = np.array([vector(Quaternion(a).normalized().inverted() @ Quaternion(b).normalized()) for a, b in zip(base[h][:, 3:], suya[h][:, 3:])])
        ejes = np.array(ob.data.bones[h].matrix_local.to_3x3())
        suelta = M.cuelga(h) is None and rumbos[-1]           # está en el mundo: lo que se le suma dobla con el camino
        visto = en_rumbo(corre @ ejes.T, rumbos) if suelta else corre
        lisa = alisar(visto, pesos(np.linalg.norm(corre, axis=1), claves, n, CAMBIO[0]), suave, ciclo)
        nueva[h][:, :3] += en_rumbo(lisa, -rumbos) @ ejes if suelta else lisa
        gira = alisar(gira, pesos(np.linalg.norm(gira, axis=1), claves, n, CAMBIO[1]), suave, ciclo)
        nueva[h][:, 3:] = [tuple(Quaternion(q) @ giro(v)) for q, v in zip(base[h][:, 3:], gira)]
    copia = accion.copy()
    copia.name, copia.use_fake_user = P.nombre_libre(accion["origen"]), True
    bajar(ob, copia, nueva, tramos, n, ciclo)
    K.escribir(copia, copia.slots[0], nueva, range(n))
    orejas.seguir(ob, copia, original, nueva, ciclo, lambda v, vuelve=1: en_rumbo(v, rumbos * vuelve))
    fijos = [c for c in claves if 0 < c < n - 1] + [c for t in tramos.values() for par in t for c in par]
    titulos = {p.cuadro: p.name for p in accion.golpe_poses}
    fijos = sorted({c for c in fijos if c in titulos or all(abs(c - t) > 1 for t in titulos)})
    cuadros = V.elegir(ob, copia, copia.slots[0], nueva, n, fijos, max(cuantas, len(fijos) + 2))
    copia.golpe_poses.clear()
    for c, titulo in zip(cuadros, V.nombrar(cuadros, None, None, titulos)):
        p = copia.golpe_poses.add()
        p.name, p.cuadro = titulo, c
    P.mostrar(ob, copia)
    return copia, tramos


def bajar(ob, accion, densas, tramos, n, ciclo):
    """Si a una pierna que apoya le falta largo, la cadera baja lo justo, de a poco."""
    arriba = ob.data.bones["cadera"].matrix_local.to_3x3().inverted() @ Vector((0, 0, 1))
    for _ in range(4):
        K.escribir(accion, accion.slots[0], densas, range(n))
        P.mostrar(ob, accion)
        G = P.muestrear(ob, [h for par in PIES.values() for h in par] + list(PIES), range(n))
        falta = np.zeros(n)
        for manija, (_, tobillo) in PIES.items():
            lejos = np.array([(a.translation - b.translation).length for a, b in zip(G[tobillo], G[manija])])
            en_suelo = np.zeros(n, bool)
            for a, b in tramos[manija]:
                en_suelo[a:b + 1] = True
            falta = np.maximum(falta, np.where(en_suelo & (lejos > LLEGA), lejos, 0))
        if falta.max() == 0:
            return
        w = np.where(falta > 0, 1.0, ALREDEDOR)
        baja = np.maximum(alisar(falta[:, None] * 1.5, w, 2.0, ciclo)[:, 0], 0)
        densas["cadera"][:, :3] -= baja[:, None] * np.array(arriba)
