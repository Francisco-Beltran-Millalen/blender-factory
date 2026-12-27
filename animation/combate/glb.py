"""Lee un .glb de personaje y escribe otro sólo con su esqueleto y animaciones (mismos nodos, mismo reposo)."""
import json
import struct

import numpy as np

ANCHO = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
TIPO = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}


class Glb:
    def __init__(self, ruta):
        with open(ruta, "rb") as fh:
            b = fh.read()
        n = struct.unpack("<I", b[12:16])[0]
        self.j = json.loads(b[20:20 + n])
        self.bin = b[28 + n:]

    def datos(self, i):
        a = self.j["accessors"][i]
        v = self.j["bufferViews"][a["bufferView"]]
        k, t = ANCHO[a["type"]], TIPO[a["componentType"]]
        ini = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        paso = v.get("byteStride")
        if paso and paso != k * t().itemsize:
            filas = [np.frombuffer(self.bin, t, k, ini + f * paso) for f in range(a["count"])]
            out = np.array(filas)
        else:
            out = np.frombuffer(self.bin, t, a["count"] * k, ini).reshape(a["count"], k)
        if a.get("normalized"):
            out = out.astype(np.float32) / np.iinfo(t).max
        return out

    def animacion(self, nombre):
        """{(nodo, ruta): (tiempos, valores)}"""
        a = next(a for a in self.j["animations"] if a["name"] == nombre)
        out = {}
        for c in a["channels"]:
            s = a["samplers"][c["sampler"]]
            out[c["target"]["node"], c["target"]["path"]] = (self.datos(s["input"])[:, 0], self.datos(s["output"]))
        return out


def escribir(ruta, base, animaciones, fps=60, compacto=False):
    """`animaciones`: {nombre: {nodo_base: (T[n,3], R[n,4] xyzw, S[n,3])}}. `compacto`: lo que no cambia en todo el clip va en una sola clave."""
    j = base.j
    piel = j["skins"][0]
    huesos = set(piel["joints"])
    padres = {h: i for i, nd in enumerate(j["nodes"]) for h in nd.get("children", [])}
    quedan = set(huesos)
    for h in huesos:
        p = padres.get(h)
        while p is not None:
            quedan.add(p)
            p = padres.get(p)
    orden = sorted(quedan)
    nuevo = {v: i for i, v in enumerate(orden)}
    nodos = []
    for i in orden:
        nd = {k: v for k, v in j["nodes"][i].items() if k not in ("children", "mesh", "skin")}
        hijos = [nuevo[h] for h in j["nodes"][i].get("children", []) if h in quedan]
        if hijos:
            nd["children"] = hijos
        nodos.append(nd)
    blob = bytearray()
    vistas, accesos = [], []

    def agrega(arr, tipo, comp, extremos=False, destino=None):
        arr = np.ascontiguousarray(arr)
        while len(blob) % 4:
            blob.append(0)
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": arr.nbytes}
        if destino:
            v["target"] = destino
        vistas.append(v)
        blob.extend(arr.tobytes())
        a = {"bufferView": len(vistas) - 1, "componentType": comp, "count": len(arr), "type": tipo}
        if extremos:
            m = arr.reshape(len(arr), -1)
            a["min"], a["max"] = m.min(0).tolist(), m.max(0).tolist()
        accesos.append(a)
        return len(accesos) - 1

    ibm = agrega(base.datos(piel["inverseBindMatrices"]).astype(np.float32), "MAT4", 5126)
    pos = agrega(np.zeros((3, 3), np.float32), "VEC3", 5126, True, 34962)
    raiz = next(k for k, h in enumerate(piel["joints"]) if j["nodes"][h]["name"] == "Root")
    idx = np.zeros((3, 4), np.uint8)
    idx[:, 0] = raiz
    peso = np.zeros((3, 4), np.float32)
    peso[:, 0] = 1
    jnt = agrega(idx, "VEC4", 5121, destino=34962)
    wgt = agrega(peso, "VEC4", 5126, destino=34962)
    armadura = next(i for i in quedan if i not in huesos and i not in padres)
    nodos.append({"name": "dummy", "mesh": 0, "skin": 0})
    nodos[nuevo[armadura]].setdefault("children", []).append(len(nodos) - 1)
    anims = []
    tiempos, fijos = {}, {}

    def fijo(val, tipo):
        clave = val[:1].astype(np.float32).tobytes()
        if clave not in fijos:
            fijos[clave] = agrega(val[:1].astype(np.float32), tipo, 5126)
        return fijos[clave]

    for nombre, pistas in animaciones.items():
        n = len(next(iter(pistas.values()))[0])
        if compacto and 1 not in tiempos:
            tiempos[1] = agrega(np.zeros(1, np.float32), "SCALAR", 5126, True)
        if n not in tiempos:
            tiempos[n] = agrega((np.arange(n) / fps).astype(np.float32), "SCALAR", 5126, True)
        samplers, canales = [], []
        for nodo, (T, R, S) in pistas.items():
            for ruta_, tipo, val in (("translation", "VEC3", T), ("rotation", "VEC4", R), ("scale", "VEC3", S)):
                if compacto and np.abs(val - val[0]).max() < 1e-6:
                    samplers.append({"input": tiempos[1], "output": fijo(val, tipo), "interpolation": "LINEAR"})
                    canales.append({"sampler": len(samplers) - 1, "target": {"node": nuevo[nodo], "path": ruta_}})
                    continue
                samplers.append({"input": tiempos[n], "output": agrega(val.astype(np.float32), tipo, 5126), "interpolation": "LINEAR"})
                canales.append({"sampler": len(samplers) - 1, "target": {"node": nuevo[nodo], "path": ruta_}})
        anims.append({"name": nombre, "samplers": samplers, "channels": canales})
    salida = {
        "asset": {"version": "2.0", "generator": "combate/generar.py"},
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": [nuevo[armadura]]}],
        "nodes": nodos,
        "meshes": [{"name": "dummy", "primitives": [{"attributes": {"POSITION": pos, "JOINTS_0": jnt, "WEIGHTS_0": wgt}}]}],
        "skins": [{"joints": [nuevo[h] for h in piel["joints"]], "inverseBindMatrices": ibm, "name": piel.get("name", "Armature")}],
        "animations": anims,
        "accessors": accesos,
        "bufferViews": vistas,
        "buffers": [{"byteLength": len(blob)}],
    }
    while len(blob) % 4:
        blob.append(0)
    texto = json.dumps(salida, separators=(",", ":")).encode()
    texto += b" " * (-len(texto) % 4)
    with open(ruta, "wb") as fh:
        fh.write(struct.pack("<III", 0x46546C67, 2, 28 + len(texto) + len(blob)))
        fh.write(struct.pack("<II", len(texto), 0x4E4F534A) + texto)
        fh.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
