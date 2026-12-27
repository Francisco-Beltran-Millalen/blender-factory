"""El golpe desde arriba a dos manos rehecho de cuerpo entero: el cuerpo se arma en el orden de `cuerpo.toml` (pies y peso,
cadera, columna, brazos) y los brazos los resuelve el cuerpo de MyoSim (`cuerpo_myo.py`) cuadro a cuadro.

    simulacion/.venv/bin/python simulacion/golpe_arriba.py personajes/goblin/export/goblin.glb simulacion/work/golpe.json

Las claves son nuestras. Del clip actual (`2h-swing-up`) salen sólo la guardia, donde empieza y termina, y el agarre.
Ejes: los del GLB (Y arriba, +Z al frente, +X a la izquierda del personaje).
"""
import json
import os
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d

from resolver_clip import A_BLENDER, CADENA, ESPADA, ejes_de_mano, marco
from cuerpo_myo import LADOS, CuerpoMyo
from revisar_cuerpo import ARRIBA, FRENTE, Cuerpo, Glb, faltas, girar_por_el_camino_corto, matriz, orden_del_golpe, unidad

CLIP = "2h-swing-up"
MARCAS = dict(windup=0, release=24, recover=36)
CUADROS = 97

# cuadro: giro de cadera (+ = a la izquierda), cadera a la izquierda, arriba y adelante (m), inclinación de la cadera,
# giro del pecho sobre la cadera, inclinación del pecho sobre la cadera (+ = adelante), grados
CUERPO = {
    0: (0, 0.000, 0.000, 0.000, 0, -15, 6),
    6: (-8, 0.010, -0.025, 0.000, 2, -16, 7),
    18: (-24, 0.030, 0.000, -0.020, -4, -22, -8),
    24: (-22, 0.030, -0.010, 0.030, -2, -24, -12),
    28: (0, 0.010, -0.040, 0.100, 4, -16, 0),
    32: (16, 0.000, -0.085, 0.150, 9, 0, 16),
    36: (20, -0.005, -0.105, 0.165, 11, 4, 23),
    42: (18, -0.005, -0.110, 0.165, 11, 2, 24),
    56: (10, 0.000, -0.070, 0.110, 7, -6, 16),
    74: (2, 0.000, -0.020, 0.030, 2, -13, 8),
    96: (0, 0.000, 0.000, 0.000, 0, -15, 6),
}
# el pie derecho da el paso y vuelve: cuadro: (adelante, alto) en metros
PASO = {0: (0, 0), 20: (0, 0), 25: (0.13, 0.07), 30: (0.27, 0.0), 58: (0.27, 0.0), 66: (0.13, 0.05), 74: (0, 0), 96: (0, 0)}
# el talón izquierdo se levanta cuando el peso pasa adelante: cuadro: grados
TALON = {0: 0, 24: 0, 32: 26, 44: 28, 60: 14, 72: 0, 96: 0}
# la espada desde el pecho, en ejes que siguen al pecho sólo en su giro: cuadro: (puño, dirección de la hoja).
# None = la guardia
ARMA = {
    0: None,
    7: ((-0.06, 0.04, 0.27), (0.02, 0.90, 0.35)),
    14: ((-0.06, 0.30, 0.29), (0.05, 0.96, -0.28)),
    20: ((-0.07, 0.42, 0.25), (0.03, 0.80, -0.60)),
    25: ((-0.07, 0.43, 0.25), (0.02, 0.70, -0.71)),
    29: ((-0.04, 0.30, 0.33), (0.03, 0.97, 0.20)),
    32: ((-0.02, 0.04, 0.37), (0.00, 0.40, 0.92)),
    36: ((-0.02, -0.18, 0.31), (0.00, -0.22, 0.97)),
    43: ((-0.02, -0.21, 0.29), (0.02, -0.30, 0.95)),
    58: ((-0.04, -0.14, 0.28), (0.04, 0.30, 0.95)),
    74: ((-0.06, -0.09, 0.28), (0.02, 0.75, 0.66)),
    96: None,
}
CABEZA_SIGUE = 0.35
PECHO_ESPINA = 0.5
FILO_LLENO = 0.05   # metros por cuadro de la punta desde donde los nudillos miran al corte


def girar(eje, grados):
    a, (x, y, z) = np.radians(grados), eje
    k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def curva(claves, suave=1.0):
    """Las claves unidas sin pasarse de ellas ni frenar en las que van de paso, y apenas redondeadas."""
    t = sorted(claves)
    v = PchipInterpolator(t, np.array([claves[k] for k in t], float), axis=0)(np.arange(CUADROS))
    return gaussian_filter1d(v, suave, axis=0, mode="nearest")


def tronco(cuerpo, guardia, f, c):
    """Cadera, columna, cuello y cabeza del cuadro."""
    giro, x, y, z, inclina, giro_pecho, inclina_pecho = c
    lateral = np.array([1.0, 0, 0])
    D, P = {}, {}
    D["Hips"] = girar(ARRIBA, giro) @ girar(lateral, inclina)
    P["Hips"] = guardia["Hips"][1] + np.array([x, y, z])
    pecho = D["Hips"] @ girar(ARRIBA, giro_pecho) @ girar(lateral, inclina_pecho)
    D["Spine"] = D["Hips"] @ girar(ARRIBA, giro_pecho * PECHO_ESPINA) @ girar(lateral, inclina_pecho * PECHO_ESPINA)
    D["Chest"] = pecho
    mira = guardia["Head"][0] @ cuerpo.giro["Head"].T
    yaw = np.degrees(np.arctan2(*(pecho @ FRENTE)[[0, 2]]))
    baja = np.degrees(np.arctan2(-(pecho @ FRENTE)[1], np.hypot(*(pecho @ FRENTE)[[0, 2]])))
    D["Head"] = girar(ARRIBA, yaw * CABEZA_SIGUE * 0.5) @ girar(lateral, baja * CABEZA_SIGUE) @ mira
    D["Neck"] = girar(ARRIBA, yaw * 0.5) @ girar(lateral, baja * 0.6)
    for hijo, padre in (("Spine", "Hips"), ("Chest", "Spine"), ("Neck", "Chest"), ("Head", "Neck")):
        P[hijo] = P[padre] + D[padre] @ (cuerpo.lugar[hijo] - cuerpo.lugar[padre])
    return D, P


def pierna(cuerpo, guardia, D, P, lado, paso, talon):
    """El pie donde manda el paso, y la rodilla hacia donde apunta el pie, girada un poco con la cadera."""
    ul, ll, ft, to = (lado + h for h in ("UpperLeg", "LowerLeg", "Foot", "Toes"))
    D0 = {h: guardia[h][0] @ cuerpo.giro[h].T for h in (ul, ll, ft, to)}
    costado = unidad(np.cross(ARRIBA, D0[ft] @ FRENTE))
    rueda = girar(costado, talon)
    dedos = guardia[to][1] + np.array([0, paso[1], paso[0]])
    D[ft], D[to] = rueda @ D0[ft], D0[to]
    tobillo = dedos + rueda @ (guardia[ft][1] - guardia[to][1])
    P[ul] = P["Hips"] + D["Hips"] @ (cuerpo.lugar[ul] - cuerpo.lugar["Hips"])
    l1 = np.linalg.norm(cuerpo.lugar[ll] - cuerpo.lugar[ul])
    l2 = np.linalg.norm(cuerpo.lugar[ft] - cuerpo.lugar[ll])
    hacia = tobillo - P[ul]
    largo = np.linalg.norm(hacia)
    alcance = min(largo, 0.985 * (l1 + l2))
    eje = hacia / largo
    giro = np.degrees(np.arctan2(*(D["Hips"] @ FRENTE)[[0, 2]]))
    rodilla = girar(ARRIBA, giro * 0.3) @ (D0[ul] @ FRENTE)
    rodilla = unidad(rodilla - eje * (rodilla @ eje))
    adelante = (l1 * l1 + alcance * alcance - l2 * l2) / (2 * alcance)
    P[ll] = P[ul] + eje * adelante + rodilla * np.sqrt(max(0.0, l1 * l1 - adelante * adelante))
    P[ft], P[to] = P[ul] + eje * alcance, None
    for hueso, siguiente in ((ul, ll), (ll, ft)):
        u0 = cuerpo.largo(hueso, siguiente)
        D[hueso] = marco(P[siguiente] - P[hueso], rodilla) @ marco(u0, FRENTE).T
    P[to] = P[ft] + D[ft] @ (cuerpo.lugar[to] - cuerpo.lugar[ft])
    return largo - alcance


def main():
    ruta, salida = sys.argv[1], sys.argv[2]
    glb = Glb(ruta)
    cuerpo = Cuerpo(glb)
    actual = glb.pose(CLIP)
    guardia = {h: (g[0], p[0]) for h, (g, p) in actual.items()}
    nodo = next(n for n in glb.j["nodes"] if n.get("name") == ESPADA)
    corrido, en_mano = np.array(nodo["translation"]), matriz(np.array(nodo["rotation"], float))
    mano, mano_i = guardia["RightHand"], guardia["LeftHand"]
    puno, hoja = mano[1] + mano[0] @ corrido, -(mano[0] @ en_mano)[:, 2]
    puno_i = mano_i[1] + mano_i[0] @ (corrido * [-1.0, 1.0, 1.0])
    agarre = {}
    for lado, centro in (("Right", puno), ("Left", puno_i)):
        ejes = ejes_de_mano(guardia[lado + "Hand"][0])
        agarre[lado] = (ejes.T @ (centro - guardia[lado + "Hand"][1]), ejes.T @ hoja)
    separacion = float((puno - puno_i) @ hoja)

    c, paso, talon = curva(CUERPO, 1.2), curva(PASO, 0.8), curva(TALON, 1.5)
    cuadros, corto = [], 0.0
    for f in range(CUADROS):
        D, P = tronco(cuerpo, guardia, f, c[f])
        for lado, p, t in (("Right", paso[f], 0.0), ("Left", (0.0, 0.0), talon[f])):
            corto = max(corto, pierna(cuerpo, guardia, D, P, lado, p, t))
        cuadros.append((D, P))

    def marco_del_pecho(D):
        return girar(ARRIBA, np.degrees(np.arctan2(*(D["Chest"] @ FRENTE)[[0, 2]])))
    g0 = marco_del_pecho(cuadros[0][0])
    quieta = (g0.T @ (puno - cuadros[0][1]["Chest"]), g0.T @ hoja)
    claves = {k: (quieta if v is None else v) for k, v in ARMA.items()}
    punos = curva({k: v[0] for k, v in claves.items()}, 0.8)
    # la hoja gira en el plano del golpe: se une por ángulo, no en línea recta
    alto = {k: np.unwrap([np.arctan2(v[1][1], v[1][2])])[0] for k, v in claves.items()}
    for a, b in zip(sorted(alto), sorted(alto)[1:]):
        alto[b] = alto[a] + np.arctan2(np.sin(alto[b] - alto[a]), np.cos(alto[b] - alto[a]))
    alto, de_lado = curva(alto, 0.8), curva({k: unidad(np.array(v[1], float))[0] for k, v in claves.items()}, 0.8)
    plano = np.sqrt(1 - de_lado ** 2)
    hojas = np.stack([de_lado, np.sin(alto) * plano, np.cos(alto) * plano], axis=1)

    myo = CuerpoMyo({lado: [A_BLENDER @ (cuerpo.lugar[lado + h] - cuerpo.lugar["Chest"]) for h in CADENA]
                     for lado in LADOS})
    metas = []
    for (D, P), p, h in zip(cuadros, punos, hojas):
        g = A_BLENDER @ D["Chest"].T @ marco_del_pecho(D)
        metas.append((g @ p, unidad(g @ h)))
    punta = np.gradient(np.array([p + h * 0.8 for p, h in metas]), axis=0)
    for f, (p, h) in enumerate(metas):
        corte = punta[f] - h * (punta[f] @ h)
        manda = np.interp(f, (22, 28, 36, 42), (0, 1, 1, 0))
        metas[f] = (p, h, manda * corte / max(FILO_LLENO, np.linalg.norm(corte)))
    x, errores = myo.recorrer(metas, separacion, agarre, ARMA)

    if "--detalle" in sys.argv:
        for f in range(0, CUADROS, 3):
            print("c%-3d puño pedido %s, corrido %3.0f mm, hoja %4.1f°, salto %3.0f°" % (
                f, np.round(metas[f][0], 2), errores[f, 0] * 1000, errores[f, 2],
                np.degrees(np.abs(np.diff(x[max(0, f - 3):f + 1], axis=0)).max()) if f else 0))
        print("mayor salto por cuadro: c%d" % np.abs(np.diff(x, axis=0)).max(axis=1).argmax())

    listos = []
    for f, (D, P) in enumerate(cuadros):
        myo.poner(x[f])
        pecho, origen = D["Chest"], P["Chest"]
        for lado in LADOS:
            hombro, codo, muneca, ejes, _ = myo.brazo(lado)
            cl, ua, la, ha = (lado + h for h in CADENA)
            P[cl] = origen + pecho @ (cuerpo.lugar[cl] - cuerpo.lugar["Chest"])
            hombro, codo, muneca = (pecho @ A_BLENDER.T @ v + origen for v in (hombro, codo, muneca))
            desde = unidad(pecho @ cuerpo.largo(cl, ua))
            D[cl] = np.stack([girar_por_el_camino_corto(desde, unidad(hombro - P[cl]), pecho[:, k])
                              for k in range(3)], 1)
            brazo, antebrazo = codo - hombro, muneca - codo
            u0, f0 = cuerpo.largo(ua, la), cuerpo.largo(la, ha)
            D[ua] = marco(brazo, antebrazo) @ marco(u0, f0).T
            D[la] = (marco(antebrazo, np.cross(np.cross(brazo, antebrazo), antebrazo))
                     @ marco(f0, np.cross(np.cross(u0, f0), f0)).T)
            D[ha] = marco(pecho @ A_BLENDER.T @ ejes[:, 0], pecho @ A_BLENDER.T @ ejes[:, 1]) @ ejes_de_mano(
                cuerpo.giro[ha]).T
            for hijo, padre in ((ua, cl), (la, ua), (ha, la)):
                P[hijo] = P[padre] + D[padre] @ (cuerpo.lugar[hijo] - cuerpo.lugar[padre])
        listos.append((D, P))

    pose = {h: (np.stack([D[h] @ cuerpo.giro[h] for D, _ in listos]), np.stack([P[h] for _, P in listos]))
            for h in guardia}
    print("a la pierna le faltaron %.0f mm; la mano se corre hasta %.0f mm (media %.0f); manos en el mango a %.1f mm; "
          "hoja a %.1f°" % (corto * 1000, errores[:, 0].max() * 1000, errores[:, 0].mean() * 1000,
                            errores[:, 1].max() * 1000, errores[:, 2].max()))
    for nombre, p in (("actual", actual), ("nuevo", pose)):
        m = cuerpo.medir(p)
        print(nombre, "muñecas hasta", ["%.0f°" % np.max(m["muneca", "doblez", lado]) for lado in LADOS])
        for q in faltas(m):
            print("   %s %s: %.0f° %s en el cuadro %d (%d cuadros)" % (q["que"], q["lado"], q["valor"], q["sentido"],
                                                                      q["cuadro"], q["cuadros"]))
        o = orden_del_golpe(p, MARCAS)
        print("   golpe:", ", ".join("%s c%d %d°/s" % t for t in o["picos"]), o["problemas"] or "bien encadenado")
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as fh:
        json.dump(dict(clip=CLIP, cuadros=[
            dict(giros={h: (A_BLENDER @ D[h] @ A_BLENDER.T).round(6).tolist() for h in D},
                 cadera=(A_BLENDER @ P["Hips"]).round(6).tolist()) for D, P in listos]), fh)


if __name__ == "__main__":
    main()
