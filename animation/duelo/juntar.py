"""Suma los golpes corregidos a mano (`a_mano/*.npz`) a los clips del juego y los deja en duelo-godot, con sus marcas y la lista del visor.

    python3 duelo/juntar.py

Parte siempre de `origen/`: los clips originales salen idénticos y repetirlo no cambia nada.
"""
import glob
import json
import os
import re
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
TALLER = os.path.dirname(AQUI)
CASA = os.path.normpath(os.path.join(TALLER, "..", ".."))
FORMULAS = os.path.join(CASA, "combat-godot", "tools")
JUEGO = os.environ.get("DUELO", os.path.join(CASA, "duelo-godot"))
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(TALLER, "espada"), os.path.join(TALLER, "combate"), os.path.join(FORMULAS, "cuerpo"), os.path.join(FORMULAS, "poses")]
import hornear as H  # noqa: E402
from clip import Archivo, cuaternion  # noqa: E402
from clips_nuevos import liso  # noqa: E402

FPS = 60
QUIETO_M_S = .12
RANURAS = {"up": 0, "right": 1, "down": 2, "left": 3, "counter_slash": 1, "right_to_left": 3, "left_to_right": 1}
ENCADENA = {"right_to_left": 1, "left_to_right": 3}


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


def sumar(g, clip, p):
    """Agrega el clip al final del archivo, sin tocar los datos que ya están."""
    j, crudo = g.j, bytearray()
    desde = len(g.crudo) - g.inicio

    def bloque(v, tipo, extremos=False):
        v = np.ascontiguousarray(v, np.float32)
        j["bufferViews"].append({"buffer": 0, "byteOffset": desde + len(crudo), "byteLength": v.nbytes})
        a = {"bufferView": len(j["bufferViews"]) - 1, "componentType": 5126, "count": len(v), "type": tipo}
        if extremos:
            a["min"], a["max"] = [float(v.min())], [float(v.max())]
        j["accessors"].append(a)
        crudo.extend(v.tobytes())
        return len(j["accessors"]) - 1

    nodo = {n.get("name"): i for i, n in enumerate(g.nodos)}
    largo = len(p["Hips|translation"])
    tiempos = {n: bloque(np.arange(n) / FPS, "SCALAR", True) for n in {1, largo}}
    muestras, canales = [], []
    for clave, v in p.items():
        hueso, ruta = clave.split("|")
        v = v[:1] if np.abs(v - v[0]).max() < 1e-6 else v
        muestras.append({"input": tiempos[len(v)], "output": bloque(v, "VEC4" if ruta == "rotation" else "VEC3"), "interpolation": "LINEAR"})
        canales.append({"sampler": len(muestras) - 1, "target": {"node": nodo[hueso], "path": ruta}})
    j["animations"].append({"name": clip, "samplers": muestras, "channels": canales})
    g.crudo += crudo
    g.crecido = True


def uid(ruta):
    with open(ruta, encoding="utf-8") as fh:
        return re.search(r"uid://\w+", fh.read()).group(0)


def lista_del_visor(clips):
    """`data/trials/a_mano.tres`: cada corrección, a su propio ritmo y con los ajustes que hoy usa el juego."""
    with open(os.path.join(JUEGO, "data", "moves", "longsword.tres"), encoding="utf-8") as fh:
        libro = fh.read()
    bloques = dict(re.findall(r'\[sub_resource type="Resource" id="(\w+)"\]\n(.*?)\n(?=\[)', libro, re.S))
    ranura = dict(re.findall(r'^(\w+) = SubResource\("(\w+)"\)', libro.split("[resource]")[1], re.M))
    src = os.path.join(JUEGO, "src")
    guiones = dict(trial="fencing/strike_trial.gd", variant="fencing/strike_variant.gd", move="fencing/move_def.gd", parry="fencing/parry_answer.gd")
    cabeza = [f'[ext_resource type="Script" uid="{uid(os.path.join(src, r) + ".uid")}" path="res://src/{r}" id="{k}"]' for k, r in guiones.items()]
    listas = []
    for clip, origen in clips:
        lugar = next((r for r, b in ranura.items() if r in RANURAS and f'&"longsword/{origen}"' in bloques[b]), None)
        if lugar is None:
            print(f"{clip}: no es un golpe del visor; queda en el juego, pero no en la lista")
            continue
        golpe = bloques[ranura[lugar]].replace(f"longsword/{origen}", f"longsword/{clip}")
        parada = re.search(r'parry = SubResource\("(\w+)"\)', golpe).group(1)
        puro = re.sub(r"^(windup_speed|release_speed|recover_speed) = .*\n", "", golpe, flags=re.M) + "\nwindup_speed = 1.0\nrelease_speed = 1.0\nrecover_speed = 1.0"
        cuerpo = [f'[sub_resource type="Resource" id="{parada}"]\n{bloques[parada]}\n']
        for k, (titulo, nota, datos, tuning) in enumerate((
                (clip, "Tu corrección, al ritmo exacto que tiene en Blender.", puro, "\ntuning = Dictionary[StringName, float]({\n&\"hold_pace\": 1.0\n})"),
                (clip + ", ritmo del juego", "Tu corrección con las rapideces y la pausa que hoy usa el juego.", golpe, "")), 1):
            cuerpo += [f'[sub_resource type="Resource" id="move_{k}"]\n{datos}\n',
                       f'[sub_resource type="Resource" id="variant_{k}"]\nscript = ExtResource("variant")\ntitle = "{titulo}"\nnote = "{nota}"\nmove = SubResource("move_{k}"){tuning}\n']
        mas = f'slot = &"{lugar}"\naim = {RANURAS[lugar]}'
        if lugar == "counter_slash":
            mas += "\nis_answer = true"
        if lugar in ENCADENA:
            mas += f"\nis_chained = true\nafter = {ENCADENA[lugar]}"
        texto = "\n".join(['[gd_resource type="Resource" script_class="StrikeTrial" format=3]\n', *cabeza, "", *cuerpo, "[resource]",
                           'script = ExtResource("trial")', f'title = "{clip}"', mas,
                           'variants = Array[ExtResource("variant")]([SubResource("variant_1"), SubResource("variant_2")])', ""])
        escribir_si_cambia(os.path.join(JUEGO, "data", "trials", clip + ".tres"), con_uid(clip, texto))
        listas.append(clip)
    return listas


def con_uid(clip, texto):
    """El mismo golpe conserva siempre su identificador."""
    n, letras = int.from_bytes(clip.encode(), "big") % 25 ** 12, ""
    for _ in range(12):
        n, r = divmod(n, 25)
        letras += "abcdefghijklmnopqrstuvwxy"[r]
    return texto.replace("format=3]", f'format=3 uid="uid://b{letras}"]', 1)


def escribir_si_cambia(ruta, texto):
    if not os.path.exists(ruta) or open(ruta, encoding="utf-8").read() != texto:
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)


def main():
    g = Archivo(os.path.join(AQUI, "origen", "barbarian_longsword.glb"))
    with open(os.path.join(AQUI, "origen", "barbarian_longsword_markers.json"), encoding="utf-8") as fh:
        marcas = json.load(fh)
    union, clips = H.reposos(g), []
    H.preparar("barbarian")
    originales = set(g.clips())
    for ruta in sorted(glob.glob(os.path.join(AQUI, "a_mano", "*.npz"))):
        with np.load(ruta) as z:
            datos, D = json.loads(str(z["datos"])), {k: z[k] for k in z.files if k != "datos"}
        clip, origen, rumbo = datos["clip"], datos["origen"], D.pop("rumbo", None)
        assert clip not in originales, f"{clip} taparía un clip original"
        p = pistas(g, union, D)
        m = {"windup": 0} if datos["corte"] is not None else {}
        m |= {k: v for k, v in (("release", datos["corte"]), ("recover", datos["recupera"])) if v is not None}
        m |= pisadas(D, union)
        if marcas["clips"].get(origen.removesuffix("-loop"), {}).get("lead-right"):
            m["lead-right"] = 1
        recorrido(p)
        if rumbo is not None:
            girar(p, rumbo)
        p.update(H.trabajo(p))
        sumar(g, clip, p)
        marcas["clips"][clip.removesuffix("-loop")] = m
        clips.append((clip, origen))
        print(f"{clip}: {len(p['Hips|translation']) / FPS:.2f} s, {m}")
    destino = os.path.join(JUEGO, "assets", "characters", "barbarian")
    g.ruta = os.path.join(destino, "barbarian_longsword.glb")
    g.guardar()
    escribir_si_cambia(os.path.join(destino, "barbarian_longsword_markers.json"), json.dumps(marcas, separators=(",", ":")))
    lista_del_visor(clips)


if __name__ == "__main__":
    main()
