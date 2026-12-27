"""Resuelve una vez cómo sostiene un cuerpo cada cosa: `personajes/<cuerpo>/agarres.json`, que leen los clips, la muestra y el juego.

    blender -b --factory-startup --python retarget/agarres.py -- humano
"""
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manos as M  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
ARMAS = {"sword-2h": ("Right", "Left"), "sword-1h": ("Right",), "shield": ("Left",), "bow": ("Left",)}


def cargar_armas():
    with open(os.path.join(AQUI, "armas.json"), encoding="utf-8") as fh:
        return json.load(fh)


def arma_en_mano(arma, ejes, escala):
    """(vértices alrededor del origen, eje), en el reposo de una mano con esos ejes"""
    return np.array(arma["vertices"]) * escala @ ejes.T, M.unidad(ejes @ np.array(arma["eje"]))


def aristas(arma):
    return {tuple(sorted(e)) for c in arma["caras"] for e in zip(c, c[1:] + c[:1])}


def resolver(manos, ejes, escala):
    """`ejes`: {lado: los de la mano (dedos, pulgar, palma) con que se llevan los clips}"""
    cuat = lambda pose: {b: [round(v, 5) for v in Matrix(G.tolist()).to_quaternion()] for b, G in pose.items()}
    salida = {"poses": {}, "armas": {}, "ancho_mano": float(np.linalg.norm(manos["Left"].dedo["Index"]["junta"][0] - manos["Left"].dedo["Little"]["junta"][0]) * 1.33)}
    for lado, mano in manos.items():
        salida["poses"].setdefault("open", {})[lado] = cuat({b: np.eye(3) for b in mano.huesos})
        for nombre, p in M.POSES.items():
            salida["poses"].setdefault(nombre, {})[lado] = cuat(M.pose_de(mano, *p, desde_reposo=False))
    for nombre, arma in cargar_armas().items():
        ficha = salida["armas"][nombre] = {"hand": arma["hand"], "escala": escala, "puno": {}, "mide": {}}
        for lado in ARMAS[nombre]:
            mano = manos[lado]
            V, eje = arma_en_mano(arma, ejes[lado], escala)
            corte = M.corte_de(V, aristas(arma), np.zeros(3), eje)
            mango = M.apoyar(mano, M.Mango(np.zeros(3), eje, corte))
            dedos, pulgar = M.cerrar(mano, mango)
            pose = M.pose_de(mano, dedos, pulgar, M.JUNTA, mango.eje)
            salida["poses"].setdefault(nombre, {})[lado] = cuat(pose)
            ficha["puno"][lado], ficha["mide"][lado] = mango.o.round(5).tolist(), M.medir(mano, mango, pose)
            print("AGARRE", nombre, lado, ficha["mide"][lado], "dedos", [[int(g) for g in d] for d in dedos], "pulgar", [int(g) for g in pulgar])
    return salida


def poner_armas(rig, ruta):
    """{nombre: objeto}: cada arma en la mano que la lleva, pesada entera a su hueso."""
    with open(ruta, encoding="utf-8") as fh:
        datos = json.load(fh)
    objetos = {}
    for nombre, arma in cargar_armas().items():
        ficha = datos["armas"][nombre]
        lado = arma["hand"]
        V, _ = arma_en_mano(arma, np.array(datos["ejes"][lado]), ficha["escala"])
        malla = bpy.data.meshes.new(nombre)
        malla.from_pydata((V + ficha["puno"][lado]).tolist(), [], arma["caras"])
        malla.update()
        malla.validate()
        material = bpy.data.materials.new(nombre)
        material.diffuse_color = arma["color"]
        malla.materials.append(material)
        o = objetos[nombre] = bpy.data.objects.new(nombre, malla)
        bpy.context.scene.collection.objects.link(o)
        o.vertex_groups.new(name=lado + "Hand").add(range(len(malla.vertices)), 1.0, "REPLACE")
        o.modifiers.new("Armature", "ARMATURE").object = rig
        o.parent = rig
    return objetos


def main():
    import tomllib
    import llevar as L
    nombre = sys.argv[sys.argv.index("--") + 1]
    with open(os.path.join(AQUI, "cuerpos.toml"), "rb") as fh:
        cuerpos = tomllib.load(fh)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, manos = L.abrir_cuerpo(cuerpos[nombre])
    mio = L.Cuerpo(rig, cuerpos[nombre])
    g = cuerpos["goblin"]
    ejes = {l: mio.marcos[l + "Hand"] * [1, 1, 1 if l == "Left" else -1] for l in ("Left", "Right")}
    datos = resolver(manos, ejes, round(float(mio.brazo / g["brazo"]), 4))
    datos["ejes"] = {l: e.round(6).tolist() for l, e in ejes.items()}
    carpeta = os.path.join(L.ANIMACION, "personajes", nombre)
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, "agarres.json"), "w", encoding="utf-8") as fh:
        json.dump(datos, fh, indent=1)


if __name__ == "__main__":
    main()
