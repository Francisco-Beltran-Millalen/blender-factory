"""Una corrección son pocas poses que se mueven en el tiempo como un bloque: mostrarla, cambiarla y revisarla."""
import bpy
import numpy as np
from mathutils import Matrix, Quaternion

from . import agarre as A
from . import curvas as K
from . import manijas as M

SUFIJO = "-mano"
PALANCA = .3          # metros: dónde se mira el giro del pecho
MANOS = A.MANOS


def muestrear(ob, huesos, cuadros):
    """{hueso: [matriz por cuadro]} en el espacio del esqueleto, con las restricciones ya resueltas."""
    escena, antes = bpy.context.scene, bpy.context.scene.frame_current
    fuera = {h: [] for h in huesos}
    for c in cuadros:
        escena.frame_set(int(c), subframe=float(c) % 1)
        for h in huesos:
            fuera[h].append(ob.pose.bones[h].matrix.copy())
    escena.frame_set(antes)
    return fuera


def es_ciclo(clip):
    """Godot repite los clips que terminan en `-loop` (y les quita el sufijo al importar)."""
    return clip.endswith("-loop")


def nombre_libre(clip):
    base, cola = clip.removesuffix("-loop"), "-loop" if es_ciclo(clip) else ""
    i, nombre = 2, base + SUFIJO + cola
    while nombre in bpy.data.actions:
        nombre, i = f"{base}{SUFIJO}-{i}{cola}", i + 1
    return nombre


def viaja(accion):
    """Si el cuerpo avanza por el suelo: sus manijas se mueven en el mundo, y así un pie apoyado queda quieto de verdad."""
    return "avance" in accion


def otra_punta(accion, desde, hasta):
    """[(curva, valor)]: lo que le toca a cada curva en `hasta`, una punta de un ciclo, para que siga de lo que hay en `desde`, la otra.

    Lo que cuelga del cuerpo se repite igual. Lo que está en el mundo va corrido todo el camino (`avance`) y, si el ciclo dobla, también girado (`vuelta`).
    """
    sentido, fuera, porhueso = 1 if hasta > desde else -1, [], {}
    corre, gira = dict(accion.get("avance", {})), dict(accion.get("vuelta", {}))
    for fc in K.curvas(accion):
        porhueso.setdefault(fc.data_path.split('"')[1], []).append(fc)
    for hueso, curvas in porhueso.items():
        v = np.array([0, 0, 0, 1.0, 0, 0, 0])
        ejes = [fc.array_index + (0 if fc.data_path.endswith("location") else 3) for fc in curvas]
        v[ejes] = [fc.evaluate(desde) for fc in curvas]
        if hueso in gira:
            m = Matrix(np.array(gira[hueso]).reshape(4, 4).tolist())
            v = K.numeros([(m if sentido > 0 else m.inverted()) @ Matrix(K.matrices(v[None])[0].tolist())])[0]
            hay = np.array([0, 0, 0, 1.0, 0, 0, 0])
            hay[ejes] = [fc.evaluate(hasta) for fc in curvas]
            if v[3:] @ hay[3:] < 0:
                v[3:] *= -1
        elif hueso in corre:
            v[:3] += np.array(corre[hueso]) * sentido
        fuera += [(fc, v[e]) for fc, e in zip(curvas, ejes)]
    return fuera


def cerrar(accion, desde, hasta):
    """En un ciclo, la primera pose y la última son la misma: copia una en la otra."""
    for fc, v in otra_punta(accion, desde, hasta):
        K.poner(fc, hasta, v, viaja(accion))


def abierto(accion):
    """Si es un ciclo cuyo final ya no llega al principio: daría un salto en cada vuelta."""
    fin = K.largo(accion)
    return es_ciclo(accion.name) and any(abs(v - fc.evaluate(fin)) > .002 for fc, v in otra_punta(accion, 0, fin) if fc.data_path.split('"')[1] in M.VISIBLES)


def rumbos(accion, n):
    """Cuánto lleva girado el camino de un ciclo en cada cuadro, en radianes."""
    return np.linspace(0, accion.get("dobla", 0.0), n)


def fases(accion):
    """{fase: (desde, hasta)}. Cada fase es un clip aparte en el juego; aquí se ven sobre la misma curva para que la unión no se rompa."""
    fin = K.largo(accion)
    papel = {p.papel: p.cuadro for p in accion.golpe_poses} if len(accion.golpe_poses) else {}
    a, b = papel.get("CORTE"), papel.get("FIN")
    todo = {"GOLPE": (0, fin)}
    return todo | {"TELEGRAPH": (0, a), "STRIKE": (a, b), "RECOVERY": (b, fin)} if a and b and a < b < fin else todo


def acotar(accion):
    """La línea de tiempo muestra sólo la fase elegida."""
    escena = bpy.context.scene
    desde, hasta = fases(accion).get(escena.golpes.fase, (0, K.largo(accion)))
    escena.frame_start, escena.frame_end = desde, hasta
    if not desde <= escena.frame_current <= hasta:
        escena.frame_set(min(max(escena.frame_current, desde), hasta))


def mostrar(ob, accion):
    """Pone un clip en pantalla: una corrección con sus manijas, o un original como viene del juego."""
    es_mia = len(accion.golpe_poses) > 0
    M.activar(ob, es_mia)
    for pb in ob.pose.bones:
        pb.matrix_basis = Matrix()
    K.asignar(ob, accion)
    escena = bpy.context.scene
    escena.frame_set(min(escena.frame_current, K.largo(accion)))
    acotar(accion)


def mover(accion, indice, cuadro, arrastra):
    """Cambia el momento de una pose. `arrastra`: las siguientes se corren lo mismo."""
    lista = accion.golpe_poses
    viejo = lista[indice].cuadro
    if indice == 0:
        return viejo
    cuadro = max(cuadro, lista[indice - 1].cuadro + 1)
    if not arrastra and indice + 1 < len(lista):
        cuadro = min(cuadro, lista[indice + 1].cuadro - 1)
    corre = cuadro - viejo
    claves = {round(k.co.x) for fc in K.curvas(accion) for k in fc.keyframe_points} | {p.cuadro for p in lista}
    cambios = {c: c + corre for c in claves if c >= viejo} if arrastra else {viejo: cuadro}
    K.correr(accion, cambios)
    for p in lista:
        p.cuadro = cambios.get(p.cuadro, p.cuadro)
    return cuadro


def agregar(ob, accion, cuadro):
    """Una pose nueva con lo que se ve en `cuadro`."""
    valores = [(fc, fc.evaluate(cuadro)) for fc in K.curvas(accion)]
    for nombre in M.VISIBLES:                    # lo que se movió a mano y todavía no tiene clave
        pb = ob.pose.bones[nombre]
        for fc, _ in [v for v in valores if v[0].data_path.startswith(f'pose.bones["{nombre}"].')]:
            campo = pb.location if fc.data_path.endswith("location") else pb.rotation_quaternion
            valores[[v[0] for v in valores].index(fc)] = (fc, campo[fc.array_index])
    for fc, v in valores:
        K.poner(fc, cuadro, v, viaja(accion))
    if all(p.cuadro != cuadro for p in accion.golpe_poses):
        p = accion.golpe_poses.add()
        p.name, p.cuadro = "Pose nueva", cuadro
        ordenar(accion)
    if es_ciclo(accion.name) and cuadro in (0, K.largo(accion)):
        cerrar(accion, cuadro, K.largo(accion) if cuadro == 0 else 0)


def empujar(ob, accion, cuadro, giro, paso, sentido=1):
    """Mueve o gira un poco las manijas elegidas y lo guarda. `giro`, `paso`: en los ejes del esqueleto. Devuelve lo que no pudo."""
    no = []
    for nombre in [m for m in M.VISIBLES if ob.pose.bones[m].select]:
        pb = ob.pose.bones[nombre]
        if (giro is not None and nombre in M.SOLO_MUEVEN) or (giro is None and nombre in M.SOLO_GIRAN):
            no.append(nombre)
            continue
        base = pb.matrix.to_quaternion() @ pb.matrix_basis.to_quaternion().inverted()
        if nombre == "espada-filo":
            pb.rotation_quaternion = Quaternion((0, 1, 0), sentido * giro.angle) @ pb.rotation_quaternion
            continue
        if giro is None:
            pb.location += base.inverted() @ paso
            continue
        q = base.inverted() @ giro @ pb.matrix.to_quaternion()
        pb.rotation_quaternion = -q if q.dot(pb.rotation_quaternion) < 0 else q
    agregar(ob, accion, cuadro)
    bpy.context.scene.frame_set(cuadro)
    return no


def asentar(ob, accion, cuadro):
    """Pasa a la manija Espada lo que se retocó con Punta, Puño y Filo en `cuadro`, para que vuelva a girar en el puño. La pose no cambia."""
    toques = [ob.pose.bones[m] for m in M.DE_LA_ESPADA]
    if max(max(pb.location.length, pb.matrix_basis.to_quaternion().angle * PALANCA) for pb in toques) < .005:
        return
    pb = ob.pose.bones["espada"]
    propia = pb.matrix_basis @ pb.matrix.inverted() @ ob.pose.bones["espada-filo"].matrix
    q = propia.to_quaternion()
    pb.location, pb.rotation_quaternion = propia.to_translation(), -q if q.dot(pb.rotation_quaternion) < 0 else q
    for t in toques:
        t.matrix_basis.identity()
        t.location, t.rotation_quaternion = (0, 0, 0), (1, 0, 0, 0)
    agregar(ob, accion, cuadro)
    bpy.context.scene.frame_set(cuadro)


def sueltos(accion):
    """Cuadros con claves que no son de ninguna pose: alguien movió una manija entre dos poses."""
    en_lista = {p.cuadro for p in accion.golpe_poses}
    nombres = tuple(f'pose.bones["{m}"]' for m in M.VISIBLES)
    return sorted({round(k.co.x) for fc in K.curvas(accion) if fc.data_path.startswith(nombres) for k in fc.keyframe_points} - en_lista)


def copia_limpia(accion):
    """Una copia en que sólo quedan las poses de la lista, unidas con K.curvas suaves."""
    nueva = accion.copy()
    nueva.name, nueva.use_fake_user = nombre_libre(accion["origen"]), True
    en_lista = {p.cuadro for p in nueva.golpe_poses}
    for fc in K.curvas(nueva):
        for i in reversed([i for i, k in enumerate(fc.keyframe_points) if round(k.co.x) not in en_lista]):
            fc.keyframe_points.remove(fc.keyframe_points[i], fast=True)
        for k in fc.keyframe_points if not viaja(nueva) else ():
            k.interpolation, k.handle_left_type, k.handle_right_type = "BEZIER", "AUTO_CLAMPED", "AUTO_CLAMPED"
        fc.update()
    return nueva


def fijar(accion, cuadro):
    """Una clave de todo en `cuadro`, sin que la animación cambie en ninguna parte."""
    for fc in K.curvas(accion):
        claves = fc.keyframe_points
        i = next(i for i, k in enumerate(claves) if round(k.co.x) >= cuadro)
        K.soltar(claves[i])
        if round(claves[i].co.x) != cuadro:
            K.intercalar(fc, cuadro)
    if all(p.cuadro != cuadro for p in accion.golpe_poses):
        p = accion.golpe_poses.add()
        p.name, p.cuadro = "Pose nueva", cuadro
        ordenar(accion)


def impide(accion, desde, hasta):
    """El nombre de la pose que no se puede borrar entre `desde` y `hasta` (sin incluirlo), o nada: el juego necesita saber cuándo se corta."""
    return next((p.name for p in accion.golpe_poses if p.papel != "NADA" and desde <= p.cuadro < hasta), None)


def borrar(accion, desde, hasta):
    """Quita los cuadros desde `desde` hasta antes de `hasta` y adelanta lo que sigue.

    Al principio o al final, lo que queda no cambia. En el medio, el movimiento pasa seguido de la pose anterior a la siguiente.
    """
    fin = K.largo(accion)
    en_el_medio = desde > 0 and hasta <= fin
    if not en_el_medio:
        fijar(accion, hasta if hasta <= fin else desde - 1)
    for fc in K.curvas(accion):
        for k in [k for k in fc.keyframe_points if k.co.x < desde][-1:]:
            if not en_el_medio:
                K.soltar(k)
        for i in reversed([i for i, k in enumerate(fc.keyframe_points) if desde <= round(k.co.x) < hasta]):
            fc.keyframe_points.remove(fc.keyframe_points[i], fast=True)
        fc.update()
    lista = accion.golpe_poses
    for i in reversed(range(len(lista))):
        if desde <= lista[i].cuadro < hasta:
            lista.remove(i)
    claves = {round(k.co.x) for fc in K.curvas(accion) for k in fc.keyframe_points}
    cambios = {c: c - (hasta - desde) for c in claves if c >= hasta}
    K.correr(accion, cambios)
    for p in lista:
        p.cuadro = cambios.get(p.cuadro, p.cuadro)


def volver_al_puno(ob, accion, cuadro, mano="muneca-izq"):
    """La mano vuelve a empuñar la espada, con los dedos cerrados sobre el mango. Devuelve (metros que se movió, grados que giró)."""
    corrio = A.empunar(ob, mano)
    nuevos = {h: ob.pose.bones[h].rotation_quaternion.copy() for h in A.dedos_de(ob, mano)}
    for h, q in nuevos.items():
        K.constante(accion, h, q)                  # los dedos no se animan: el agarre es uno en todo el clip
    agregar(ob, accion, cuadro)
    bpy.context.scene.frame_set(cuadro)
    return corrio


def ordenar(accion):
    lista = accion.golpe_poses
    for i in range(len(lista)):
        menor = min(range(i, len(lista)), key=lambda j: lista[j].cuadro)
        lista.move(menor, i)


def quitar(accion, indice):
    cuadro = accion.golpe_poses[indice].cuadro
    for fc in K.curvas(accion):
        for k in [k for k in fc.keyframe_points if round(k.co.x) == cuadro]:
            fc.keyframe_points.remove(k)
        fc.update()
    accion.golpe_poses.remove(indice)


def sueltas(ob, manija, titulo, n):
    """Avisa el peor cuadro en que la mano no rodea el mango. Se mide contra la espada: que la mano siga a su manija no basta."""
    escena, antes, peor = bpy.context.scene, bpy.context.scene.frame_current, (0, 0, 0, 0)
    for c in range(0, n, 3):
        escena.frame_set(c)
        lejos, cruzada, _ = A.medir(ob, manija)
        peor = max(peor, (max(lejos / A.FUERA, cruzada / A.CRUZADA), c, lejos, cruzada))
    escena.frame_set(antes)
    return [(peor[1], f"{titulo} no agarra el mango: a {peor[2] * 100:.0f} cm, cruzada {peor[3]:.0f}°")] if peor[0] > 1 else []


def revisar(ob, accion):
    """Lo que se ve mal sin mirar cuadro a cuadro: (gravedad, texto)."""
    n = K.largo(accion) + 1
    G = muestrear(ob, ["RightHand", M.AGARRE_DER, "LeftHand", M.AGARRE, "LeftFoot", "pie-izq", "RightFoot", "pie-der", "LeftToes", "RightToes"], range(n))
    lejos = lambda a, b: np.array([(x.translation - y.translation).length for x, y in zip(G[a], G[b])])
    fuera, meta_ = [], "la espada" if M.con_arma(ob) else "su manija"
    for hueso, meta, titulo in (("RightHand", M.AGARRE_DER, f"La mano derecha no llega a {meta_}"), ("LeftHand", M.AGARRE, f"La mano izquierda no llega a {meta_}"),
                                ("LeftFoot", "pie-izq", "La pierna izquierda no llega al pie"), ("RightFoot", "pie-der", "La pierna derecha no llega al pie")):
        d = lejos(hueso, meta)
        if d.max() > .015:
            fuera.append((int(d.argmax()), f"{titulo}: faltan {d.max() * 100:.0f} cm"))
    for manija, titulo in (("palma-der", "La mano derecha"), ("muneca-izq", "La mano izquierda")) if M.con_arma(ob) else ():
        fuera += sueltas(ob, manija, titulo, n)
    for lado, titulo in (("Left", "izquierdo"), ("Right", "derecho")):
        alto = np.array([m.translation.z for m in G[lado + "Toes"]]) - ob.data.bones[lado + "Toes"].head_local.z
        if alto.min() < -.03:
            fuera.append((int(alto.argmin()), f"El pie {titulo} se hunde {-alto.min() * 100:.0f} cm"))
    return sorted(fuera)
