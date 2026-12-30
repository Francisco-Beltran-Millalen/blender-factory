"""Publica los golpes de espada larga en `personajes/humano/export/`: un clip por golpe, el recorrido en `Root`, los huesos correctivos
y las fases en `_markers.json`. Escribe también el modelo de la espada. A los juegos se llevan con `clips/clips.py enviar`.

    python3 espada/empaquetar.py [--si]        (antes: espada/juego.py con cada pieza y espada/serie.py con cada módulo)
"""
import json
import os
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
TALLER = os.path.dirname(AQUI)
JUEGO = os.path.normpath(os.path.join(TALLER, "..", "..", "combat-godot"))
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(JUEGO, "tools", "cuerpo"), os.path.join(JUEGO, "tools", "poses"), os.path.join(TALLER, "combate")]
sys.path.insert(0, AQUI)
import clips_nuevos as nuevos  # noqa: E402
import hornear as H  # noqa: E402
from clip import Archivo, cuaternion  # noqa: E402
from glb import Glb, escribir  # noqa: E402

CARPETA = os.path.join(JUEGO, "assets", "characters", "barbarian")          # de aquí sólo se lee el esqueleto
PAQUETE = os.path.join(AQUI, "work", "paquete")
FPS, FUNDE = 60, 14
FUENTES = {"slashes": "work/juego/tajos", "uppercuts": "work/juego/rueda", "thrusts": "work/juego/estocadas-serie"}
# clip: (fuente, desde, corte, recupera, de dónde sale la vuelta a la guardia). Segundos de la fuente.
CLIPS = {
    "slash-right": ("slashes", 0, .49, .70, "tajo"),
    "slash-left": ("slashes", .70, 1.21, 1.42, None),
    "thrust-right": ("estocadas", 0, .44, .68, "estocada"),
    "thrust-over": ("thrusts", .74, 1.20, 1.43, "enlace"),
    "thrust-left": ("thrusts", 1.43, 2.10, 2.36, None),
    "rise-right": ("uppercuts", 0, .50, .75, "sube1"),
    "rise-left": ("uppercuts", .75, 1.28, 1.53, "sube2"),
    "rise-right-back": ("uppercuts", 1.53, 2.06, 2.31, "sube3"),
    "rise-left-back": ("uppercuts", 2.31, 2.84, 3.09, None),
    "slash-right-to-rise": ("tajo-sube", 0, .32, .57, None),
    "slash-left-to-rise": ("reves-sube", 0, .32, .57, None),
}
# los enlaces arrancan en la pose exacta en que termina el tajo anterior
ENTRA = {"thrust-right": ("slashes", 1.42), "slash-left-to-rise": ("slashes", 1.42), "slash-right-to-rise": ("slashes", .70)}
# las fichas de enlace corren .06 s antes que la estocada aprobada, que manda desde que la hoja ya apunta
ADELANTO, APUNTA = .06, .30


def publicar(cuerpo, fuente, prefijo, base, anims, marcas):
    """Pasa por la puerta única: pone el prefijo, repone lo corregido a mano y no deja entrar lo que no cumple el estándar."""
    os.makedirs(PAQUETE, exist_ok=True)
    ruta = os.path.join(PAQUETE, fuente + ".glb")
    escribir(ruta, base, anims, compacto=True)
    with open(ruta[:-4] + "_markers.json", "w", encoding="utf-8") as fh:
        json.dump({"fps": FPS, "clips": marcas}, fh, separators=(",", ":"))
    if os.environ.get("SIN_PUBLICAR"):
        return print("sin publicar:", ruta)
    subprocess.run([sys.executable, os.path.join(TALLER, "clips", "clips.py"), "publicar", cuerpo, fuente, ruta, "--prefijo", prefijo, *(["--si"] if "--si" in sys.argv else [])], check=True)


def cuadro(t):
    return round(t * FPS)


def leer(fuente):
    g = Archivo(os.path.join(AQUI, FUENTES.get(fuente, "work/juego/" + fuente) + ".glb"))
    p = g.leer(g.clips()[0])
    n = max(len(v) for v in p.values())
    return {k: np.repeat(v[:1], n, 0) if len(v) < n else v for k, v in p.items()}


def por(a, b):
    """Producto de cuaterniones xyzw, fila a fila."""
    (x, y, z, w), (i, j, k, r) = a.T, b.T
    return np.stack([w * i + x * r + y * k - z * j, w * j - x * k + y * r + z * i, w * k + x * j - y * i + z * r, w * r - x * i - y * j - z * k], 1)


def disolver(a, q):
    """La pista `q` arrancando en el valor `a`: la diferencia del primer cuadro se apaga en `FUNDE` cuadros."""
    u = np.clip(np.arange(len(q)) / FUNDE, 0, 1)
    u = (1 - u * u * (3 - 2 * u))[:, None]
    if q.shape[1] != 4:
        return q + (a - q[0]) * u
    d = por(q[:1] * [-1, -1, -1, 1], a[None])
    d = d * np.sign(d[:, 3:] + 1e-9)
    medio = np.arccos(np.clip(d[0, 3], -1, 1))
    eje = d[0, :3] / max(np.sin(medio), 1e-9)
    return por(q, np.concatenate([eje * np.sin(medio * u), np.cos(medio * u)], 1)).astype(np.float32)


def armar(fuentes, fuente, desde, recupera, vuelta):
    i, k = cuadro(desde), cuadro(recupera)
    p = fuentes[fuente]
    if vuelta is None:
        return {n: v[i:].copy() for n, v in p.items()}
    q = fuentes[vuelta]
    return {n: np.concatenate([v[i:k], disolver(v[k], q[n][k:])]) for n, v in p.items()}


def pisadas(base, p):
    fuera = {}
    pose = [base.globales(p, i) for i in range(len(p["Hips|translation"]))]
    for lado, clave in (("Left", "foot-l"), ("Right", "foot-r")):
        x = np.array([[g[lado + h][:3, 3] for h in ("Foot", "Toes")] for g in pose])
        v = np.linalg.norm(np.diff(x[:, 1, ::2], axis=0), axis=1) * FPS
        quieto = np.r_[v[0], np.minimum(v[1:], v[:-1]), v[-1]] < .12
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


def recorrido(p):
    """El camino pasa de la cadera a la raíz, suavizado para que la cámara no tiemble; los pies quedan en el mismo lugar del mundo."""
    x, z = (nuevos.liso(p["Hips|translation"][:, i].astype(float)) for i in (0, 2))
    p["Hips|translation"][:, 0] -= x
    p["Hips|translation"][:, 2] -= z
    p["Root|translation"] = np.stack([x - x[0], 0 * x, z - z[0]], 1).astype(np.float32)
    p["Root|rotation"] = np.repeat([[0, 0, 0, 1.]], len(z), 0).astype(np.float32)


def guardia(p, segundos=3.0):
    """La guardia aprobada, quieta de piernas, con una respiración corta del pecho que lleva brazos y espada."""
    n = cuadro(segundos) + 1
    q = {k: np.repeat(v[:1], n, 0).copy() for k, v in p.items()}
    a = np.radians(1.1) * np.sin(np.linspace(0, 2 * np.pi, n)) / 2
    x, y, z, w = q["Chest|rotation"].T
    s, c = np.sin(a), np.cos(a)
    q["Chest|rotation"] = np.stack([x * c + w * s, y * c + z * s, z * c - y * s, w * c - x * s], 1).astype(np.float32)
    return q


def base_con_arma(ref, cuerpo="barbarian"):
    """El esqueleto del cuerpo con el hueso `Weapon`, que el juego agrega al montar la espada."""
    b = Glb(os.path.join(os.path.dirname(CARPETA), cuerpo, cuerpo + ".glb"))
    nodo = {k: v for k, v in next(n for n in ref.nodos if n.get("name") == "Weapon").items() if k in ("name", "translation", "rotation")}
    piel = b.j["skins"][0]
    mano = next(n for n in b.j["nodes"] if n.get("name") == "RightHand")
    mano["children"] = mano.get("children", []) + [len(b.j["nodes"])]
    piel["joints"].append(len(b.j["nodes"]))
    b.j["nodes"].append(nodo)
    uniones = np.concatenate([b.datos(piel["inverseBindMatrices"]), uniones_de(ref)["Weapon"].T.reshape(1, 16)]).astype(np.float32)
    desde = len(b.bin)
    b.bin = bytes(b.bin) + uniones.tobytes()
    b.j["bufferViews"].append({"buffer": 0, "byteOffset": desde, "byteLength": uniones.nbytes})
    b.j["accessors"].append({"bufferView": len(b.j["bufferViews"]) - 1, "componentType": 5126, "count": len(uniones), "type": "MAT4"})
    piel["inverseBindMatrices"] = len(b.j["accessors"]) - 1
    return b


def uniones_de(g):
    return {n: np.linalg.inv(m) for n, m in H.reposos(g).items()}


def escribir_espada(ref, ruta):
    """La malla de la espada en los ejes de `Weapon`: la hoja hacia +Y."""
    prim = next(m for m in ref.j["meshes"] if m["name"] == next(ref.j["meshes"][n["mesh"]]["name"] for n in ref.nodos if n.get("name") == "sword-2h"))["primitives"]
    assert len(prim) == 1
    v, nor = (ref._vista(prim[0]["attributes"][a]).astype(float) for a in ("POSITION", "NORMAL"))
    M = uniones_de(ref)["Weapon"]
    v, nor = (v @ M[:3, :3].T + M[:3, 3]).astype(np.float32), (nor @ M[:3, :3].T).astype(np.float32)
    i = Glb(ref.ruta).datos(prim[0]["indices"]).astype(np.uint16)
    partes = [v.tobytes(), nor.tobytes(), i.tobytes() + b"\0" * (-i.nbytes % 4)]
    vistas, d = [], 0
    for x, destino in zip(partes, (34962, 34962, 34963)):
        vistas.append({"buffer": 0, "byteOffset": d, "byteLength": len(x), "target": destino})
        d += len(x)
    j = {"asset": {"version": "2.0", "generator": "espada/empaquetar.py"}, "scene": 0, "scenes": [{"nodes": [0]}],
         "nodes": [{"name": "longsword", "mesh": 0}], "materials": [ref.j["materials"][prim[0]["material"]]],
         "meshes": [{"name": "longsword", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2, "material": 0}]}],
         "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(v), "type": "VEC3", "min": v.min(0).tolist(), "max": v.max(0).tolist()},
                       {"bufferView": 1, "componentType": 5126, "count": len(v), "type": "VEC3"},
                       {"bufferView": 2, "componentType": 5123, "count": i.size, "type": "SCALAR"}],
         "bufferViews": vistas, "buffers": [{"byteLength": d}]}
    texto = json.dumps(j).encode()
    texto += b" " * (-len(texto) % 4)
    with open(ruta, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 28 + len(texto) + d) + struct.pack("<I4s", len(texto), b"JSON") + texto
                 + struct.pack("<I4s", d, b"BIN\0") + b"".join(partes))
    print("espada: punta", v[:, 1].max().round(3), "pomo", v[:, 1].min().round(3))


def main():
    nombres = {f for c in CLIPS.values() for f in (c[0], c[4]) if f}
    fuentes = {f: leer(f) for f in nombres | {"thrusts"}}
    k, d = cuadro(APUNTA), cuadro(ADELANTO)
    fuentes["estocadas"] = {n: np.concatenate([v[:k], disolver(v[k], fuentes["thrusts"][n][k + d:])]) for n, v in fuentes["estocadas"].items()}
    fuentes["estocada"] = {n: v[d:] for n, v in fuentes["estocada"].items()}
    ref = Archivo(os.path.join(AQUI, "slashes", "longsword_slashes.glb"))
    base = base_con_arma(ref)
    clips, marcas = {}, {}
    for n, (fuente, desde, corte, recupera, vuelta) in CLIPS.items():
        if vuelta:
            k, a, b = cuadro(recupera), fuentes[fuente], fuentes[vuelta]
            giros = [2 * np.degrees(np.arccos(np.clip(np.abs((a[p][k:k + 1] * b[p][k:k + 1]).sum(1)), 0, 1))).max() for p in a if p.endswith("rotation")]
            print(f"{n}: la vuelta se aparta hasta {max(giros):.1f}° de lo aprobado")
        clips[n] = armar(fuentes, fuente, desde, recupera, vuelta)
        if n in ENTRA:
            otra, t = ENTRA[n]
            for p, v in clips[n].items():
                inicio = fuentes[otra][p][cuadro(t)]
                clips[n][p] = disolver(np.r_[v[0, 0], inicio[1], v[0, 2]] if p == "Hips|translation" else inicio, v)
        marcas[n] = {"windup": 0, "release": cuadro(corte) - cuadro(desde), "recover": cuadro(recupera) - cuadro(desde), **pisadas(ref, clips[n])}
        recorrido(clips[n])
    clips["guard-loop"] = guardia(clips["slash-right"])
    marcas["guard"] = {"foot-l": [[0.0, 3.0]], "foot-r": [[0.0, 3.0]]}
    nuevos.agregar(Archivo, clips, marcas, lambda p: pisadas(ref, p), recorrido, disolver, guardia)
    nodo = {n.get("name"): i for i, n in enumerate(base.j["nodes"])}
    anims = {}
    with ProcessPoolExecutor(6, initializer=H.preparar, initargs=("barbarian",)) as reparto:
        for (n, p), extra in zip(clips.items(), reparto.map(H.trabajo, clips.values())):
            p.update(extra)
            largo = len(p["Hips|translation"])
            uno = np.ones((largo, 3), np.float32)
            anims[n] = {}
            for h in sorted({k.split("|")[0] for k in p} & set(nodo), key=nodo.get):
                quieto = np.repeat([base.j["nodes"][nodo[h]].get("translation", [0, 0, 0])], largo, 0)
                anims[n][nodo[h]] = (p.get(h + "|translation", quieto), p[h + "|rotation"], p.get(h + "|scale", uno))
    publicar("humano", "humano_longsword", "longsword", base, anims, marcas)
    if not os.environ.get("SIN_PUBLICAR"):
        escribir_espada(ref, os.path.join(TALLER, "personajes", "humano", "modelo", "longsword.glb"))
    for n, p in clips.items():
        print(f"{n}: {len(p['Hips|translation']) / FPS:.2f} s, avanza {p['Root|translation'][-1, 2]:+.2f} m", {k: v for k, v in marcas.get(n, {}).items() if k in ("release", "recover")})


if __name__ == "__main__":
    main()
