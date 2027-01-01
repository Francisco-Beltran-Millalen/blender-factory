"""Corta los clips de `atomicas.py`, los mide y los deja en `espada/work/atomicas/`. No toca la biblioteca oficial.

    python3 espada/atomicas_empaquetar.py

Sale `longsword.glb`, sobre el esqueleto neutro, y `humano_longsword.glb`, los mismos clips con los huesos de ayuda del humano, para verlos.
`longsword_moves.json` dice de qué guardia sale y a cuál llega cada golpe: con eso se arma el árbol (`labs/sword/longsword_tree.gd` del taller de Godot).
Falla si un clip no cumple `REGLAS`.
"""
import glob
import json
import os
import sys
import tomllib
from concurrent.futures import ProcessPoolExecutor

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
TALLER = os.path.dirname(AQUI)
sys.path[:0] = [os.path.join(TALLER, "clips"), os.path.join(TALLER, "corrector")]
import piezas  # noqa: E402
import pistas  # noqa: E402
from archivo_glb import FPS, Archivo  # noqa: E402
from clips import Cuerpo, corto, escribir_json, mal_nombre, toml  # noqa: E402

CRUDO, SALIDA = os.path.join(AQUI, "work", "crudo"), os.path.join(AQUI, "work", "atomicas")
CUERPO = ("Hips", "Chest", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot", "Weapon")
HOJA = .97
REGLAS = {              # medida: (lo peor que se acepta, qué es)
    "union": (.1, "cm entre el final de una pieza y el principio de la siguiente"),
    "guardia": (1.0, "cm entre los extremos del clip y la guardia que dice"),
    "salto": (5.0, "cm que sube o baja la cadera en un cuadro"),
    "tiron": (3.0, "cm por cuadro que cambia la velocidad de la cadera"),
    "patina": (1.2, "cm por cuadro que se arrastra un pie apoyado"),
    "cabeza": (14.0, "cm, como mínimo, de la hoja al centro de la cabeza"),
    "suelo": (-1.0, "cm, como mínimo, de la punta al suelo"),
}


def leer(ruta):
    datos, p = pistas.armar(ruta)
    return datos["origen"], p, datos["marcas"]


def lugares(g, p):
    return {h: g.lugar(p, h) * 100 for h in (*CUERPO, "Root", "LeftToes", "RightToes")}


def respecto(x, f):
    """La pose vista desde `Root`: lo que tiene que coincidir para pasar de un clip a otro."""
    return np.array([x[h][f] - x["Root"][f] * [1, 0, 1] for h in CUERPO])


def punta(g, p):
    a = g.lugar(p, "Weapon")
    q = np.array([[0, HOJA, 0]] * len(a))
    i, giros = g.nodo["Weapon"], []
    while i is not None:
        giros.append(p.get(g.nodos[i]["name"] + "|rotation"))
        i = g.padre.get(i) if isinstance(g.padre, dict) else (g.padre[i] if g.padre[i] is not None and g.padre[i] >= 0 else None)
    for r in giros:
        if r is None:
            continue
        r = np.broadcast_to(r, (len(a), 4)).astype(float)
        v, w = r[:, :3], r[:, 3:]
        q = q + 2 * np.cross(v, np.cross(v, q) + w * q)
    return a * 100, (a + q) * 100


def medir(g, p, x):
    y, m = x["Hips"][:, 1], {}
    m["salto"] = np.abs(np.diff(y)).max()
    m["tiron"] = np.abs(np.diff(y, 2)).max()
    arrastra = [0.0]
    for l in ("Left", "Right"):
        alto = x[l + "Toes"][:, 1] - x[l + "Toes"][:, 1].min()
        baja = alto < .8                     # apoyado: en el suelo desde el cuadro anterior y hasta el siguiente
        paso = np.linalg.norm(np.diff(x[l + "Toes"][:, ::2], axis=0), axis=1)
        arrastra.append(paso[1:-1][baja[:-3] & baja[1:-2] & baja[2:-1] & baja[3:]].max(initial=0))
    m["patina"] = max(arrastra)
    a, b = punta(g, p)
    c = x["Head"] + [0, 10, 0]
    t = np.clip(((c - a) * (b - a)).sum(1) / ((b - a) ** 2).sum(1), 0, 1)[:, None]
    m["cabeza"] = np.linalg.norm(c - a - t * (b - a), axis=1).min()
    m["suelo"] = b[:, 1].min()
    m["m/s"] = np.linalg.norm(np.diff(b, axis=0), axis=1).max() * FPS / 100
    return m


def main():
    with open(os.path.join(AQUI, "atomicas.toml"), "rb") as fh:
        T = tomllib.load(fh)
    with ProcessPoolExecutor(4) as varios:
        clips = {n: (p, m) for n, p, m in varios.map(leer, sorted(glob.glob(os.path.join(CRUDO, "longsword-*.npz"))))}
    os.makedirs(SALIDA, exist_ok=True)
    f = Cuerpo(piezas.FUENTE).exigir("longsword-slash-right")
    neutra, humano = os.path.join(SALIDA, "longsword.glb"), os.path.join(SALIDA, "humano_longsword.glb")
    piezas.neutro(f.ruta, neutra)
    gn, gh = Archivo(neutra), Archivo(f.ruta)
    for c in gh.clips():
        gh.quitar(c)
    X = {n: lugares(f.glb, p) for n, (p, _) in clips.items()}
    guardia = {g: respecto(X[f"longsword-guard-{g}-loop"], 0) for g in T["guardia"]}
    lejos = lambda a, b: np.linalg.norm(a - b, axis=1).max()
    estandar, marcas, malas, avisos = toml("estandar.toml"), {}, [], []
    print(f"{'clip':34s}{'s':>6s}" + "".join(f"{k:>9s}" for k in (*REGLAS, 'm/s', 'avanza')))
    for n, (p, m) in clips.items():
        x, corta = X[n], piezas.se_corta(m, len(p["Hips|translation"]))
        partes = piezas.cortar(n, p, m) if corta else {n: (piezas.al_origen({k: v for k, v in p.items() if not piezas.DEL_CUERPO.search(k)}), {k: m[k] for k in ("foot-l", "foot-r")})}
        enteras = piezas.cortar(n, p, m, ayudas=True) if corta else {n: (piezas.al_origen(p), None)}
        nombre = n.removeprefix("longsword-")
        if corta:
            de, a = T["golpe"][nombre]["de"], T["golpe"][nombre]["a"]
        elif n.endswith("-loop"):
            de = a = nombre.split("-")[1]
        else:
            _, de, _, a = nombre.split("-")
        r = medir(f.glb, p, x)
        r["guardia"] = max(lejos(respecto(x, 0), guardia[de]), lejos(respecto(x, -1), guardia[a]))
        L = [lugares(gn, q) for q, _ in partes.values()]
        r["union"] = max([lejos(respecto(u, -1), respecto(v, 0)) for u, v in zip(L, L[1:])], default=0)
        r["avanza"] = p["Root|translation"][-1, 2] * 100
        print(f"{nombre:34s}{(len(p['Hips|translation']) - 1) / FPS:6.2f}" + "".join(f"{r[k]:9.1f}" for k in (*REGLAS, "m/s", "avanza")))
        dueño = "entero" in T["golpe"].get(nombre, {})          # hecho a mano: se avisa y no se discute
        (avisos if dueño else malas).extend(f"{nombre}: {r[k]:.1f} {que}" for k, (tope, que) in REGLAS.items() if (r[k] < tope if k in ("cabeza", "suelo") else r[k] > tope))
        for parte, (q, pisa) in partes.items():
            mal = mal_nombre(corto(parte).removesuffix("-telegraph").removesuffix("-strike").removesuffix("-recovery"), estandar)
            malas += [f"{parte}: {mal}"] if mal else []
            gn.poner(parte, q)
            gh.poner(parte, enteras[parte][0])
            marcas[corto(parte)] = pisa
    escribir_json(os.path.join(SALIDA, "longsword_moves.json"), {
        "guards": list(T["guardia"]), "moves": {n: {"from": g["de"], "to": g["a"]} for n, g in T["golpe"].items()}}, indent=1)
    gn.guardar()
    gh.guardar(humano)
    for r in (neutra, humano):
        escribir_json(r[:-4] + "_markers.json", {"fps": FPS, "clips": marcas}, separators=(",", ":"))
    print(f"{len(gn.clips())} clips en {os.path.relpath(SALIDA, TALLER)}")
    print("\n".join(["aviso " + x for x in avisos] + (["FALLA " + x for x in malas] or ["todo bien"])))
    sys.exit(1 if malas else 0)


if __name__ == "__main__":
    main()
