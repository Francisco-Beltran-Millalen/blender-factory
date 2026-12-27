"""Vuelve a resolver los brazos de un cuadro de la espada a dos manos con el cuerpo de MyoSim (`cuerpo_myo.py`) y los
compara con los del clip. No cambia ninguna animación: escribe la pose nueva en un `.json` si se le pide.

    python3 -m venv simulacion/.venv && simulacion/.venv/bin/pip install -r simulacion/requirements.txt
    simulacion/.venv/bin/python simulacion/resolver_clip.py personajes/goblin/export/goblin.glb 2h-block-thrust 12 [json]

El `.json` trae, por hueso, el giro desde el reposo en los ejes de Blender (se multiplica por la matriz de reposo).
"""
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(AQUI, "..", "generador"), AQUI]
from cuerpo_myo import LADOS, CuerpoMyo  # noqa: E402
from revisar_cuerpo import Cuerpo, Glb, faltas, girar_por_el_camino_corto, matriz, unidad  # noqa: E402

A_BLENDER = np.array([[1.0, 0, 0], [0, 0, -1], [0, 1, 0]])
ESPADA = "Espada2H"
CADENA = ("Shoulder", "UpperArm", "LowerArm", "Hand")


def marco(largo, hacia):
    """Ejes con el primero a lo largo y el segundo lo más parecido a `hacia`."""
    u = unidad(largo)
    s = unidad(hacia - u * (hacia @ u))
    return np.stack([u, s, np.cross(u, s)], axis=1)


def ejes_de_mano(giro):
    """Dedos, pulgar y palma: en el esqueleto del juego los dedos van en Y y el pulgar en Z."""
    return np.stack([giro[:, 1], giro[:, 2], np.cross(giro[:, 1], giro[:, 2])], axis=1)


def resolver(glb, clip, cuadro):
    cuerpo = Cuerpo(glb)
    pose = {h: (g[cuadro], p[cuadro]) for h, (g, p) in glb.pose(clip).items()}
    D = {h: g @ cuerpo.giro[h].T for h, (g, _) in pose.items()}
    P = {h: p for h, (_, p) in pose.items()}
    pecho, origen = D["Chest"], P["Chest"]

    nodo = next(n for n in glb.j["nodes"] if n.get("name") == ESPADA)
    corrido = np.array(nodo["translation"])
    mano = pose["RightHand"][0]
    puno = P["RightHand"] + mano @ corrido
    hoja = -(mano @ matriz(np.array(nodo["rotation"], float)))[:, 2]
    puno_i = P["LeftHand"] + pose["LeftHand"][0] @ (corrido * [-1.0, 1.0, 1.0])
    agarre = {}
    for lado, centro in (("Right", puno), ("Left", puno_i)):
        ejes = ejes_de_mano(pose[lado + "Hand"][0])
        agarre[lado] = (ejes.T @ (centro - P[lado + "Hand"]), ejes.T @ hoja)

    medidas = {lado: [A_BLENDER @ (cuerpo.lugar[lado + h] - cuerpo.lugar["Chest"]) for h in CADENA] for lado in LADOS}
    myo = CuerpoMyo(medidas)
    x, error = myo.sostener(A_BLENDER @ pecho.T @ (puno - origen), A_BLENDER @ pecho.T @ hoja,
                            float((puno - puno_i) @ hoja), agarre)

    def al_mundo(v):
        return pecho @ A_BLENDER.T @ v
    for lado in LADOS:
        hombro, codo, muneca, ejes, _ = myo.brazo(lado)
        cl, ua, la, ha = (lado + h for h in CADENA)
        hombro, codo, muneca = (al_mundo(v) + origen for v in (hombro, codo, muneca))
        desde = unidad(pecho @ cuerpo.largo(cl, ua))
        D[cl] = np.stack([girar_por_el_camino_corto(desde, unidad(hombro - P[cl]), pecho[:, k]) for k in range(3)], 1)
        brazo, antebrazo = codo - hombro, muneca - codo
        u0, f0 = cuerpo.largo(ua, la), cuerpo.largo(la, ha)
        D[ua] = marco(brazo, antebrazo) @ marco(u0, f0).T
        D[la] = (marco(antebrazo, np.cross(np.cross(brazo, antebrazo), antebrazo))
                 @ marco(f0, np.cross(np.cross(u0, f0), f0)).T)
        D[ha] = marco(al_mundo(ejes[:, 0]), al_mundo(ejes[:, 1])) @ ejes_de_mano(cuerpo.giro[ha]).T
        for hijo, padre in ((ua, cl), (la, ua), (ha, la)):
            P[hijo] = P[padre] + D[padre] @ (cuerpo.lugar[hijo] - cuerpo.lugar[padre])
    nueva = {h: ((D[h] @ cuerpo.giro[h])[None], P[h][None]) for h in pose}
    vieja = {h: (g[None], p[None]) for h, (g, p) in pose.items()}
    return cuerpo.medir(vieja), cuerpo.medir(nueva), error, myo.angulos(x), {
        lado + h: (A_BLENDER @ D[lado + h] @ A_BLENDER.T).tolist() for lado in LADOS for h in CADENA}


def main():
    ruta, clip, cuadro = sys.argv[1], sys.argv[2], int(sys.argv[3])
    antes, despues, error, angulos, huesos = resolver(Glb(ruta), clip, cuadro)
    print("%s, cuadro %d: la mano se corre %.0f mm, las manos calzan en el mango a %.1f mm, la hoja a %.1f°" % (
        clip, cuadro, error["lugar_m"] * 1000, error["agarre_m"] * 1000, error["hoja_grados"]))
    for nombre, medidas in (("antes", antes), ("después", despues)):
        print("  %-8s muñecas %s; faltas: %s" % (
            nombre, " y ".join("%.0f°" % medidas["muneca", "doblez", lado][0] for lado in LADOS),
            ", ".join("%s %s %.0f°" % (f["que"], f["lado"], f["valor"]) for f in faltas(medidas)) or "ninguna"))
    for lado, a in angulos.items():
        print("  MyoSim %-5s %s" % (lado, ", ".join("%s %.0f" % v for v in a.items())))
    if len(sys.argv) > 4:
        with open(sys.argv[4], "w", encoding="utf-8") as fh:
            json.dump(dict(clip=clip, cuadro=cuadro, huesos=huesos), fh)


if __name__ == "__main__":
    main()
