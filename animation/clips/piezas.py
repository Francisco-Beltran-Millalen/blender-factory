"""Un golpe son tres piezas que se usan por separado: `telegraph` (avisa), `strike` (pega) y `recovery` (vuelve a una postura). Una guardia es
una sola acción y va entera.

    python3 clips/piezas.py <cuerpo> <clip>        corta un golpe, o toma entera una guardia, y lo guarda en `clips/oficial/<set>.glb`

`clips.py aprobar` lo hace solo, y todo lo que cambia un clip ya cortado vuelve a cortarlo.

Las piezas van sobre un esqueleto neutro: sólo los huesos humanoides y `Weapon`. Las ayudas de cada cuerpo (hombros, falda, orejas) no son
movimiento: las pone cada cuerpo al recibir la pieza (`retarget/pieza.py`). Cada pieza parte con `Root` en el origen, y el último cuadro de
una es el primero de la siguiente.
"""
import glob
import os
import re
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from archivo_glb import FPS, Archivo  # noqa: E402
from clips import PERSONAJES, Cuerpo, clasificar, corto, escribir_json, iguales, leer_json, set_de, toml  # noqa: E402

OFICIAL = os.path.join(PERSONAJES, "oficial") if "PERSONAJES" in os.environ else os.path.join(AQUI, "oficial")      # las pruebas no tocan la oficial
FUENTE = "humano"          # el cuerpo del que salen las piezas
FASES = ("telegraph", "strike", "recovery")
ENTEROS = {"guard"}        # grupos de `categorias.toml` cuyos clips ya son una sola acción
DEL_CUERPO = re.compile(r"Fix|Half|Skirt|Tabard|Ear|Tail")


def neutro(ruta, salida):
    """El mismo esqueleto sin los huesos de ayuda y sin clips."""
    g = Archivo(ruta)
    j, piel = g.j, g.j["skins"][0]
    fuera = {i for i, n in enumerate(g.nodos) if DEL_CUERPO.search(n.get("name", ""))}
    mal = [g.nodos[h]["name"] for i in fuera for h in g.nodos[i].get("children", []) if h not in fuera]
    assert not mal, f"de un hueso de ayuda cuelga {mal}"
    uniones = g._valores(piel["inverseBindMatrices"])
    quedan = [k for k, n in enumerate(piel["joints"]) if n not in fuera]
    assert g.nodos[piel["joints"][0]]["name"] == "Root" and quedan[0] == 0
    piel["inverseBindMatrices"] = g._agregar(uniones[quedan], "MAT4")
    nuevo = {v: i for i, v in enumerate(i for i in range(len(g.nodos)) if i not in fuera)}
    piel["joints"] = [nuevo[piel["joints"][k]] for k in quedan]
    if "skeleton" in piel:
        piel["skeleton"] = nuevo[piel["skeleton"]]
    for n in g.nodos:
        if "children" in n:
            n["children"] = [nuevo[h] for h in n["children"] if h not in fuera]
    j["nodes"] = [n for i, n in enumerate(g.nodos) if i not in fuera]
    for s in j["scenes"]:
        s["nodes"] = [nuevo[i] for i in s["nodes"]]
    j["animations"] = []
    g.guardar(salida)


def al_origen(p):
    """La pieza parte con `Root` en el origen y mirando al frente; lo que avanza y gira dentro de ella queda."""
    p = {k: v.astype(float).copy() for k, v in p.items()}
    q0 = p["Root|rotation"][0]
    assert abs(q0[3]) > .9999, "el clip gira: hay que llevar también el rumbo al origen"
    p["Root|translation"] -= p["Root|translation"][0]
    return {k: v.astype(np.float32) for k, v in p.items()}


def apoyos(tramos, a, b):
    r = []
    for d, h in tramos:
        d, h = max(d, a / FPS), min(h, b / FPS)
        if h - d > 2 / FPS:
            r.append([round(d - a / FPS, 4), round(h - a / FPS, 4)])
    return r


def cortar(clip, pistas, marcas, ayudas=False):
    """`ayudas`: con los huesos de ayuda de ese cuerpo, para verlo puesto."""
    n = len(pistas["Hips|translation"])
    bordes = [0, marcas["release"], marcas["recover"], n - 1]
    fuera = {}
    for fase, a, b in zip(FASES, bordes, bordes[1:]):
        p = al_origen({k: v[a:b + 1] for k, v in pistas.items() if ayudas or not DEL_CUERPO.search(k)})
        fuera[f"{corto(clip)}-{fase}"] = p, {k: apoyos(marcas.get(k, []), a, b) for k in ("foot-l", "foot-r")}
    return fuera


def partes(clip, pistas, marcas):
    """Lo que se guarda de un clip: sus tres piezas, o él mismo si es una sola acción."""
    n = len(pistas["Hips|translation"])
    if se_corta(marcas, n):
        return cortar(clip, pistas, marcas)
    return {clip: (al_origen({k: v for k, v in pistas.items() if not DEL_CUERPO.search(k)}), {k: marcas.get(k, []) for k in ("foot-l", "foot-r")})}


def se_guarda(c, clip, f):
    return se_corta(f.marcas.get(corto(clip), {}), f.glb.cuadros(clip)) or clasificar(c.nombre, clip)[1] in ENTEROS


def ruta_de(clip):
    return os.path.join(OFICIAL, set_de(clip, toml("estandar.toml")) + ".glb")


def se_corta(marcas, cuadros):
    return 0 < marcas.get("release", 0) < marcas.get("recover", 0) < cuadros - 1


def guardar(c, clip):
    """Corta el clip oficial y deja sus tres piezas al día. Devuelve los nombres de las que cambiaron."""
    f, ruta = c.exigir(clip), ruta_de(clip)
    marcas = f.marcas.get(corto(clip), {})
    if not se_guarda(c, clip, f):
        sys.exit(f"{clip}: faltan las marcas release y recover, o no dejan lugar a las tres piezas")
    piezas = partes(clip, f.glb.leer(clip), marcas)
    os.makedirs(OFICIAL, exist_ok=True)
    if not os.path.exists(ruta):
        neutro(f.ruta, ruta)
    g, tabla, cambian = Archivo(ruta), leer_json(ruta[:-4] + "_markers.json", {"fps": FPS, "clips": {}}), []
    for nombre, (p, m) in piezas.items():
        if nombre in g.clips() and iguales(g.leer(nombre), p) and tabla["clips"].get(corto(nombre)) == m:
            continue
        g.poner(nombre, p)
        tabla["clips"][corto(nombre)] = m
        cambian.append(nombre)
    if cambian:
        g.guardar()
        escribir_json(ruta[:-4] + "_markers.json", tabla, separators=(",", ":"))
    return cambian


def quitar(clip):
    ruta = ruta_de(clip)
    if not os.path.exists(ruta):
        return
    g, tabla = Archivo(ruta), leer_json(ruta[:-4] + "_markers.json")
    for nombre in [n for n in g.clips() if n == clip or n in {f"{corto(clip)}-{x}" for x in FASES}]:
        g.quitar(nombre)
        tabla["clips"].pop(corto(nombre), None)
    g.guardar()
    escribir_json(ruta[:-4] + "_markers.json", tabla, separators=(",", ":"))


def guardados():
    """Los clips que ya están en la biblioteca, en piezas o enteros."""
    nombres = {n for r in glob.glob(os.path.join(OFICIAL, "*.glb")) for n in Archivo(r).clips()}
    return sorted({n.rsplit("-", 1)[0] if n.endswith(FASES) else n for n in nombres})


def al_dia(c):
    """Vuelve a cortar lo ya cortado, por si cambió su golpe."""
    return [n for clip in guardados() for n in guardar(c, clip)] if c.nombre == FUENTE else []


def revisar(c):
    """Las piezas dicen lo mismo que su golpe, y cada una empieza donde termina la anterior."""
    if c.nombre != FUENTE:
        return []
    mal = []
    for clip in guardados():
        f, g = c.donde(clip), Archivo(ruta_de(clip))
        marcas = f.marcas.get(corto(clip), {}) if f else {}
        if not f or not se_guarda(c, clip, f):
            mal.append(f"{clip}: tiene piezas, pero ya no hay de dónde cortarlas")
            continue
        for nombre, (p, _) in partes(clip, f.glb.leer(clip), marcas).items():
            if nombre not in g.clips() or not iguales(g.leer(nombre), p):
                mal.append(f"{nombre}: no es lo que dice {clip}. Corre: python3 clips/piezas.py {c.nombre} {clip}")
    return mal


def main():
    cuerpo, clip = sys.argv[1:]
    if cuerpo != FUENTE:
        sys.exit(f"Las piezas salen de {FUENTE}")
    c = Cuerpo(cuerpo)
    print(clip + ":", ", ".join(guardar(c, clip)) or "al día")


if __name__ == "__main__":
    main()
