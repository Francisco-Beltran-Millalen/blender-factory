"""Suavidad y golpes de cada articulación, contra lo que es normal (`cuerpo.toml`, `[suavidad]`). Sin Blender.

    python3 generador/revisar_cuerpo.py <glb> [patrones] --suavidad [--peores 25]
    python3 generador/suavidad.py calibrar        # vuelve a escribir los topes de `[suavidad.normal]` desde las referencias

Cada canal es un ángulo de la ontología (flexión, lado, giro), hacia dónde apunta el brazo visto desde el pecho, o el lugar en
el mundo de manos, cabeza y pies. Se mide a 60 cuadros por segundo; un ciclo se mide cerrado sobre sí mismo.

    rapidez    lo más rápido                          frenazo    lo que pierde en dos cuadros una velocidad (parar o volverse)
    aceleracion                                       tope       la velocidad con que llega a un límite duro de la articulación
    tiron      la derivada de la aceleración          pico       un cuadro que se sale solo y vuelve
    temblor    ir y venir cuadro por medio            cierre     lo que no cierra un ciclo

Lo normal sale de datos: lo más que hacen los clips de locomoción de un animador (Universal Animation Library, CC0) y los clips
del goblin que la persona dueña aprobó. Para comparar cuerpos de distinto tamaño el tiempo se cuenta en péndulos de la pierna,
sqrt(pierna / g), y los lugares en piernas.
"""
import fnmatch
import json
import os
import re
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import cuerpo as C  # noqa: E402
import revisar_cuerpo as R  # noqa: E402

S = C.CUERPO["suavidad"]
FPS = R.FPS
G = 9.81
MEDIDAS = ("rapidez", "aceleracion", "tiron", "frenazo", "tope", "pico", "temblor")
ORDEN_TIEMPO = {"rapidez": 1, "aceleracion": 2, "tiron": 3, "frenazo": 1, "tope": 1, "pico": 2, "temblor": 1}
EN_EL_MUNDO = {"mano": "Hand", "pie": "Foot", "cabeza": "Head"}
RAIZ = os.path.dirname(AQUI)
REFERENCIAS = [os.path.join(RAIZ, "referencias", "Universal Animation Library%s[Standard]" % n, "Unreal-Godot",
                            "UAL%s_Standard_RM.glb" % (n.strip() or "1")) for n in ("", " 2")]
APROBADOS = os.path.join(RAIZ, "personajes", "goblin", "export", "goblin_trote.glb")
ESTADOS = os.path.join(RAIZ, "personajes", "goblin", "export", "goblin_states.json")


def pierna(cuerpo):
    return float(np.linalg.norm(cuerpo.lugar["LeftLowerLeg"] - cuerpo.lugar["LeftUpperLeg"])
                 + np.linalg.norm(cuerpo.lugar["LeftFoot"] - cuerpo.lugar["LeftLowerLeg"]))


def es_ciclo(clip):
    return clip.lower().endswith("loop")


def canales(cuerpo, pose, medidas):
    """{(canal, lado): (cuadros, n)}. Los ángulos en grados; `brazo` es un vector unitario; los del mundo, en piernas."""
    salida = {}
    for (articulacion, movimiento, lado), v in medidas.items():
        if articulacion == "hombro" and movimiento != "rotacion":
            continue
        x = np.array(v, float)
        hay = ~np.isnan(x)
        if hay.sum() < 4:
            continue
        x = np.degrees(np.unwrap(np.radians(np.interp(np.arange(len(x)), np.flatnonzero(hay), x[hay]))))
        x[~hay] = np.nan
        salida[articulacion + " " + movimiento, lado] = x[:, None]
    pecho = pose["Chest"][0] @ cuerpo.giro["Chest"].T
    L = pierna(cuerpo)
    for lado in ("Left", "Right"):
        salida["brazo", lado] = R.traer(pecho, R.unidad(pose[lado + "LowerArm"][1] - pose[lado + "UpperArm"][1]))
        for nombre in ("mano", "pie"):
            salida[nombre, lado] = pose[lado + EN_EL_MUNDO[nombre]][1] / L
    salida["cabeza", ""] = pose["Head"][1] / L
    return salida


def derivar(x, orden, vuelta):
    """`vuelta`: en un ciclo, cómo llegan los primeros cuadros a la vuelta siguiente; así se mide cerrado."""
    if vuelta:
        x = np.concatenate([x[:-1], vuelta(x[:orden])])
    return np.diff(x, orden, axis=0) * FPS ** orden


def siguiente_vuelta(pose, L):
    """El avance y el giro de un ciclo, sacados de la cadera, para los lugares en el mundo."""
    giro, lugar = pose["Hips"]
    R_ = giro[-1] @ giro[0].T
    corre = (lugar[-1] - R_ @ lugar[0]) / L
    return lambda x: x @ R_.T + corre


def norma(v):
    return np.linalg.norm(v, axis=1)


def peor(serie, orden):
    """(valor, cuadro) del máximo; `orden` de la derivada, para centrar el cuadro."""
    if not len(serie) or np.all(np.isnan(serie)):
        return 0.0, 0
    k = int(np.nanargmax(serie))
    return float(serie[k]), k + (orden + 1) // 2


def limites_duros(canal):
    articulacion, _, movimiento = canal.partition(" ")
    if canal in S["tope"]:
        return S["tope"][canal]
    rango = C.RANGOS.get((articulacion, movimiento))
    return rango[:2] if rango else (None, None)


def medir_canal(canal, x, vuelta):
    """{medida: (valor, cuadro)}. El brazo se pasa a grados; los del mundo quedan en piernas."""
    escala = np.degrees(1.0) if canal == "brazo" else 1.0
    mundo = canal in EN_EL_MUNDO
    ciclo = vuelta is not None
    v, a, j = (derivar(x, n, vuelta) * escala for n in (1, 2, 3))
    fuera = {"rapidez": peor(norma(v), 1), "aceleracion": peor(norma(a), 2), "tiron": peor(norma(j), 3)}
    if len(v) > 2:
        despues = np.roll(v, -2, axis=0) if ciclo else v[2:]
        antes = v if ciclo else v[:-2]
        rapidez = norma(antes)
        sigue = np.sum(antes * despues, axis=1) / np.maximum(rapidez, 1e-9)
        pierde = np.where(rapidez > 1e-6, rapidez - sigue, 0.0)
        k, cuadro = peor(pierde, 1)
        fuera["frenazo"] = (k, cuadro + 1)
    ant, sig = np.roll(a, 1, axis=0), np.roll(a, -1, axis=0)
    solo = (np.sum(a * ant, axis=1) < -0.3 * np.sum(a * a, axis=1)) & (np.sum(a * sig, axis=1) < -0.3 * np.sum(a * a, axis=1))
    if not ciclo and len(solo):
        solo[[0, -1]] = False
    fuera["pico"] = peor(np.where(solo, norma(a), 0.0), 2)
    w1, w2 = np.roll(v, 1, axis=0), np.roll(v, -1, axis=0)
    alterna = (np.sum(v * w1, axis=1) < 0) & (np.sum(v * w2, axis=1) < 0)
    if not ciclo and len(alterna):
        alterna[[0, -1]] = False
    fuera["temblor"] = peor(np.where(alterna, np.minimum(norma(v), np.minimum(norma(w1), norma(w2))), 0.0), 1)
    if not mundo and x.shape[1] == 1:
        minimo, maximo = limites_duros(canal)
        llega = np.zeros(len(v))
        posicion = x[1:len(v) + 1, 0] if not ciclo else np.roll(x[:-1, 0], -1)
        for limite, signo in ((minimo, -1.0), (maximo, 1.0)):
            if isinstance(limite, (int, float)):
                cerca = signo * (limite - posicion) < S["margen"]
                llega = np.maximum(llega, np.where(cerca, signo * v[:, 0], 0.0))
        fuera["tope"] = peor(np.nan_to_num(llega), 1)
    return fuera


def medir_clip(cuerpo, pose, medidas, clip):
    mundo = igual = None
    if es_ciclo(clip):
        mundo, igual = siguiente_vuelta(pose, pierna(cuerpo)), lambda x: x
    return {clave: medir_canal(clave[0], x, mundo if clave[0] in EN_EL_MUNDO else igual)
            for clave, x in canales(cuerpo, pose, medidas).items()}


def pendulo(cuerpo):
    return float(np.sqrt(pierna(cuerpo) / G))


def normal(canal, medida, tau):
    """El tope de `medida` para un cuerpo cuyo péndulo dura `tau` segundos."""
    guardado = S["normal"].get(canal, {}).get(medida, 0.0)
    return max(guardado, S["piso"][medida] * (S["piso_mundo"] if canal in EN_EL_MUNDO else 1.0)) / tau ** ORDEN_TIEMPO[medida]


def faltas_de_suavidad(cuerpo, pose, medidas, clip):
    tau = pendulo(cuerpo)
    lista = []
    for (canal, lado), hechas in medir_clip(cuerpo, pose, medidas, clip).items():
        for medida, (valor, cuadro) in hechas.items():
            limite = normal(canal, medida, tau)
            if valor > limite * S["tolerancia"]:
                lista.append(dict(que=medida, canal=canal, lado=lado, cuadro=cuadro, valor=valor, normal=limite,
                                  veces=valor / limite))
    if es_ciclo(clip):
        for (canal, lado), x in canales(cuerpo, pose, medidas).items():
            salto = float(np.nan_to_num(np.linalg.norm(x[-1] - x[0]))) * (np.degrees(1.0) if canal == "brazo" else 1.0)
            tope = S["cierre"] / (100.0 if canal in EN_EL_MUNDO else 1.0)
            if salto > tope and canal not in EN_EL_MUNDO:
                lista.append(dict(que="cierre", canal=canal, lado=lado, cuadro=len(x) - 1, valor=salto, normal=tope,
                                  veces=salto / tope))
    return sorted(lista, key=lambda f: -f["veces"])


def ranking(informe, peores):
    """Las peores de todos los clips, una por clip y articulación."""
    vistas, filas = set(), []
    for clip, faltas in informe.items():
        for f in faltas:
            filas.append((f["veces"], clip, f))
    filas.sort(key=lambda t: -t[0])
    print("\n%-28s %-18s %-5s %-11s %6s %10s %10s %5s" % ("clip", "canal", "lado", "medida", "cuadro", "valor", "normal", "veces"))
    for veces, clip, f in filas:
        if (clip, f["canal"], f["lado"]) in vistas:
            continue
        vistas.add((clip, f["canal"], f["lado"]))
        print("%-28s %-18s %-5s %-11s %6d %10.0f %10.0f %5.2f" % (clip, f["canal"], f["lado"], f["que"], f["cuadro"],
                                                                  f["valor"], f["normal"], veces))
        if len(vistas) >= peores:
            break
    print("\n%d clips, %d sin golpes; %d pares de clip y canal sobre lo normal, %d medidas en total" % (
        len(informe), sum(1 for v in informe.values() if not v),
        len({(c, f["canal"], f["lado"]) for c, v in informe.items() for f in v}), len(filas)))


def referencias():
    """[(glb, cuerpo, clips)] de donde sale lo normal."""
    fuera = []
    for ruta in REFERENCIAS:
        glb = R.Glb(ruta, R.UAL)
        clips = [c for c in glb.clips if any(fnmatch.fnmatchcase(c, p) for p in S["animador"])]
        fuera.append((glb, R.Cuerpo(glb), clips))
    glb = R.Glb(APROBADOS)
    with open(ESTADOS, encoding="utf-8") as fh:
        estados = json.load(fh)["goblin_trote.glb"]
    fuera.append((glb, R.Cuerpo(glb), [c for c in glb.clips if estados.get(c) == "aprobada"]))
    return fuera


def calibrar():
    tope, de_quien = {}, {}
    for glb, cuerpo, clips in referencias():
        tau = pendulo(cuerpo)
        for clip in clips:
            pose = glb.pose(clip)
            for (canal, _), hechas in medir_clip(cuerpo, pose, cuerpo.medir(pose), clip).items():
                for medida, (valor, _) in hechas.items():
                    v = valor * tau ** ORDEN_TIEMPO[medida]
                    if v > tope.get((canal, medida), 0.0):
                        tope[canal, medida], de_quien[canal, medida] = v, clip
        print("# %d clips de referencia: %s" % (len(clips), ", ".join(clips)), file=sys.stderr)
    lineas = ["[suavidad.normal]     # escrito por `suavidad.py calibrar`; tiempo en péndulos de la pierna"]
    for canal in sorted({c for c, _ in tope}):
        lineas.append('"%s" = { %s }' % (canal, ", ".join("%s = %.4g" % (m, tope[canal, m]) for m in MEDIDAS
                                                       if (canal, m) in tope)))
    ruta = os.path.join(AQUI, "cuerpo.toml")
    with open(ruta, encoding="utf-8") as fh:
        texto = fh.read()
    texto = re.sub(r"\[suavidad\.normal\].*?(?=\n\n)", lambda _: "\n".join(lineas), texto, flags=re.S)
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write(texto)
    for clave, clip in sorted(de_quien.items()):
        if clave[1] in ("rapidez", "frenazo"):
            print("# %-18s %-9s lo pone %s" % (*clave, clip), file=sys.stderr)


if __name__ == "__main__":
    if sys.argv[1:] == ["calibrar"]:
        calibrar()
    else:
        sys.exit(__doc__)
