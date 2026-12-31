"""Las curvas de una acción: leerlas, escribirlas y partirlas. No sabe de poses ni de manijas."""
import numpy as np
from bpy_extras import anim_utils


def asignar(ob, accion):
    datos = ob.animation_data or ob.animation_data_create()
    datos.action = accion
    if accion and accion.slots:
        datos.action_slot = accion.slots[0]


def curvas(accion):
    bolsa = anim_utils.action_get_channelbag_for_slot(accion, accion.slots[0]) if accion.slots else None
    return bolsa.fcurves if bolsa else []


def largo(accion):
    return max(1, round(accion.frame_range[1]))


def numeros(basis):
    """Lugar y giro por cuadro, con el cuaternión sin cambios de signo."""
    t, q = np.array([m.to_translation() for m in basis]), np.array([m.to_quaternion() for m in basis])
    for k in range(1, len(q)):
        if q[k] @ q[k - 1] < 0:
            q[k] = -q[k]
    return np.concatenate([t, q], 1)


def matrices(v):
    q = v[:, 3:] / np.linalg.norm(v[:, 3:], axis=1)[:, None]
    w, x, y, z = q.T
    m = np.zeros((len(v), 4, 4))
    m[:, :3, :3] = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z),
                             2 * (y * z - x * w), 2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)
    m[:, :3, 3], m[:, 3, 3] = v[:, :3], 1
    return m


def escribir(accion, ranura, densas, cuadros):
    bolsa = anim_utils.action_ensure_channelbag_for_slot(accion, ranura)
    for fc in list(bolsa.fcurves):
        bolsa.fcurves.remove(fc)
    for hueso, v in densas.items():
        clavar(bolsa, hueso, v, cuadros)


def clavar(bolsa, hueso, v, cuadros):
    for i in range(7):
        ruta = f'pose.bones["{hueso}"].' + ("location" if i < 3 else "rotation_quaternion")
        fc = bolsa.fcurves.new(ruta, index=i if i < 3 else i - 3, group_name=hueso)
        fc.keyframe_points.add(len(cuadros))
        fc.keyframe_points.foreach_set("co", [x for c in cuadros for x in (float(c), float(v[c][i]))])
        for k in fc.keyframe_points:
            k.interpolation, k.handle_left_type, k.handle_right_type = "BEZIER", "AUTO_CLAMPED", "AUTO_CLAMPED"
        fc.update()


def constante(accion, hueso, q):
    """El hueso queda con este giro en todo el clip."""
    for fc in [fc for fc in curvas(accion) if fc.data_path == f'pose.bones["{hueso}"].rotation_quaternion']:
        for k in fc.keyframe_points:
            k.co.y = q[fc.array_index]
        fc.update()


def calcar(bolsa, de, a):
    """Las mismas curvas, clave por clave, en otro hueso."""
    for fc in [fc for fc in bolsa.fcurves if fc.data_path.startswith(f'pose.bones["{de}"].')]:
        nueva = bolsa.fcurves.new(fc.data_path.replace(f'"{de}"', f'"{a}"'), index=fc.array_index, group_name=a)
        nueva.keyframe_points.add(len(fc.keyframe_points))
        for k, n in zip(fc.keyframe_points, nueva.keyframe_points):
            n.co, n.interpolation, n.handle_left_type, n.handle_right_type = k.co, k.interpolation, k.handle_left_type, k.handle_right_type
            n.handle_left, n.handle_right = k.handle_left, k.handle_right
        nueva.update()


def correr(accion, cambios):
    """Lleva cada clave de su cuadro viejo al nuevo. `cambios`: {viejo: nuevo}."""
    for fc in curvas(accion):
        for k in fc.keyframe_points:
            nuevo = cambios.get(round(k.co.x))
            if nuevo is not None:
                k.co_ui.x = nuevo
        fc.keyframe_points.sort()
        fc.keyframe_points.handles_recalc()
        fc.update()


def partir(p, x):
    """Los puntos de la curva `p` (clave, asa, asa, clave) partida en `x`: la forma no cambia."""
    a, b = 0.0, 1.0
    for _ in range(50):
        t = (a + b) / 2
        u = [p[i].lerp(p[i + 1], t) for i in range(3)]
        v = [u[i].lerp(u[i + 1], t) for i in range(2)]
        medio = v[0].lerp(v[1], t)
        a, b = (t, b) if medio.x < x else (a, t)
    return u[0], v[0], medio, v[1], u[2]


def soltar(k):
    k.handle_left_type = k.handle_right_type = "FREE"
