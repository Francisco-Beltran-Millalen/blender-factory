"""Lo que le falta a los clips aprobados para jugarse golpe por golpe: la vuelta a la guardia de los golpes que no cierran su
serie y los enlaces entre series. Resuelve una ficha y la deja en `espada/work/juego/<pieza>.glb`.

    blender -b personajes/humano/humano.blend --python-exit-code 1 --python espada/juego.py -- <pieza>
    piezas: ver PIEZAS. Después: python3 espada/empaquetar.py

Las fichas nuevas empiezan en la pose final de un tajo, con la cadera en 0 y el reloj en 0.
"""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from ascendentes import CUERPO, DERECHA, IZQUIERDA, rueda  # noqa: E402
from combo import C, E, main  # noqa: E402
from estocadas import ESTOCADAS  # noqa: E402
from guardia import ESPADA, cuerpo, pies  # noqa: E402
from tajos import TAJOS  # noqa: E402
from vaiven import pisada, vaiven  # noqa: E402

LISTO = (-28, 4, 0), (-32, 6, 0)
PIES = {"Left": ((.13, .28), -5), "Right": ((-.15, -.30), -50)}


def volver(ficha, corta, y, delante, base=0, lado=0):
    """La ficha hasta `corta` y de ahí a la guardia, con la cadera en `y`. `delante`: el pie que quedó adelante.
    Si es el derecho, termina en la guardia derecha: el paso del golpe no se deshace.
    `lado`: dónde quedó cargada la espada (1 izquierda, -1 derecha, 0 al frente). `base`: vueltas que ya dio el rumbo de la hoja."""
    f = dict(ficha)
    abre = "abre" in ficha["espada"][0]
    k = lambda **x: x if abre else {}
    f["cuerpo"] = [c for c in ficha["cuerpo"] if c["t"] <= corta + 1e-6]
    f["espada"] = [e for e in ficha["espada"] if e["t"] <= corta + 1e-6]
    f["pasos"] = [p for p in ficha["pasos"] if p[2] <= corta + .06]
    f["cortes"] = [c for c in ficha["cortes"] if c[1] <= corta]
    f["marcas"] = {n: t for n, t in ficha["marcas"].items() if t <= corta}
    t = corta
    x = f["cuerpo"][-1]["cadera"][0]              # vuelve a la guardia donde lo dejó el golpe, no a la línea de salida
    if delante == "Right":
        return volver_a_la_derecha(f, t, x, y, base, lado, abre)
    media = (-10 + 40 * lado, 5, 0), (-12 + 66 * lado, 6, 0)
    f["cuerpo"] += [C(t + .32, (x, y, .74), *media), C(t + .66, (x, y, .80), *LISTO), C(t + .82, (x, y, .80), *LISTO)]
    if lado:
        f["espada"].append(E(t + .32, (62 * lado, -20, .46), (base + 88 * lado, 46), **k(abre=(54, 50))))
    guardia = f["espada"][0] if ficha is TAJOS else E(0, (-16, -36, .50), (0, 46), abre=(42, 42))
    for dt in (.66, .82):
        f["espada"].append(dict(guardia, t=t + dt, hoja=(base + guardia["hoja"][0], guardia["hoja"][1])))
    izq, der = ("Left", (x + .13, y + .28), -5), ("Right", (x - .15, y - .30), -50)
    primero, segundo = (izq, der) if delante == "Right" else (der, izq)
    f["pasos"] = f["pasos"] + [(primero[0], t + .10, t + .38, *primero[1:], .08), (segundo[0], t + .36, t + .60, *segundo[1:], .05)]
    f["dura"] = round((t + .82) * 60) / 60
    return f


def volver_a_la_derecha(f, t, x, y, base, lado, abre):
    """El pie derecho se queda donde pisó; el cuerpo se acomoda sobre él y el izquierdo se acerca con la punta hacia fuera."""
    k = lambda a: dict(abre=a) if abre else {}
    pisa = [p for p in f["pasos"] if p[0] == "Right"][-1]
    y = min(y + .18, max(y, pisa[3][1] - .28))
    gc, gp = cuerpo("right")
    fin, (puno, hoja, a) = pies("right"), ESPADA["right"]
    f["cuerpo"] += [C(t + .30, (x, y, .745), (34, 5, 0), (26 + 22 * lado, 7, 0)), C(t + .60, (x, y, .80), gc, gp), C(t + .82, (x, y, .80), gc, gp)]
    if lado:
        f["espada"].append(E(t + .30, (54, -24, .46), (base + 58, 50), **k((54, 50))))
    f["espada"] += [E(t + dt, puno, (base + hoja[0], hoja[1]), **k(a)) for dt in (.60, .82)]
    en = lambda l: ((fin[l][0][0] + x, fin[l][0][1] + y), fin[l][1])
    f["pasos"] = f["pasos"] + [("Left", t + .08, t + .38, *en("Left"), .07), ("Right", t + .36, t + .56, *en("Right"), .03)]
    f["dura"] = round((t + .82) * 60) / 60
    return f


def desde(ficha, t, pies):
    """El cuerpo y la espada de `ficha` en `t`, como primera clave de otra ficha. De `pies` vale el giro y lo que avanzó cada uno; el lado sale
    de la pisada, que depende del vaivén."""
    c = next(c for c in ficha["cuerpo"] if abs(c["t"] - t) < 1e-6)
    e = next(e for e in ficha["espada"] if abs(e["t"] - t) < 1e-6)
    pies = {l: ((pisada(ficha, l, t)[0] - c["cadera"][0], lugar[1]), gira) for l, (lugar, gira) in pies.items()}
    return dict(cuerpo=dict(c, t=0, cadera=(0, 0, c["cadera"][2])), espada=dict(e, t=0, abre=(66, 60)), pies=pies)


TRAS_TAJO = desde(TAJOS, .70, {"Right": ((-.18, .38), 8), "Left": ((.20, -.60), 55)})
TRAS_REVES = desde(TAJOS, 1.42, {"Left": ((.20, .34), -8), "Right": ((-.20, -.64), -58)})


def estocadas():
    """Del revés, que termina cargado a la derecha, a la estocada: la hoja gira al frente sin pasar por la guardia."""
    f, d = TRAS_REVES, -.06
    pasos = [(l, a + d, b + d, *r) for l, a, b, *r in ESTOCADAS["pasos"]]
    return dict(ESTOCADAS, nombre="longsword-link-thrusts", pies=f["pies"], pasos=pasos, dura=round((ESTOCADAS["dura"] + d) * 60) / 60,
                cuerpo=[f["cuerpo"]] + [dict(c, t=c["t"] + d) for c in ESTOCADAS["cuerpo"] if c["t"] > .4],
                espada=[f["espada"], E(.18, (-86, -28, .45), (-62, -14), firme=2, abre=(72, 62))]
                + [dict(e, t=e["t"] + d) for e in ESTOCADAS["espada"] if e["t"] > .4],
                cortes=[(a + d, b + d) for a, b in ESTOCADAS["cortes"]], marcas={n: t + d for n, t in ESTOCADAS["marcas"].items()})


def ascendente(inicio, lado):
    """Un tajo hacia arriba que sale del final de otro golpe. `lado` 1: sube desde la derecha."""
    t, s, viaje = .42, lado, .70
    cuerpo, espada = [inicio["cuerpo"]], [inicio["espada"]]
    for dt, u, z, gc, gp, inc, lad in CUERPO[:-1]:
        cuerpo.append(C(t + dt, (0, viaje * u, z), (s * gc, inc * .4, s * lad * .4), (s * gp, inc, s * lad)))
    for dt, p, h, firme, abre in (DERECHA if s > 0 else IZQUIERDA)[:-1]:
        espada.append(E(t + dt, p, h, firme=firme, abre=abre))
    da, llega, otro, queda = ("Right", (-.18, .98), "Left", (.19, .24)) if s > 0 else ("Left", (.19, 1.02), "Right", (-.19, .30))
    pasos = [(da, t - .23, t - .01, llega, s * 8, .17), (otro, t - .10, t + .10, queda, s * 52, .0)]
    f = dict(nombre="longsword-link-up", suelta=.2, cortes=[(t - .09, t)], marcas={"golpe": t}, cuerpo=cuerpo, espada=espada, pasos=pasos,
             pies=inicio["pies"])
    f = vaiven(f, [(t - .27, t, -.28 * s, da)])
    return volver(f, t + .23, viaje, da, lado=s)


RUEDA = rueda()
PIEZAS = {
    "tajos": lambda: TAJOS,
    "rueda": lambda: RUEDA,
    "estocadas-serie": lambda: ESTOCADAS,
    "tajo": lambda: volver(TAJOS, .82, .86, "Right", lado=1),
    "estocadas": estocadas,
    "estocada": lambda: volver(ESTOCADAS, .74, .57, "Left"),
    "enlace": lambda: volver(ESTOCADAS, 1.43, 1.30, "Right", base=360, lado=1),
    "sube1": lambda: volver(RUEDA, .83, .72, "Right", lado=1),
    "sube2": lambda: volver(RUEDA, 1.61, 1.40, "Left", lado=-1),
    "sube3": lambda: volver(RUEDA, 2.39, .50, "Right", lado=1),
    "tajo-sube": lambda: ascendente(TRAS_TAJO, -1),
    "reves-sube": lambda: ascendente(TRAS_REVES, 1),
}

if __name__ == "__main__":
    pieza = sys.argv[-1]
    carpeta = os.path.join(AQUI, "work", "juego")
    os.makedirs(carpeta, exist_ok=True)
    sys.argv[-1] = os.path.join(carpeta, pieza + ".blend")
    main(PIEZAS[pieza]())
    import bpy
    rig = bpy.data.objects["HumanRig"]
    accion = rig.animation_data.action
    pista = rig.animation_data.nla_tracks.new()
    pista.name = pieza
    pista.strips.new(pieza, 0, accion).action_slot = accion.slots[0]
    rig.animation_data.action = None
    for o in bpy.data.objects:
        o.select_set(o is rig or o.name in ("Skin", "sword-2h"))
    bpy.ops.export_scene.gltf(filepath=os.path.join(carpeta, pieza + ".glb"), export_format="GLB", use_selection=True, export_animations=True,
                              export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=False,
                              export_def_bones=False)
