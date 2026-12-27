"""El examen del repertorio de `parkour/`: vuelve a medir lo resuelto y dice qué no está para mostrar.

    python simulacion/examen_parkour.py [nombres]      después de `repertorio.sh`; `montar_parkour.py` revisa la malla

Escribe en `work/parkour/<nombre>.json` lo que necesita el montaje: los cuadros, qué se apoya en cada uno y los momentos
(despegue, manos, cima, caída) que el juego va a leer como marcadores.
"""
import glob
import json
import os
import sys
import tomllib
from multiprocessing import get_context

import numpy as np

import mover
from humano import AQUI, LADOS, Humano
from parkour import EMPALME, REPERTORIO, TRABAJO, Clips, Parkour
from revisar_cuerpo import Glb, faltas, faltas_de_rapidez

# nombre: (tope, unidad). Los de velocidad salen de los clips del juego: el ciclo de carrera dobla la rodilla 24° en un cuadro
TOPES = {"velocidad en los extremos": (0.3, "m/s"), "cuadros sin sostén": (5, "%"), "apoyo que resbala": (3.5, "cm"), "fuerza del suelo": (8, "pesos"),
         "rueda sin tocar": (10, "%"), "giro más brusco": (45, "° por cuadro"), "fuera de rango": (0, ""),
         "articulación más cargada": (115, "%"), "rodilla que empuja o recibe": (15, "°"), "hueso demasiado rápido": (0, ""), "tronco torcido": (45, "°"), "pierna libre": (10, "°")}
APURO = 1.1    # lo que se perdona de los topes de [velocidad]: el solucionador los mira a 60 cuadros y el tirón es ruidoso
MARGEN = 8     # grados que se le perdonan a un tope: el ciclo de carrera propio ya lleva el hombro 5° más atrás


def momentos(m, ficha):
    """Los cuadros que el juego necesita: qué pisa, qué agarra y cuándo vuela."""
    pies = [any("palma" not in k and "dedos" not in k for k in p) for p in m.pisa]
    manos = [any(k.endswith(("palma", "dedos")) for k in p) for p in m.pisa]
    fin = int(round(ficha["entra"].get("dura", 0.1) * 60)) if "entra" in ficha else 0
    sale = m.F - 1 - int(round(ficha["sale"].get("dura", 0.1) * 60)) if "sale" in ficha else m.F - 1
    aire = [f for f in range(m.F) if not m.pisa[f] and not m.libre[f]]
    tramos = [g for g in np.split(aire, np.flatnonzero(np.diff(aire) > 1) + 1) if len(g)] if aire else []
    tramos = [g for g in tramos if len(g) > 7 and g[0] > fin and g[-1] < m.F - 8]
    marcas = {}
    if tramos:
        marcas["takeoff"] = int(tramos[0][0])
        marcas["land"] = int(tramos[-1][-1] + 1)
    if any(manos):
        marcas["hands"], marcas["hands_off"] = manos.index(True), len(manos) - 1 - manos[::-1].index(True)
    if m.libre.any():
        marcas["ground"], marcas["ground_off"] = int(np.argmax(m.libre)), int(m.F - 1 - np.argmax(m.libre[::-1]))
    pared = [f for f in range(m.F) if any(k.endswith(" bola") for k in m.pisa[f])]
    if pared:
        marcas["wall"], marcas["wall_off"] = pared[0], pared[-1]
    for nombre, segundo in ficha.get("marca", {}).items():
        marcas[nombre] = int(round(segundo * 60))
    marcas["exit"] = max(sale, marcas.get("land", 0))
    usados = set()     # Godot guarda un solo marcador por instante
    for k in marcas:
        while marcas[k] in usados:
            marcas[k] += 1
        usados.add(marcas[k])
    return marcas, pies


def extremos(m, q):
    """Cuánto se aparta la velocidad del cuerpo de la del ciclo del que sale y al que vuelve."""
    peor = 0.0
    for t in m.lista:
        if t.get("extremo"):
            k = slice(0, 4) if t["extremo"] == "entra" else slice(-4, None)
            v = [(x[-1, :2] - x[0, :2]) * 60 / 3 for x in (q[k], np.array(t["q"])[k])]
            peor = max(peor, float(np.linalg.norm(v[0] - v[1])))
    return peor


def medir(nombre):
    ficha = tomllib.load(open(os.path.join(AQUI, REPERTORIO, nombre + ".toml"), "rb"))
    ficha["duracion"] = round(ficha["duracion"] * 30) / 30
    mover.ritmo(60)
    orden = ("giro", "inclina", "ladea") if ficha.get("eje") == "lado" else ("giro", "ladea", "inclina")
    h = Humano(Glb(mover.GLB), orden=orden)
    m = Parkour(h, ficha, Clips(h, orden))
    m.preparar()
    q = np.load(os.path.join(TRABAJO, nombre + ".npy"))
    malos, fuerzas = m.sin_sosten(q)
    carga, rodilla = m.exigencia(q)
    torcido, suelta = m.torcido(q), m.pierna_suelta(q)
    if not ficha.get("fino", True):     # se juzga a los cuadros por segundo a los que se resolvió
        mover.ritmo(30)
        lento = Parkour(h, ficha, m.clips)
        lento.preparar()
        malos, fuerzas = lento.sin_sosten(q[::2])
        carga, rodilla = lento.exigencia(q[::2])
        malos = np.repeat(malos, 2)
        mover.ritmo(60)
    e = EMPALME * 2
    resbala = 0.0
    lugar = {}
    for f in range(e, m.F - e):
        h.poner(q[f])
        nuevo = {}
        for k in m.pisa[f]:
            l, punto = k.split(" ", 1)
            p = h.punto(*h.puntos[l][punto])[0]
            desde = lugar.get(k, (p, 0))[0]     # lo que se corrió desde que pisó
            n = m.superficie[f][k][0]     # lo que se levanta o se hunde no es resbalar: eso lo mira el montaje, con la malla
            d = p - desde
            if k in m.pisa[f + 1]:     # en el último cuadro ya se está yendo
                resbala = max(resbala, 100 * np.linalg.norm(d - n * (d @ n)))
            nuevo[k] = (desde, 0)
        lugar = nuevo
    flota = []
    for f in np.flatnonzero(m.rueda):
        h.poner(q[f])
        flota.append(m.tronco()[0] > 0.05)
    salto = np.degrees(np.abs(np.diff(q[e:-e], axis=0)))
    quietas = [i for i, n in enumerate(h.nombres) if i > 5 and not n.startswith(("rumbo", "rotacion"))]     # esas dos se compensan
    pose = h.pose_glb(q)
    veloz = [x for x in faltas_de_rapidez(h.cuerpo, pose) if x["valor"] > APURO * x["limite"]]
    fuera = [x for x in faltas(h.cuerpo.medir(pose)) if e <= x["cuadro"] < m.F - e and x["que"][:5] != "salto"
             and not (x["que"].startswith("hombro rumbo") and x["valor"] > -50 - MARGEN)]
    d = dict(zip(TOPES, (extremos(m, q), 100 * malos[e:-e].mean(), resbala, fuerzas[:, 2].max(), 100 * np.mean(flota or [0]), salto[:, quietas].max(), len(fuera), 100 * carga[0], rodilla[0], len(veloz), torcido[0], suelta[0])))
    marcas, _ = momentos(m, ficha)
    cuadros = []
    for f, x in enumerate(q):
        D, P = h.huesos(x)
        cuadros.append(dict(giros={k: v.round(6).tolist() for k, v in D.items()}, cadera=P["Hips"].round(6).tolist(),
                            centro=h.centro()[0].round(5).tolist(), toca=sorted(m.pisa[f]), libre=bool(m.libre[f]),
                            suelo=float(np.mean([p[2] for k, p in m.pisa[f].items() if m.superficie[f][k][0][2] > 0.9
                                                 and not k.endswith(("palma", "dedos"))] or [np.nan]))))
    with open(os.path.join(TRABAJO, nombre + ".json"), "w", encoding="utf-8") as fh:
        json.dump(dict(clip=nombre, cuadros=cuadros, cajas=ficha.get("caja", []), ficha={k: ficha[k] for k in ("entra", "sale", "quieto") if k in ficha},
                       marcas=marcas, medidas=d), fh)
    mal = ["%s %.1f %s (hasta %g)" % (k, d[k], TOPES[k][1], TOPES[k][0]) for k in TOPES if d[k] > TOPES[k][0]]
    cumple = m.cumple(q)
    mal += ["%s %s: %s" % (i, l, x) for i, l, _, faltan in cumple for x in faltan]
    d["fases"] = "".join("\n    %s %s: %s" % (i, l, ", ".join("%s %s" % x for x in medidas.items())) for i, l, medidas, _ in cumple)
    mal += ["%s %s %.0f° en %d" % (x["que"], x["lado"], x["valor"], x["cuadro"]) for x in fuera]
    mal += ["%s %s %d en %d (hasta %d)" % (x["que"], x["lado"], x["valor"], x["cuadro"], x["limite"]) for x in veloz]
    d["dónde"] = "%s en %d, rodilla %s en %d, %s en %d, %s en %d" % (*carga[1:], *rodilla[1:], *torcido[1:], *suelta[1:])
    return nombre, mal, d, marcas, h.nombres[quietas[int(salto[:, quietas].max(0).argmax())]]


def main():
    nombres = sys.argv[1:] or sorted(os.path.basename(x)[:-5] for x in glob.glob(os.path.join(AQUI, REPERTORIO, "*.toml")))
    pasan = 0
    with get_context("fork").Pool(10) as grupo:
        for n, mal, d, marcas, cual in grupo.imap(medir, nombres):
            pasan += not mal
            print("%-16s %s" % (n, "PASA" if not mal else "NO: " + "; ".join(mal)))
            print("    " + ", ".join("%s %s" % (k, v if isinstance(v, str) else "%.1f" % v) for k, v in d.items()) + " (%s) %s" % (cual, marcas))
    print("pasan %d de %d" % (pasan, len(nombres)))


if __name__ == "__main__":
    main()
