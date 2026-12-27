"""Genera los golpes caminados de la espada y los mete en `<cuerpo>_extra.glb` sin tocar los demás clips.

    python3 generar_espada.py [barbarian goblin] [--seco]

`--seco` sólo mide y deja el resultado en `work/anim5/<cuerpo>_prueba.glb`.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import numpy as np  # noqa: E402

from caminar import Caminante, mezcla  # noqa: E402
from congelar_espada import pistas  # noqa: E402
from fichas_espada import CLIPS, ESTOCADA_TRONCO, GOBLIN  # noqa: E402
from glb import Glb, escribir  # noqa: E402
from libre import crear  # noqa: E402
from medir_espada import medir  # noqa: E402
from motor import Cuerpo, mat, quat  # noqa: E402

JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot")))


def poses(cuerpo, glb, clip):
    """Las poses locales de un clip, emparejando huesos por nombre."""
    pista = glb.animacion(clip)
    largo = max(len(v) for _, v in pista.values())
    cuadros = [tuple(x.copy() for x in cuerpo.reposo) for _ in range(largo)]
    for (nodo, ruta), (_, val) in pista.items():
        i = cuerpo.n[glb.j["nodes"][nodo]["name"]]
        for f, loc in enumerate(cuadros):
            v = val[min(f, len(val) - 1)].astype(float)
            if ruta == "rotation":
                loc[1][i] = mat(v)
            else:
                loc[0 if ruta == "translation" else 2][i] = v
    return cuadros


def muestreo(cuadros):
    def en(f):
        f = float(np.clip(f, 0, len(cuadros) - 1))
        i = int(f)
        u = f - i
        a = cuadros[i]
        if u < 1e-6:
            return a
        b = cuadros[i + 1]
        R = a[1].copy()
        for k in range(len(R)):
            if not np.allclose(a[1][k], b[1][k]):
                R[k] = mezcla(a[1][k], b[1][k], u)
        return a[0] * (1 - u) + b[0] * u, R, a[2] * (1 - u) + b[2] * u

    return en


def fuentes(cuerpo, nombre):
    base = Glb(os.path.join(JUEGO, "assets", "characters", nombre, nombre + ".glb"))
    congelada = Glb(os.path.join(AQUI, f"fuente_espada_{nombre}.glb"))
    out = {c: (base, c) for c in ("2h-swing-right", "2h-swing-left")}
    for a in congelada.j["animations"]:
        out[a["name"]] = (congelada, a["name"])
    listas = {}

    def de(clip):
        if clip not in listas:
            if clip == "estocada":
                listas[clip] = muestreo(crear(cuerpo, ESTOCADA_TRONCO, {}).cuadros()[0])
            else:
                listas[clip] = muestreo(poses(cuerpo, *out[clip]))
        return listas[clip]

    return de


def a_pistas(cuerpo, cuadros):
    out = {}
    for i in cuerpo.piel:
        T = np.array([loc[0][i] for loc in cuadros])
        S = np.array([loc[2][i] for loc in cuadros])
        R = np.array([quat(loc[1][i]) for loc in cuadros])
        for k in range(1, len(R)):
            if R[k] @ R[k - 1] < 0:
                R[k] = -R[k]
        out[i] = (T, R, S)
    return out


def apoyos(estados, lado):
    tramos, desde = [], None
    for t, e in enumerate(estados + [None]):
        firme = e is not None and not e[lado]["aire"] and e[lado]["p"] >= 0
        if firme and desde is None:
            desde = t
        elif not firme and desde is not None:
            tramos.append([round(desde / 60, 4), round((t - 1) / 60, 4)])
            desde = None
    return tramos


def generar(nombre, seco=False):
    carpeta = os.path.join(JUEGO, "assets", "characters", nombre)
    cuerpo = Cuerpo(os.path.join(carpeta, nombre + ".glb"))
    andar, de = Caminante(cuerpo), fuentes(cuerpo, nombre)
    hechos, finales, anims, marcas, medidas = {}, {}, {}, {}, {}
    for clip, ficha in CLIPS.items():
        if nombre == "goblin" and clip not in GOBLIN:
            continue
        if "hold_of" in ficha:
            origen_ficha = CLIPS[ficha["hold_of"]]
            cuadros, estados = andar.sostener(origen_ficha, *hechos[ficha["hold_of"]])
            marca = {}
        else:
            origen = finales[ficha["sigue"]] if "sigue" in ficha else andar.inicio()
            fuente = de(ficha["fuente"])
            cuadros, estados = andar.clip(ficha, origen, fuente)
            finales[clip] = andar.final(ficha, cuadros, estados)
            hechos[clip] = (origen, fuente, cuadros, estados)
            marca = dict(ficha["marks"])
        marca["foot-l"], marca["foot-r"] = apoyos(estados, "Left"), apoyos(estados, "Right")
        clave = clip.removesuffix("-loop")
        marcas[clave] = marca
        anims[clip] = a_pistas(cuerpo, cuadros)
        medidas[clip] = medir(andar, cuadros, estados, marca)
        print(nombre, clip, " ".join(f"{k} {v}" for k, v in medidas[clip].items()), flush=True)
    trabajo = os.path.join(JUEGO, "work", "anim5")
    os.makedirs(trabajo, exist_ok=True)
    with open(os.path.join(trabajo, nombre + "_medidas.json"), "w", encoding="utf-8") as fh:
        json.dump(medidas, fh, indent=1)
    if seco:
        ruta = os.path.join(trabajo, nombre + "_prueba.glb")
        escribir(ruta, cuerpo.glb, anims)
        with open(ruta.replace(".glb", "_markers.json"), "w", encoding="utf-8") as fh:
            json.dump({"fps": 60, "clips": marcas}, fh)
        return
    ruta = os.path.join(carpeta, nombre + "_extra.glb")
    previo = Glb(ruta)
    todos = {a["name"]: pistas(previo, a["name"], cuerpo.n) for a in previo.j["animations"]}
    todos.update(anims)
    escribir(ruta, cuerpo.glb, todos)
    ruta_marcas = os.path.join(carpeta, nombre + "_extra_markers.json")
    with open(ruta_marcas, encoding="utf-8") as fh:
        tabla = json.load(fh)
    tabla["clips"].update(marcas)
    with open(ruta_marcas, "w", encoding="utf-8") as fh:
        json.dump(tabla, fh)


def main():
    args = [a for a in sys.argv[1:] if a != "--seco"]
    for nombre in args or ["barbarian", "goblin"]:
        generar(nombre, "--seco" in sys.argv)


if __name__ == "__main__":
    main()
