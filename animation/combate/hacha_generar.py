"""Genera la biblioteca `axe` del bárbaro, sus marcadores y `hacha_info.json`.

    python3 hacha_generar.py --clips axe-guard,axe-chop    resuelve y mide sólo esos (y sus antecesores), en caché
    python3 hacha_generar.py --armar                       junta lo resuelto en `barbarian_axe.glb`
    python3 hacha_generar.py --clips axe-guard --prueba    además escribe `work/anim4/prueba.glb`
"""
import hashlib
import json
import os
import pickle
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import numpy as np  # noqa: E402

import hacha_agarre  # noqa: E402
import hacha_brazos  # noqa: E402
import hacha_fichas  # noqa: E402
import hacha_medir  # noqa: E402
from glb import Glb, escribir  # noqa: E402
from hacha_anim import Espera, Hacha  # noqa: E402
from motor import Cuerpo, mat, quat  # noqa: E402

JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot")))
CARPETA = os.path.join(JUEGO, "assets", "characters", "barbarian")
SALIDA = os.path.join(JUEGO, "work", "anim4")
CACHE = os.path.join(SALIDA, "cache")
VIEJOS = ("axe-light-right", "axe-light-left", "axe-pommel", "axe-pommel-hold-loop")


def pistas(cuerpo, cuadros):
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


def codigo():
    h = b""
    for n in ("hacha_agarre.py", "hacha_brazos.py", "hacha_anim.py", "hacha_medir.py", "motor.py", "animar.py"):
        with open(os.path.join(AQUI, n), "rb") as fh:
            h += fh.read()
    return h


class Taller:
    def __init__(self):
        self.c = Cuerpo(os.path.join(CARPETA, "barbarian.glb"))
        self.agarre = hacha_agarre.Agarre(self.c)
        self.brazos = hacha_brazos.Brazos(self.c, self.agarre)
        self.fichas = hacha_fichas.CLIPS
        self.hechos = {}
        self.firma = codigo()

    def resolver(self, nombre):
        """Clip resuelto: dict(locs, medidas, apoyos, marks, estados, x_guardia). Se guarda por contenido."""
        if nombre in self.hechos:
            return self.hechos[nombre]
        f = dict(self.fichas[nombre])
        previo = f.get("previo") or f.get("espera_de")
        antes = self.resolver(previo) if previo else None
        guardia = self.resolver("axe-guard") if nombre != "axe-guard" else None
        firma = self.firma + pickle.dumps((f, antes and antes["firma"], guardia and guardia["firma"]))
        firma = hashlib.md5(firma).hexdigest()
        ruta = os.path.join(CACHE, firma + ".pickle")
        if os.path.exists(ruta):
            with open(ruta, "rb") as fh:
                self.hechos[nombre] = pickle.load(fh)
            return self.hechos[nombre]
        marks = f.get("marks")
        if "espera_de" in f:
            anim = Espera(self.animador(previo), f["en"], f.get("dur", 80), f.get("temblor", 1.0))
        else:
            if previo:
                f["inicio"] = antes["estados"][f.get("desde", "recover")]
            anim = Hacha(self.c, self.brazos, f)
        final = guardia["x_guardia"] if guardia and f.get("vuelve", True) and "espera_de" not in f else None
        locs = anim.cuadros(x_final=final) if "espera_de" not in f else anim.cuadros()
        out = dict(firma=firma, locs=locs, apoyos=anim.apoyos(), marks=marks, T=anim.T,
                   medidas=hacha_medir.medir(self.c, self.agarre, anim), estados={}, anim_x=anim.hechos["x"])
        if "espera_de" not in f:
            for clave, t in (marks or {}).items():
                out["estados"][clave] = anim.estado(t)
            out["interno"] = {k: anim.hechos[k] for k in ("canales", "pies", "armas", "x")}
        if nombre == "axe-guard":
            out["x_guardia"] = anim.hechos["x"][0].copy()
            d = anim.hechos["datos"][0]
            origen, base = hacha_agarre.montaje(self.c, locs[0], d["gl"], d["W"])
            out["montaje"] = origen, base
        os.makedirs(CACHE, exist_ok=True)
        with open(ruta, "wb") as fh:
            pickle.dump(out, fh)
        self.hechos[nombre] = out
        return out

    def animador(self, nombre):
        """El animador ya resuelto de un clip, para sostener una pose suya."""
        r = self.resolver(nombre)
        f = dict(self.fichas[nombre])
        if f.get("previo"):
            f["inicio"] = self.resolver(f["previo"])["estados"][f.get("desde", "recover")]
        a = Hacha(self.c, self.brazos, f)
        h = r["interno"]
        locs, torsos = a.cuerpo_sin_brazos(h["canales"], h["pies"])
        a.hechos = dict(h, locs=locs, torsos=torsos)
        return a


def viejos(cuerpo, anims, marcas):
    """Conserva tal cual los clips que el juego todavía nombra y aún no tienen reemplazo."""
    ruta = os.path.join(CARPETA, "barbarian_axe.glb")
    g = Glb(ruta)
    nombres = [n.get("name") for n in g.j["nodes"]]
    with open(os.path.join(CARPETA, "barbarian_axe_markers.json"), encoding="utf-8") as fh:
        antes = json.load(fh)["clips"]
    for a in g.j["animations"]:
        nombre = a["name"]
        if nombre not in VIEJOS or nombre in anims:
            continue
        datos = {(cuerpo.n[nombres[i]], r): v for (i, r), (_, v) in g.animacion(nombre).items()}
        anims[nombre] = {i: tuple(datos[i, r] for r in ("translation", "rotation", "scale")) for i in cuerpo.piel}
        if nombre in antes:
            marcas[nombre] = antes[nombre]


def euler(R):
    x = np.arcsin(np.clip(-R[1, 2], -1, 1))
    return np.degrees([x, np.arctan2(R[0, 2], R[2, 2]), np.arctan2(R[1, 0], R[1, 1])]).round(2).tolist()


def informe(taller):
    origen, base = taller.resolver("axe-guard")["montaje"]
    punto = lambda p: (origen + base @ np.array(p, float)).round(4).tolist()
    y0, y1, z = hacha_agarre.FILO
    info = dict(hueso="LeftHand", origen=origen.round(6).tolist(), base_columnas=base.T.round(6).tolist(),
                euler_yxz_grados=euler(base), cuaternion_xyzw=quat(base).round(6).tolist(),
                filo_en_hueso=[punto((0, y0, z)), punto((0, y1, z))],
                martillo_en_hueso=[punto((0, .66, hacha_agarre.MARTILLO)), punto((0, .82, hacha_agarre.MARTILLO))],
                cabeza_en_hueso=[punto((0, y0, .06)), punto((0, y1, .06))],
                puno_en_hueso=taller.agarre.puno["Left"].round(4).tolist())
    with open(os.path.join(SALIDA, "hacha_info.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, indent=1)


def main():
    args = sys.argv[1:]
    taller = Taller()
    os.makedirs(SALIDA, exist_ok=True)
    if "--clips" in args:
        nombres = args[args.index("--clips") + 1].split(",")
    else:
        nombres = list(taller.fichas)
    for nombre in nombres:
        r = taller.resolver(nombre)
        print(hacha_medir.linea(nombre, r["T"], r["medidas"]), flush=True)
    informe(taller)
    if "--prueba" not in args and "--armar" not in args:
        return
    anims, marcas, medidas = {}, {}, {}
    for nombre in nombres:
        r = taller.resolver(nombre)
        clave = nombre + "-loop" if taller.fichas[nombre].get("ciclo") else nombre
        anims[clave] = pistas(taller.c, r["locs"])
        marcas[clave.removesuffix("-loop")] = dict(r["marks"] or {}, **r["apoyos"])
        medidas[nombre] = r["medidas"]
    if "--prueba" in args:
        escribir(os.path.join(SALIDA, "prueba.glb"), taller.c.glb, anims)
        return
    viejos(taller.c, anims, marcas)
    escribir(os.path.join(CARPETA, "barbarian_axe.glb"), taller.c.glb, anims)
    with open(os.path.join(CARPETA, "barbarian_axe_markers.json"), "w", encoding="utf-8") as fh:
        json.dump({"fps": 60, "clips": marcas}, fh)
    with open(os.path.join(SALIDA, "medidas.json"), "w", encoding="utf-8") as fh:
        json.dump(medidas, fh, indent=1)


if __name__ == "__main__":
    main()
