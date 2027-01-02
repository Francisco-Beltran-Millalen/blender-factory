"""Leer, cambiar, agregar y quitar clips de un .glb sin tocar los demás. Sin Blender; sólo numpy.

Un clip es {"Hueso|translation" | "Hueso|rotation" | "Hueso|scale": valores por cuadro}, a 60 cuadros por segundo. Cuaterniones xyzw.
"""
import json
import os
import struct

import numpy as np

FPS = 60
ANCHO = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Archivo:
    def __init__(self, ruta):
        self.ruta = ruta
        with open(ruta, "rb") as fh:
            crudo = fh.read()
        n = struct.unpack("<I", crudo[12:16])[0]
        self.j = json.loads(crudo[20:20 + n])
        self.datos = bytearray(crudo[28 + n:])
        self.j.setdefault("animations", [])
        self.nodos = self.j["nodes"]
        self.nodo = {x.get("name"): i for i, x in enumerate(self.nodos)}
        self.padre = {h: i for i, x in enumerate(self.nodos) for h in x.get("children", [])}
        self.cambiado = False

    def clips(self):
        return [a["name"] for a in self.j["animations"]]

    def _anim(self, clip):
        return next(a for a in self.j["animations"] if a["name"] == clip)

    def _valores(self, i):
        a = self.j["accessors"][i]
        assert a["componentType"] == 5126 and "sparse" not in a, "sólo se leen decimales sin comprimir"
        k = ANCHO[a["type"]]
        desde = self.j["bufferViews"][a["bufferView"]].get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(self.datos, np.float32, a["count"] * k, desde).reshape(-1, k).copy()

    def cuadros(self, clip):
        fin = max(self.j["accessors"][s["input"]]["max"][0] for s in self._anim(clip)["samplers"])
        return round(fin * FPS) + 1

    def leer(self, clip):
        """Las pistas completas: lo que está quieto viene repetido en todos los cuadros."""
        a, n, fuera = self._anim(clip), self.cuadros(clip), {}
        for c in a["channels"]:
            v = self._valores(a["samplers"][c["sampler"]]["output"])
            fuera[f"{self.nodos[c['target']['node']]['name']}|{c['target']['path']}"] = np.repeat(v[:1], n, 0) if len(v) < n else v
        return fuera

    def notas(self, clip):
        return self._anim(clip).get("extras", {})

    def _agregar(self, v, tipo, extremos=False):
        v = np.ascontiguousarray(v, np.float32)
        self.datos += b"\0" * (-len(self.datos) % 4)
        self.j["bufferViews"].append({"buffer": 0, "byteOffset": len(self.datos), "byteLength": v.nbytes})
        a = {"bufferView": len(self.j["bufferViews"]) - 1, "componentType": 5126, "count": len(v), "type": tipo}
        if extremos:
            a["min"], a["max"] = [float(v.min())], [float(v.max())]
        self.j["accessors"].append(a)
        self.datos += v.tobytes()
        return len(self.j["accessors"]) - 1

    def poner(self, clip, pistas, notas=None):
        """Agrega el clip, o reemplaza en su lugar al que tenga ese nombre."""
        n = max(len(v) for v in pistas.values())
        tiempos = {k: self._agregar(np.arange(k) / FPS, "SCALAR", True) for k in {1, n}}
        muestras, canales = [], []
        for clave, v in pistas.items():
            hueso, ruta = clave.rsplit("|", 1)
            if hueso not in self.nodo:
                raise KeyError(f"{clip}: el esqueleto de {os.path.basename(self.ruta)} no tiene {hueso}")
            v = np.asarray(v, np.float32)
            v = v[:1] if (v == v[0]).all() else v
            muestras.append({"input": tiempos[len(v)], "output": self._agregar(v, "VEC4" if ruta == "rotation" else "VEC3"), "interpolation": "LINEAR"})
            canales.append({"sampler": len(muestras) - 1, "target": {"node": self.nodo[hueso], "path": ruta}})
        if n > 1 and all(self.j["accessors"][m["input"]]["count"] == 1 for m in muestras):      # del todo quieto: que conserve su duración
            muestras[0] |= {"input": tiempos[n], "output": self._agregar(np.repeat(np.asarray(next(iter(pistas.values())), np.float32)[:1], n, 0),
                                                                        "VEC4" if canales[0]["target"]["path"] == "rotation" else "VEC3")}
        nueva = {"name": clip, "samplers": muestras, "channels": canales, **({"extras": notas} if notas else {})}
        if clip in self.clips():
            self.j["animations"][self.clips().index(clip)] = nueva
        else:
            self.j["animations"].append(nueva)
        self.cambiado = True

    def quitar(self, clip):
        self.j["animations"].remove(self._anim(clip))
        self.cambiado = True

    def renombrar(self, nombres):
        """`nombres`: función de nombre viejo a nombre nuevo."""
        for a in self.j["animations"]:
            nuevo = nombres(a["name"])
            self.cambiado |= nuevo != a["name"]
            a["name"] = nuevo

    def solo_esqueleto(self):
        """Saca las mallas, su textura y todos los clips. Queda la piel: sin ella Godot no arma el `Skeleton3D`."""
        fuera = {i for i, n in enumerate(self.nodos) if "mesh" in n}
        assert not any(self.nodos[i].get("children") for i in fuera), "de una malla cuelga algo"
        nuevo = {v: i for i, v in enumerate(i for i in range(len(self.nodos)) if i not in fuera)}
        for n in self.nodos:
            if "children" in n:
                n["children"] = [nuevo[h] for h in n["children"] if h not in fuera]
        for s in self.j["scenes"]:
            s["nodes"] = [nuevo[i] for i in s["nodes"] if i not in fuera]
        for piel in self.j.get("skins", []):
            piel["joints"] = [nuevo[i] for i in piel["joints"]]
            if "skeleton" in piel:
                piel["skeleton"] = nuevo[piel["skeleton"]]
        self.j["nodes"] = self.nodos = [n for i, n in enumerate(self.nodos) if i not in fuera]
        self.j["animations"] = []
        for clave in ("meshes", "materials", "textures", "images", "samplers"):
            self.j.pop(clave, None)
        self.nodo = {x.get("name"): i for i, x in enumerate(self.nodos)}
        self.padre = {h: i for i, x in enumerate(self.nodos) for h in x.get("children", [])}
        self.cambiado = True

    def guardar(self, ruta=None):
        """Escribe sólo los datos que algo usa. Sin cambios y en su misma ruta, no escribe nada."""
        if ruta is None and not self.cambiado:
            return False
        j = json.loads(json.dumps(self.j))
        usos = [(m, k) for x in j["animations"] for m in x["samplers"] for k in ("input", "output")]
        for p in (p for m in j.get("meshes", []) for p in m["primitives"]):
            usos += [(p["attributes"], k) for k in p["attributes"]] + ([(p, "indices")] if "indices" in p else [])
            usos += [(t, k) for t in p.get("targets", []) for k in t]
        usos += [(s, "inverseBindMatrices") for s in j.get("skins", []) if "inverseBindMatrices" in s]
        orden = {v: i for i, v in enumerate(sorted({d[k] for d, k in usos}))}
        for d, k in usos:
            d[k] = orden[d[k]]
        j["accessors"] = [j["accessors"][v] for v in orden]
        ventanas = [x for x in j["accessors"] + j.get("images", []) if "bufferView" in x]
        vistas = {v: i for i, v in enumerate(sorted({x["bufferView"] for x in ventanas}))}
        datos, nuevas = bytearray(), []
        for v in vistas:
            vista = dict(j["bufferViews"][v])
            desde, vista["byteOffset"] = vista.get("byteOffset", 0), len(datos)
            datos += self.datos[desde:desde + vista["byteLength"]]
            datos += b"\0" * (-len(datos) % 4)
            nuevas.append(vista)
        for x in ventanas:
            x["bufferView"] = vistas[x["bufferView"]]
        j["bufferViews"], j["buffers"] = nuevas, [{"byteLength": len(datos)}]
        texto = json.dumps(j, separators=(",", ":"), ensure_ascii=False).encode()
        texto += b" " * (-len(texto) % 4)
        destino = ruta or self.ruta
        with open(destino + ".tmp", "wb") as fh:
            fh.write(struct.pack("<4sII", b"glTF", 2, 28 + len(texto) + len(datos)) + struct.pack("<I4s", len(texto), b"JSON") + texto
                     + struct.pack("<I4s", len(datos), b"BIN\0") + datos)
        os.replace(destino + ".tmp", destino)
        self.cambiado = False
        return True

    def lugar(self, pistas, hueso):
        """Dónde está un hueso en cada cuadro (n, 3), encadenando desde la raíz."""
        n, cadena, i = max(len(v) for v in pistas.values()), [], self.nodo[hueso]
        while i is not None:
            cadena.append(i)
            i = self.padre.get(i)
        punto = np.zeros((n, 3))
        for i in cadena:
            x, nombre = self.nodos[i], self.nodos[i].get("name")
            t, q, s = (pistas.get(f"{nombre}|{r}", np.repeat([x.get(r, quieto)], n, 0)) for r, quieto in
                       (("translation", [0, 0, 0]), ("rotation", [0, 0, 0, 1]), ("scale", [1, 1, 1])))
            punto = punto * s
            v, w = q[:, :3], q[:, 3:]
            punto = punto + 2 * np.cross(v, np.cross(v, punto) + w * punto) + t
        return punto
