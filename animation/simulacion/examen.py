"""El examen: resuelve cada ficha tal como está y dice cuáles no están para mostrar. Una regla sirve si mejora el conjunto;
si para arreglar un movimiento hay que tocar su ficha, falta una regla.

    python simulacion/examen.py                 todas las fichas
    python simulacion/examen.py combo saltar    sólo ésas
    python simulacion/examen.py --ya            sin volver a resolver

Los topes humanos son lo que abarcan los clips de animador (Universal Animation Library, CC0), medidos con las mismas cuentas.
"""
import glob
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

import mover
from humano import ADELANTE, AQUI, LADOS, Humano
from pedir import leer
from revisar_cuerpo import Glb, faltas

A_LA_VEZ, PROCESOS = 4, 4
ANIMACION = os.path.dirname(AQUI)
# nombre: (desde, hasta, unidad, sólo en golpes)
TOPES = {
    "curva de la espalda": (10, 55, "°", False),
    "pelvis hacia adelante": (-28, 35, "°", False),
    "rodillas en un golpe": (30, 80, "°", True),
    "cabeza adelante del ombligo": (-10, 40, "cm", False),
    "los dos pies clavados en un golpe": (0, 30, "%", True),
    "ombligo entre los pies al avanzar": (65, 100, "%", False),
    "cuadros que no se sostienen": (0, 5, "%", False),
    "error del blanco": (0, 6, "cm", False),
    "articulaciones fuera de rango": (0, 0, "", False),
    # la fuerza sale del suelo: lo peor de todos los golpes. Medido en Sword_*, TreeChopping y Punch_Cross
    "giro del pie apoyado después del golpe": (0, 35, "°", True),
    "pico del pie, ms respecto del golpe": (-300, 0, "", True),
    "pico de la cadera, ms respecto del golpe": (-300, 0, "", True),
    "lo que el pecho se atrasa a la cadera, ms": (-35, 300, "", True),
    "giro del pecho antes del golpe": (54, 250, "°", True),
    "peso en el pie de adelante al golpear": (64, 160, "%", True),
    # el cuello lleva la cabeza. Sword_Regular_B queda fuera de la correlación (0,26): mira fijo mientras da la vuelta
    "cuello echado atrás": (-35, 15, "°", False),
    "la cabeza acompaña al pecho": (68, 100, "%", True),
}


def camino(nombre, ext):
    return os.path.join(AQUI, "work", nombre + ext)


def correr(orden, **mas):
    x = subprocess.run(orden, cwd=ANIMACION, capture_output=True, text=True, timeout=600,
                       env={**os.environ, "OMP_NUM_THREADS": "1", "PROCESOS": str(PROCESOS)}, **mas)
    return x.stdout + x.stderr


def resolver(nombre):
    return correr([sys.executable, "-W", "ignore", os.path.join(AQUI, "mover.py"),
                   os.path.join(AQUI, "fichas", nombre + ".toml"), camino(nombre, ".json")])


def malla(nombre):
    correr(["blender", "-b", "personajes/goblin/goblin_v14.blend", "--python", os.path.join(AQUI, "mostrar.py"), "--",
            camino(nombre, ".json"), camino(nombre, ".blend")])
    x = correr(["blender", "-b", camino(nombre, ".blend"), "--python", os.path.join(AQUI, "revisar_malla.py")])
    hallado = re.search(r"REV cruces \{(.*?)\}", x)
    return hallado.group(1) if hallado else "no se pudo revisar: " + x[-200:]


def rumbo(v):
    return np.degrees(np.unwrap(np.arctan2(v[:, 0], -v[:, 1])))


def desde_el_suelo(m, pies, cadera, pecho, fps):
    """En qué orden giran el pie que queda apoyado, la cadera y el pecho, y cuánto falta por girar cuando la hoja ya llegó."""
    largo = pies[:, :, 1, :2] - pies[:, :, 0, :2]
    giros = {l: rumbo(largo[:, i]) for i, l in enumerate(LADOS)}
    cadera, pecho = rumbo(cadera), rumbo(pecho)
    salida = []
    for f, _ in m.golpes:
        a, b = max(0, f - int(0.45 * fps)), min(m.F - 1, f + int(0.45 * fps))
        corte = np.sign(pecho[min(b, f + int(0.12 * fps))] - pecho[max(a, f - int(0.2 * fps))]) or 1.0

        def pico(y, hasta):
            r = np.gradient(y)[a:hasta + 1] * corte * fps
            return 1000 * (int(np.argmax(r)) + a - f) / fps, r.max()
        despues, tiempo = 0.0, None
        for l in LADOS:
            apoyo = [k for k in range(a, b + 1) if l + " bola a" in m.pisa[k]]
            luego = [k for k in apoyo if k >= f]
            if luego:
                despues = max(despues, np.ptp(giros[l][luego]))
            if all(k in apoyo for k in range(f - int(0.2 * fps), f + 1)):     # el que ya estaba en el suelo es el que empuja
                if np.ptp(giros[l][luego]) < 10:     # ya no gira: lo que se mueve después es que sale a dar el paso siguiente
                    apoyo = [k for k in apoyo if k <= f]
                r = np.gradient(giros[l])[apoyo] * fps
                if np.abs(r).max() > 60:
                    tiempo = 1000 * (apoyo[int(np.argmax(np.abs(r)))] - f) / fps
        tc, tp = pico(cadera, b)[0], pico(pecho, b)[0]
        antes = (pecho[f] - (pecho[a:f + 1] * corte).min() * corte) * corte
        salida.append((despues, -300 if tiempo is None else tiempo, tc, tp - tc, antes))
    x = np.array(salida)
    return [*x[:, :3].max(0), x[:, 3].min(), x[:, 4].min()]


def peso_delante(m, pies, centro):
    """Dónde cae el centro de masa entre los dos pies cuando llega la hoja: 0 % es sobre el de atrás, 100 % sobre el de adelante."""
    salida = []
    for f, _ in m.golpes:
        a, b = sorted(pies[f].mean(1)[:, :2], key=lambda p: p[1])     # se avanza hacia -Y
        salida.append(100 * (centro[f][:2] - b) @ (a - b) / ((a - b) @ (a - b)))
    return min(salida)


def medir(h, glb, nombre):
    ficha = leer(os.path.join(AQUI, "fichas", nombre + ".toml"))
    q = np.load(camino(nombre, ".npy"))
    mover.ritmo(mover.ritmo_de(q, ficha))
    m = mover.Movimiento(h, ficha)
    reposo = mover.pose_del_clip(h, glb, ficha.get("empieza", "idle-loop"))
    m.preparar(m.plantar(reposo) if "postura" in ficha else reposo)
    ombligo, cabeza, pies, frente, pelvis, masas, blanco, pecho = [], [], [], [], [], [], 0.0, []
    cara, centro = [], []
    for f in range(m.F):
        h.poner(q[f])
        ombligo.append(h.d.xpos[h.id["Spine"]].copy())
        cabeza.append(h.punto("Head", np.array([0, -0.03, 0.1]))[0])
        pies.append([[h.punto(*h.puntos[l][n])[0] for n in ("talon", "bola a")] for l in LADOS])
        a = h.eje("Hips", ADELANTE)[0]
        frente.append(a[:2] / np.linalg.norm(a[:2]))
        cara.append(h.eje("Head", ADELANTE)[0][:2])
        centro.append(h.centro()[0])
        pecho.append(h.eje("Chest", ADELANTE)[0][:2])
        pelvis.append(np.degrees(np.arcsin(np.clip(-a[2], -1, 1))))
        masas.append((None,) * 6 + (m.masas(m.arma[f]),))
        for hueso, corrido, lugar, peso in m.metas[f]:
            if corrido is not None and peso in (mover.META, mover.BLANCO):
                blanco = max(blanco, 100 * np.linalg.norm(h.punto(hueso, corrido)[0] - lugar))
    ombligo, cabeza, pies, frente = map(np.array, (ombligo, cabeza, pies, frente))
    fps = mover.FPS
    mano = np.array([m.mano_invisible(masas, f, crudo=True) for f in range(1, m.F - 1) if m.pisa[f]])
    v = np.gradient(ombligo, axis=0)[:, :2] * fps
    rapidez = np.linalg.norm(v, axis=1)
    va = np.array([rapidez[f] > 0.25 and bool(m.pisa[f]) for f in range(m.F)])
    # sólo si da pasos: al agacharse, estirarse o saltar con los dos pies no hay uno delante y otro detrás
    pasos = sum(1 for f in range(m.F) if len({n.split()[0] for n in m.pisa[f]}) == 1) > 0.1 * fps
    s = ((pies.mean(2)[:, :, :2] - ombligo[:, None, :2]) * (v / np.maximum(rapidez, 1e-6)[:, None])[:, None]).sum(2)
    quieto = (np.linalg.norm(np.gradient(pies, axis=0), axis=3) * fps < 0.04).all((1, 2))
    i = h.indice
    d = dict(zip(TOPES, (
        np.median(np.degrees(q[:, i["columna flexion"]])), np.median(pelvis),
        np.median(np.degrees(q[:, [i["rodilla Left"], i["rodilla Right"]]])),
        100 * np.median(((cabeza - ombligo)[:, :2] * frente).sum(1)), 100 * quieto.mean(),
        100 * ((s.max(1) > 0) & (s.min(1) < 0))[va].mean() if pasos and va.sum() > 5 else None,
        100 * (mano > [20, 5]).any(1).mean(), blanco,
        len(faltas(h.cuerpo.medir(h.pose_glb(np.clip(mover.a_60(q), h.minimo, h.maximo))))),
        *(desde_el_suelo(m, pies, frente, np.array(pecho), fps) if m.golpes else [None] * 5),
        peso_delante(m, pies, np.array(centro)) if m.golpes else None,
        np.percentile(np.degrees(q[:, i["cuello flexion"]]), 5),
        100 * np.corrcoef(np.gradient(rumbo(np.array(cara))), np.gradient(rumbo(np.array(pecho))))[0, 1])))
    return {k: x for k, x in d.items() if x is not None and (not TOPES[k][3] or m.golpes)}


def main():
    nombres = [a for a in sys.argv[1:] if a != "--ya"] or sorted(
        os.path.basename(x)[:-5] for x in glob.glob(os.path.join(AQUI, "fichas", "*.toml")))
    if "--ya" not in sys.argv:
        with ThreadPoolExecutor(A_LA_VEZ) as grupo:
            for n, x in zip(nombres, grupo.map(resolver, nombres)):
                if "Traceback" in x:
                    raise SystemExit("%s no se pudo resolver:\n%s" % (n, x[-600:]))
    with ThreadPoolExecutor(A_LA_VEZ) as grupo:
        cruces = dict(zip(nombres, grupo.map(malla, nombres)))
    glb = Glb(mover.GLB)
    h = Humano(glb)
    pasan = 0
    for n in nombres:
        d = medir(h, glb, n)
        mal = ["%s %.0f%s (va de %g a %g)" % (k, x, TOPES[k][2], *TOPES[k][:2]) for k, x in d.items()
               if not TOPES[k][0] <= x <= TOPES[k][1]]
        if cruces[n]:
            mal.append("se atraviesa: " + cruces[n])
        pasan += not mal
        print("%-14s %s" % (n, "PASA" if not mal else "NO: " + "; ".join(mal)))
        print("    " + ", ".join("%s %.0f" % (k, x) for k, x in d.items()))
    print("pasan %d de %d" % (pasan, len(nombres)))


if __name__ == "__main__":
    main()
