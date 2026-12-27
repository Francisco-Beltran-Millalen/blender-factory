"""Los clips de `pasos`, `posturas`, `golpes` y `defensa` puestos en el formato de la biblioteca del juego. Lo usa `empaquetar.py`."""
import glob
import json
import os
import subprocess
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RESUELTOS = os.path.join(AQUI, "work", "juego")
FPS = 60
MODULOS = ("pasos", "posturas", "golpes", "defensa", "guardia")
ESQUIVAS = ("step-forward", "step-back", "step-left", "step-right")
# el golpe que sigue a otro en una cadena arranca en la pose exacta en que el anterior deja de cortar
SIGUE = {"rise-right-to-slash": "rise-right", "rise-left-to-slash": "rise-left", "rise-right-back-to-slash": "rise-right-back",
         "thrust-right-to-lunge": "thrust-right"}


TERMINAN = ["slash-right", "thrust-over", "rise-right", "rise-right-back"]
SALEN = ["slash-left", "rise-left"]


def tabla():
    """Los tiempos de cada ficha. Las fichas importan Blender, así que se leen dentro de él y quedan en un `.json`."""
    ruta = os.path.join(RESUELTOS, "fichas.json")
    fuentes = [os.path.join(AQUI, m + ".py") for m in MODULOS]
    if not os.path.exists(ruta) or os.path.getmtime(ruta) < max(map(os.path.getmtime, fuentes)):
        codigo = ("import sys, json, importlib; sys.path.insert(0, %r)\n"
                  "f = {n: dict(modulo=m, impacto=x.get('impacto'), desde=x.get('desde'), hasta=x.get('hasta'), delante=x.get('delante'), recorre=x.get('recorre'), corta=x.get('corta'), corte=(x.get('cortes') or [None])[0])"
                  " for m in %r for n, x in importlib.import_module(m).FICHAS.items()}\n"
                  "json.dump(f, open(%r, 'w'))") % (AQUI, MODULOS, ruta)
        subprocess.run(["blender", "-b", "--python-exit-code", "1", "--python-expr", codigo], check=True, stdout=subprocess.DEVNULL)
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)


def leer(Archivo):
    """Cada clip del archivo más reciente que lo trae: `serie.py` deja un `.glb` por tanda."""
    fichas, pistas = tabla(), {}
    for ruta in sorted(glob.glob(os.path.join(RESUELTOS, "*.glb")), key=os.path.getmtime):
        if os.path.basename(ruta)[:-4].split("-")[0] not in MODULOS:
            continue
        g = Archivo(ruta)
        for n in g.clips():
            if n in fichas:
                p = g.leer(n)
                largo = max(len(v) for v in p.values())
                pistas[n] = {k: np.repeat(v[:1], largo, 0) if len(v) < largo else v.copy() for k, v in p.items()}
    faltan = set(fichas) - set(pistas)
    if faltan:
        sys.exit("sin resolver (espada/serie.py): " + ", ".join(sorted(faltan)))
    return fichas, pistas


def rumbo(q):
    """El giro alrededor de la vertical de una pista de cuaterniones, sin saltos de vuelta."""
    x, y, z, w = q.astype(float).T
    return np.unwrap(np.arctan2(2 * (x * z + w * y), 1 - 2 * (x * x + y * y)))


def liso(v, n=15):
    nucleo = np.hanning(n)
    return np.convolve(np.pad(v, n // 2, "edge"), nucleo / nucleo.sum(), "valid")


def raiz(p, giro=False):
    """El desplazamiento de la cadera pasa a `Root`: suavizado, con el giro si el paso cambia de frente."""
    c, q = p["Hips|translation"].astype(float), p["Hips|rotation"].astype(float)
    n = len(c)
    x, z = (liso(v) - v[0] for v in (c[:, 0], c[:, 2]))
    a = liso(rumbo(q)) - rumbo(q)[0] if giro else np.zeros(n)
    s, k = np.sin(a), np.cos(a)
    dx, dz = c[:, 0] - x, c[:, 2] - z
    p["Hips|translation"] = np.stack([k * dx - s * dz, c[:, 1], s * dx + k * dz], 1).astype(np.float32)
    hs, hk = np.sin(-a / 2), np.cos(-a / 2)
    i, j, l, r = q.T
    p["Hips|rotation"] = np.stack([hk * i + hs * l, hk * j + hs * r, hk * l - hs * i, hk * r - hs * j], 1).astype(np.float32)
    p["Root|translation"] = np.stack([x, 0 * x, z], 1).astype(np.float32)
    p["Root|rotation"] = np.stack([0 * a, np.sin(a / 2), 0 * a, np.cos(a / 2)], 1).astype(np.float32)


def ajustar(p, disolver, inicio=None, fin=None):
    """`p` empezando o terminando en una pose exacta (la de una guardia), sin tocar su recorrido."""
    for k, v in p.items():
        if k.startswith("Root|"):
            continue
        if inicio is not None:
            v = disolver(inicio[k], v)
        if fin is not None:
            v = disolver(fin[k], v[::-1])[::-1]
        p[k] = v.astype(np.float32)


def guardias(clips, pistas):
    """La pose de cada guardia: la izquierda es la aprobada; la derecha, donde termina el cambio en el sitio."""
    izquierda = {k: v[0].copy() for k, v in clips["guard-loop"].items()}
    derecha = {k: v[-1].copy() for k, v in pistas["guard-switch"].items() if not k.startswith("Root|")}
    for eje in (0, 2):
        derecha["Hips|translation"][eje] = izquierda["Hips|translation"][eje]
    return {"left": izquierda, "right": derecha}


BRAZOS = ("Shoulder", "Arm", "Hand", "Weapon", "Thumb", "Index", "Middle", "Ring", "Little")


def paso_de_guardia(p, f, pose, disolver):
    """El recorrido va entero en `Root`, tal como lo pide la ficha: el pie apoyado queda clavado en el suelo."""
    if f["desde"] == f["hasta"] == "right":                 # las piernas se resolvieron con los brazos de la otra guardia
        for k in p:
            if any(b in k for b in BRAZOS):
                p[k] = np.repeat(pose["right"][k][None], len(p[k]), 0)
    c = p["Hips|translation"]
    if f["recorre"]:
        r = np.array(f["recorre"], float)
        assert len(r) == len(c), (len(r), len(c))
        c -= np.stack([r[:, 0], 0 * r[:, 0], r[:, 1]], 1).astype(np.float32)
        p["Root|translation"] = np.stack([r[:, 0], 0 * r[:, 0], r[:, 1]], 1).astype(np.float32)
        p["Root|rotation"] = np.repeat([[0, 0, 0, 1.]], len(r), 0).astype(np.float32)
    else:
        raiz(p)
    ajustar(p, disolver, pose[f["desde"]], pose[f["hasta"]])


def desde_la_derecha(p, pose, disolver):
    """Un golpe que en la cadena sale del final de otro, saliendo ahora de la guardia derecha."""
    q = {k: v.copy() for k, v in p.items()}
    ajustar(q, disolver, pose["right"])
    return q


def quieto(p, respira, segundos):
    """El último cuadro de `p`, sostenido con la misma respiración que la guardia."""
    return respira({k: v[-1:] for k, v in p.items()}, segundos)


def agregar(Archivo, clips, marcas, pisadas, recorrido, disolver, respira):
    fichas, pistas = leer(Archivo)
    pose = guardias(clips, pistas)
    clips["guard-lead-right-loop"] = quieto({k: v[None] for k, v in pose["right"].items()} | {
        k: clips["guard-loop"][k][:1] for k in clips["guard-loop"] if k not in pose["right"]}, respira, 3.0)
    marcas["guard-lead-right"] = {"foot-l": [[0.0, 3.0]], "foot-r": [[0.0, 3.0]]}
    for n, f in fichas.items():
        p = pistas[n]
        if f["modulo"] == "golpes":
            corta = round(f["corta"] * FPS)
            suelta = round((f["corte"][0] if f["corte"] else f["impacto"] - .04) * FPS)
            if n in SIGUE:
                antes = SIGUE[n]
                for k, v in p.items():
                    inicio = clips[antes][k][marcas[antes]["recover"]] if k in clips[antes] else v[0]
                    p[k] = disolver(np.r_[v[0, 0], inicio[1], v[0, 2]] if k == "Hips|translation" else inicio, v)
            marcas[n] = {"windup": 0, "release": suelta, "recover": corta, **pisadas(p)}
            recorrido(p)
            clips[n] = p
        elif f["modulo"] == "guardia":
            marcas[n] = pisadas(p) if f["recorre"] else {"foot-l": [], "foot-r": []}
            paso_de_guardia(p, f, pose, disolver)
            clips[n] = p
        elif f["modulo"] == "pasos":
            marcas[n] = pisadas(p) if n not in ESQUIVAS else {"foot-l": [], "foot-r": []}
            cambia = abs(np.degrees(np.ptp(rumbo(p["Hips|rotation"])[[0, -1]]))) > 5
            raiz(p, cambia)
            clips[n] = p
        else:
            marcas[n] = pisadas(p)
            raiz(p)
            clips[n] = p
            if f["modulo"] == "posturas" or (n.startswith("block-") and not n.endswith("-hit")):
                ciclo = "carry" if n == "carry" else n + "-hold"
                clips["carry-loop" if n == "carry" else ciclo + "-loop"] = quieto(p, respira, 3.0 if f["modulo"] == "posturas" else 2.0)
                if n == "carry":
                    clips["carry-lower"] = clips.pop("carry")
                    marcas["carry-lower"] = marcas.pop("carry")
                marcas[ciclo] = {"foot-l": [[0.0, 2.0]], "foot-r": [[0.0, 2.0]]}
    # los golpes que avanzan con la derecha terminan en la guardia derecha, y desde ella sale el segundo golpe de cada cadena
    for n in TERMINAN + [n for n, f in fichas.items() if f["modulo"] == "golpes" and f["delante"] == "Right"]:
        ajustar(clips[n], disolver, fin=pose["right"])
        marcas[n]["lead-right"] = 1
    for n in SALEN:
        clips[n + "-lead-right"] = desde_la_derecha(clips[n], pose, disolver)
        marcas[n + "-lead-right"] = dict(marcas[n])
    return fichas
