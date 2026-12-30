"""Le da movimiento a la cola en cada clip: los clips llevados no la tienen.

    blender -b --python-exit-code 1 personajes/lagarto/lagarto.blend --python rig/mover_cola.py

Cada articulación busca el lugar que tendría si la cola fuera rígida con la cadera, con un resorte: por eso se atrasa al arrancar, se
pasa al frenar y se sacude en los saltos. Encima va una onda lateral suave. No entra en el suelo ni en las piernas. No conoce los
obstáculos del parkour. En un `-loop` se simulan varias vueltas y queda la última, así el final empalma con el principio.
Escribe los giros en `Tail1`...`Tail6` y guarda el mismo archivo.
"""
import math

import bpy
from mathutils import Matrix, Quaternion, Vector

VUELTAS = 5
AMORTIGUA = 0.82                                  # parte de la velocidad que se conserva por cuadro
RIGIDEZ = (0.30, 0.22, 0.16, 0.12, 0.10, 0.09)    # de la raíz a la punta
RADIO = (0.11, 0.09, 0.07, 0.055, 0.045, 0.035)   # grosor en cada articulación: no baja del suelo ni entra en las piernas
ONDA = 0.045                                      # metros que se hamaca la punta
ATRASO = 0.75                                     # radianes de desfase entre un hueso y el siguiente
PIERNAS = [(l + a, l + b, r) for l in ("Left", "Right") for a, b, r in (("UpperLeg", "LowerLeg", 0.075), ("LowerLeg", "Foot", 0.05))]


def muestrear(rig, a):
    """Por cuadro: la cadera, la raíz y las piernas."""
    rig.animation_data.action = a
    rig.animation_data.action_slot = a.slots[0]
    f0, f1 = (int(round(x)) for x in a.frame_range)
    cuadros = []
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        pb = rig.pose.bones
        cuadros.append({"cadera": pb["Hips"].matrix.copy(), "raiz": pb["Root"].matrix.copy(),
                        "piernas": [(pb[x].head.copy(), pb[y].head.copy(), r) for x, y, r in PIERNAS]})
    return f0, cuadros


def fuera_de(p, a, b, r):
    """Saca `p` de la cápsula de `a` a `b`."""
    ab = b - a
    q = a + ab * max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    d = p - q
    return q + d.normalized() * r if 1e-6 < d.length < r else p


def simular(cuadros, reposo, cadera_reposo, ciclo, periodo):
    """Lugares de las articulaciones en cada cuadro. `reposo[0]` es la raíz de la cola."""
    largos = [(b - a).length for a, b in zip(reposo, reposo[1:])]
    n = len(cuadros) - 1 if ciclo else len(cuadros)
    avance = cuadros[-1]["raiz"] @ cuadros[0]["raiz"].inverted()      # lo que una vuelta corre y gira al cuerpo
    base = cadera_reposo.inverted()

    def meta(i, vuelta, t):
        acum = Matrix()
        for _ in range(vuelta):
            acum = avance @ acum
        M = acum @ cuadros[i]["cadera"] @ base
        lado = (M.to_3x3() @ Vector((1, 0, 0))).normalized()
        puntos = [M @ p for p in reposo]
        for k in range(1, len(puntos)):
            puntos[k] += lado * ONDA * (k / len(largos)) ** 1.5 * math.sin(2 * math.pi * t / periodo - ATRASO * k)
        return puntos, acum

    pasos = [(i, v) for v in range(VUELTAS if ciclo else 1) for i in range(n)]
    ahora, acum = meta(0, 0, 0)
    despues, _ = meta(min(1, len(cuadros) - 1), 0, 1)
    antes = [p - (q - p) for p, q in zip(ahora, despues)]      # entra con la velocidad que ya trae
    salida = []
    for t, (i, vuelta) in enumerate(pasos):
        metas, acum = meta(i, vuelta, t)
        nuevo = [metas[0]]
        for k in range(1, len(metas)):
            p = ahora[k] + (ahora[k] - antes[k]) * AMORTIGUA
            p += (metas[k] - p) * RIGIDEZ[k - 1]
            for _ in range(3):
                for a, b, r in cuadros[i]["piernas"]:
                    p = fuera_de(p, acum @ a, acum @ b, r + RADIO[k - 1] * 0.6)
                p.z = max(p.z, RADIO[k - 1])
                p = nuevo[k - 1] + (p - nuevo[k - 1]).normalized() * largos[k - 1]
            nuevo.append(p)
        antes, ahora = ahora, nuevo
        if not ciclo or vuelta == VUELTAS - 1:
            vuelve = acum.inverted()
            salida.append([vuelve @ p for p in nuevo])
    if ciclo:
        salida.append([avance @ p for p in salida[0]])
    return salida


def escribir(rig, a, f0, cuadros, lugares, nombres):
    huesos = rig.data.bones
    anterior = {n: Quaternion() for n in nombres}
    for n in nombres:
        rig.pose.bones[n].rotation_mode = "QUATERNION"
    for j, (cuadro, puntos) in enumerate(zip(cuadros, lugares)):
        padre, M_padre = "Hips", cuadro["cadera"]
        for k, n in enumerate(nombres):
            M0 = M_padre @ huesos[padre].matrix_local.inverted() @ huesos[n].matrix_local      # sin giro propio
            inicio = M0.translation
            giro = M0.to_3x3().col[1].rotation_difference(puntos[k + 1] - inicio)
            q = (M0.to_3x3().inverted() @ giro.to_matrix() @ M0.to_3x3()).to_quaternion()
            q.make_compatible(anterior[n])
            anterior[n] = q
            rig.pose.bones[n].rotation_quaternion = q
            rig.pose.bones[n].keyframe_insert("rotation_quaternion", frame=f0 + j, group=n)
            M_padre, padre = M0 @ q.to_matrix().to_4x4(), n


def main():
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE" and "Tail1" in o.data.bones)
    nombres = sorted(b.name for b in rig.data.bones if b.name.startswith("Tail"))
    reposo = [rig.data.bones[n].head_local.copy() for n in nombres] + [rig.data.bones[nombres[-1]].tail_local.copy()]
    cadera = rig.data.bones["Hips"].matrix_local.copy()
    for t in rig.animation_data.nla_tracks:
        t.mute = True
    hundida = 0.0
    for a in list(bpy.data.actions):
        ciclo = a.name.removesuffix("-r").endswith("-loop")
        f0, cuadros = muestrear(rig, a)
        n = max(1, len(cuadros) - 1)
        periodo = n if ciclo and n < 150 else (n / max(1, round(n / 150)) if ciclo else 120)
        lugares = simular(cuadros, reposo, cadera, ciclo, periodo)
        hundida = min([hundida] + [p.z - RADIO[k] for x in lugares for k, p in enumerate(x[1:])])
        escribir(rig, a, f0, cuadros, lugares, nombres)
        print("COLA", a.name, len(cuadros))
    rig.animation_data.action = None
    bpy.context.scene.frame_set(0)
    bpy.ops.wm.save_mainfile()
    print("COLA lista:", len(bpy.data.actions), "clips; hundida en el suelo", round(-hundida * 100, 1), "cm")


main()
