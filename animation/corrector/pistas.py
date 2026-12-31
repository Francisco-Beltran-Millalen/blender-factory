"""De la pose que sale de Blender al clip del juego: pistas por hueso, recorrido en `Root`, huesos correctivos y marcas. Sin Blender.

    python3 corrector/pistas.py <crudo.npz> <borrador.npz>        (lo llama el addon)

El borrador es lo que recibe `clips/clips.py aprobar`.
"""
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
TALLER = os.path.dirname(AQUI)
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(TALLER, "clips"), os.path.join(TALLER, "espada")]
from archivo_glb import FPS, Archivo  # noqa: E402
from clips import Cuerpo, corto  # noqa: E402

QUIETO_M_S = .12
# Los correctivos (hombro, codo, falda) salen de las fórmulas que comparte el juego. Cuerpo del taller: cuerpo del juego.
FORMULAS = os.path.normpath(os.path.join(TALLER, "..", "..", "combat-godot", "tools"))
CON_CORRECTIVOS = {"humano": "barbarian"}


def cuaternion(r):
    k = np.array([[r[0, 0] - r[1, 1] - r[2, 2], 0, 0, 0],
                  [r[0, 1] + r[1, 0], r[1, 1] - r[0, 0] - r[2, 2], 0, 0],
                  [r[0, 2] + r[2, 0], r[1, 2] + r[2, 1], r[2, 2] - r[0, 0] - r[1, 1], 0],
                  [r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1], np.trace(r)]]) / 3
    return np.linalg.eigh(k)[1][:, -1]


def liso(v, n=15):
    """El primer valor y el último quedan iguales: `Root` empieza y termina debajo de la cadera, y dos clips seguidos no saltan."""
    nucleo = np.hanning(n)
    return np.convolve(np.pad(v, n // 2, "reflect", reflect_type="odd"), nucleo / nucleo.sum(), "valid")


def reposos(g):
    """La pose de unión de cada hueso, desde la piel: los nodos pueden guardar otra."""
    piel = g.j["skins"][0]
    m = g._valores(piel["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1).astype(float)
    return {g.nodos[n]["name"]: np.linalg.inv(x) for n, x in zip(piel["joints"], m)}


def pistas(base, union, D):
    """Las pistas de cada hueso, respecto de su padre, desde lo que se movió cada uno."""
    G = {h: np.einsum("nij,jk->nik", v.astype(float), union[h]) for h, v in D.items()}
    nombre = [n.get("name") for n in base.nodos]
    fuera = {}
    for i, h in enumerate(nombre):
        if h not in G:
            continue
        padre = nombre[base.padre[i]]
        local = np.linalg.inv(G[padre]) @ G[h] if padre in G else G[h]
        q = np.array([cuaternion(m[:3, :3] / np.linalg.norm(m[:3, :3], axis=0)) for m in local])
        for k in range(1, len(q)):
            if q[k] @ q[k - 1] < 0:
                q[k] = -q[k]
        fuera[h + "|translation"] = local[:, :3, 3].astype(np.float32)
        fuera[h + "|rotation"] = q.astype(np.float32)
        fuera[h + "|scale"] = np.ones((len(q), 3), np.float32)
    return fuera


def pisadas(D, union):
    fuera = {}
    for lado, clave in (("Left", "foot-l"), ("Right", "foot-r")):
        x = np.stack([(D[lado + h].astype(float) @ union[lado + h])[:, :3, 3] for h in ("Foot", "Toes")], 1)
        v = np.linalg.norm(np.diff(x[:, 1, ::2], axis=0), axis=1) * FPS
        quieto = np.r_[v[0], np.minimum(v[1:], v[:-1]), v[-1]] < QUIETO_M_S
        tramos, ini = [], None
        for i, q in enumerate(np.r_[quieto, False]):
            if q and ini is None:
                ini = i
            elif not q and ini is not None:
                if i - ini > 2:
                    tramos.append([round(ini / FPS, 4), round((i - 1) / FPS, 4)])
                ini = None
        fuera[clave] = tramos
    return fuera


def por(a, b):
    """Producto de cuaterniones xyzw, cuadro a cuadro."""
    (ax, ay, az, aw), (bx, by, bz, bw) = a.T, b.T
    return np.stack([aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz], 1)


def girar(p, rumbo):
    """En un clip que gira, el giro lo lleva `Root`: la cadera queda respecto de él. El cuerpo no cambia de lugar."""
    giro = np.array([cuaternion(m[:3, :3]) for m in rumbo.astype(float)])
    giro = np.stack([0 * giro[:, 1], giro[:, 1], 0 * giro[:, 1], giro[:, 3]], 1)
    giro /= np.linalg.norm(giro, axis=1)[:, None]
    for k in range(1, len(giro)):
        if giro[k] @ giro[k - 1] < 0:
            giro[k] = -giro[k]
    if np.degrees(2 * np.arccos(np.clip(np.abs(giro[:, 3]), 0, 1))).max() < .5:
        return
    al_reves = giro * [-1, -1, -1, 1]
    t = p["Hips|translation"].astype(float)
    p["Hips|translation"] = por(por(al_reves, np.c_[t, 0 * t[:, 0]]), giro)[:, :3].astype(np.float32)
    p["Hips|rotation"] = por(al_reves, p["Hips|rotation"].astype(float)).astype(np.float32)
    p["Root|rotation"] = giro.astype(np.float32)


def recorrido(p):
    """El camino pasa de la cadera a `Root`, suavizado, igual que en `espada/empaquetar.py`."""
    x, z = (liso(p["Hips|translation"][:, i].astype(float)) for i in (0, 2))
    p["Hips|translation"][:, 0] -= x
    p["Hips|translation"][:, 2] -= z
    p["Root|translation"] = np.stack([x - x[0], 0 * x, z - z[0]], 1).astype(np.float32)
    p["Root|rotation"] = np.repeat([[0, 0, 0, 1.]], len(z), 0).astype(np.float32)


def correctivos(cuerpo, p):
    if cuerpo not in CON_CORRECTIVOS:
        return {}
    if not os.path.isdir(FORMULAS):
        sys.exit("Faltan las fórmulas de los huesos correctivos: " + FORMULAS)
    sys.path[:0] = [os.path.join(TALLER, "combate"), os.path.join(FORMULAS, "cuerpo"), os.path.join(FORMULAS, "poses")]
    import hornear
    hornear.preparar(CON_CORRECTIVOS[cuerpo])
    return hornear.trabajo(p)


def marcar(datos, D, union, antes, mismo_largo):
    """Las fases salen de las poses y los apoyos se miden. Lo que no se puede medir se conserva si el clip dura lo mismo."""
    fases = ("windup", "release", "recover")
    m = {"windup": 0} if datos["corte"] is not None or "windup" in antes else {}
    m |= {k: v for k, v in (("release", datos["corte"]), ("recover", datos["recupera"])) if v is not None}
    m |= pisadas(D, union)
    otras = {k: v for k, v in antes.items() if k not in m and k not in fases}
    if mismo_largo or set(otras) <= {"lead-right"}:
        return m | otras
    print("Cambió el largo: se pierden las marcas " + ", ".join(sorted(set(otras) - {"lead-right"})), file=sys.stderr)
    return m | {k: v for k, v in otras.items() if k == "lead-right"}


def armar(crudo):
    with np.load(crudo) as z:
        datos, D = json.loads(str(z["datos"])), {k: z[k] for k in z.files if k != "datos"}
    rumbo = D.pop("rumbo", None)
    como = datos.get("como") or datos["origen"]           # un clip nuevo toma el esqueleto de otro, no sus marcas
    f = Cuerpo(datos["cuerpo"]).exigir(como)
    union = reposos(f.glb)
    p = pistas(f.glb, union, D)
    largo = len(p["Hips|translation"])
    marcas = marcar(datos, D, union, {} if datos.get("como") else f.marcas.get(corto(como), {}), largo == f.glb.cuadros(como))
    recorrido(p)
    if rumbo is not None:
        girar(p, rumbo)
    p.update(correctivos(datos["cuerpo"], p))
    suyas = set(f.glb.leer(como))
    return {k: datos[k] for k in ("clip", "origen", "cuerpo")} | {"marcas": marcas}, {k: np.asarray(v, np.float32) for k, v in p.items() if k in suyas}


if __name__ == "__main__":
    datos, p = armar(sys.argv[1])
    os.makedirs(os.path.dirname(os.path.abspath(sys.argv[2])), exist_ok=True)
    np.savez_compressed(sys.argv[2], datos=json.dumps(datos, ensure_ascii=False), **p)
    print(f"{datos['clip']}: {len(p['Hips|translation']) / FPS:.2f} s, {datos['marcas']}")
