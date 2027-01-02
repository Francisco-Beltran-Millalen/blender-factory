"""Revisa los clips de un GLB contra la ontología del cuerpo (`cuerpo.toml`): qué articulación pasa su rango, en qué
cuadro y por cuánto, qué hueso salta de lado y en qué orden llegan los eslabones de un golpe. No usa Blender: lee el
mismo archivo que reproduce el juego.

    python3 generador/revisar_cuerpo.py personajes/goblin/export/goblin.glb [patrones] [--ual] [--json salida] [--todo]
    python3 generador/revisar_cuerpo.py <glb> [patrones] --suavidad [--peores 25]     # golpes y tirones (`suavidad.py`)

`patrones`: nombres de clip con comodines (`1h-*`). `--ual`: huesos de la Universal Animation Library, para calibrar:
lo que hizo un animador tiene que pasar. `--todo` escribe también los rangos usados de cada clip.

El esqueleto en reposo tiene que estar de pie mirando a +Z (glTF), con los pulgares al frente. Hacia dónde apunta el
bíceps se ve en la pose: es hacia donde se dobla el antebrazo.
"""
import argparse
import fnmatch
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cuerpo as C  # noqa: E402

FPS = 60
TIPOS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
ANCHOS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
ARRIBA, ABAJO, FRENTE = np.array([0.0, 1.0, 0.0]), np.array([0.0, -1.0, 0.0]), np.array([0.0, 0.0, 1.0])
COSTADO = {"Left": np.array([1.0, 0.0, 0.0]), "Right": np.array([-1.0, 0.0, 0.0])}
SIGNO = {"Left": -1.0, "Right": 1.0}

UAL = {"Hips": "pelvis", "Spine": "spine_01", "Chest": "spine_03", "Neck": "neck_01", "Head": "Head"}
for _lado, _l in (("Left", "l"), ("Right", "r")):
    UAL.update({_lado + "Shoulder": "clavicle_" + _l, _lado + "UpperArm": "upperarm_" + _l,
                _lado + "LowerArm": "lowerarm_" + _l, _lado + "Hand": "hand_" + _l, _lado + "UpperLeg": "thigh_" + _l,
                _lado + "LowerLeg": "calf_" + _l, _lado + "Foot": "foot_" + _l, _lado + "Toes": "ball_" + _l})


def unidad(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def punto(a, b):
    return np.sum(a * b, axis=-1)


def llevar(m, v):
    """`v` girado por cada matriz de `m`."""
    return np.einsum("...ij,...j->...i", m, v)


def traer(m, v):
    """`v` en los ejes de cada matriz de `m`."""
    return np.einsum("...ji,...j->...i", m, v)


def matriz(q):
    x, y, z, w = np.moveaxis(q, -1, 0)
    return np.moveaxis(np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                                 [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                 [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]), (0, 1), (-2, -1))


def girar_por_el_camino_corto(desde, hacia, v):
    """`v` llevado por el giro más corto que pasa de `desde` a `hacia`."""
    eje = np.cross(desde, hacia)
    c = punto(desde, hacia)[..., None]
    return v * c + np.cross(eje, v) + eje * punto(eje, v)[..., None] / np.maximum(1.0 + c, 1e-6)


def angulo_sobre(eje, desde, hacia):
    """Grados con signo de `desde` a `hacia` alrededor de `eje`."""
    return np.degrees(np.arctan2(punto(np.cross(desde, hacia), eje), punto(desde, hacia)
                                 - punto(desde, eje) * punto(hacia, eje)))


def arcoseno(x):
    return np.degrees(np.arcsin(np.clip(x, -1.0, 1.0)))


def entre(a, b):
    """Grados entre dos direcciones."""
    return np.degrees(np.arccos(np.clip(punto(a, b), -1.0, 1.0)))


class Glb:
    def __init__(self, ruta, nombres=None):
        with open(ruta, "rb") as fh:
            crudo = fh.read()
        largo = struct.unpack("<I", crudo[12:16])[0]
        self.j = json.loads(crudo[20:20 + largo])
        self.datos = crudo[28 + largo:]
        nodos = self.j["nodes"]
        self.padre = {h: i for i, n in enumerate(nodos) for h in n.get("children", [])}
        por_nombre = {n.get("name"): i for i, n in enumerate(nodos)}
        huesos = nombres or {h: h for h in C.HUESOS}
        faltan = [n for n in huesos.values() if n not in por_nombre]
        if faltan:
            sys.exit("Al esqueleto le faltan huesos: " + ", ".join(faltan))
        self.nodo = {h: por_nombre[n] for h, n in huesos.items()}
        piel = self.j["skins"][0]
        inversas = self.leer(piel["inverseBindMatrices"]).reshape(-1, 4, 4).transpose(0, 2, 1)
        reposo = {n: np.linalg.inv(m) for n, m in zip(piel["joints"], inversas)}
        self.reposo = {h: reposo[i] for h, i in self.nodo.items()}
        self.clips = {a["name"]: a for a in self.j.get("animations", [])}

    def leer(self, i):
        a = self.j["accessors"][i]
        vista = self.j["bufferViews"][a["bufferView"]]
        tipo, ancho = np.dtype(TIPOS[a["componentType"]]), ANCHOS[a["type"]]
        desde = vista.get("byteOffset", 0) + a.get("byteOffset", 0)
        paso = vista.get("byteStride", tipo.itemsize * ancho)
        return np.ndarray((a["count"], ancho), tipo, self.datos, desde, (paso, tipo.itemsize)).astype(float)

    def pose(self, clip):
        """{hueso: (giros, lugares)} en el mundo, cuadro a cuadro."""
        canales = {}
        a = self.clips[clip]
        for canal in a["channels"]:
            m = a["samplers"][canal["sampler"]]
            v = self.leer(m["output"])
            if m.get("interpolation") == "CUBICSPLINE":
                v = v[1::3]
            canales[canal["target"]["node"], canal["target"]["path"]] = (self.leer(m["input"])[:, 0], v,
                                                                         m.get("interpolation") == "STEP")
        fin = max(t[-1] for t, _, _ in canales.values())
        cuando = np.arange(int(round(fin * FPS)) + 1) / FPS

        def valor(nodo, camino, quieto):
            if (nodo, camino) not in canales:
                return np.tile(np.array(self.j["nodes"][nodo].get(camino, quieto), float), (len(cuando), 1))
            t, v, escalon = canales[nodo, camino]
            k = np.clip(np.searchsorted(t, cuando + 1e-6, side="right") - 1, 0, max(len(t) - 2, 0))
            sig = np.minimum(k + 1, len(t) - 1)
            u = np.clip((cuando - t[k]) / np.maximum(t[sig] - t[k], 1e-9), 0.0, 1.0)[:, None]
            if escalon:
                u = np.floor(u)
            b = v[sig]
            if camino == "rotation":
                b = np.where(punto(v[k], b)[:, None] < 0.0, -b, b)
            r = v[k] * (1.0 - u) + b * u
            return unidad(r) if camino == "rotation" else r

        hecho = {}

        def mundo(nodo):
            if nodo not in hecho:
                giro = matriz(valor(nodo, "rotation", (0.0, 0.0, 0.0, 1.0)))
                lugar = valor(nodo, "translation", (0.0, 0.0, 0.0))
                escala = valor(nodo, "scale", (1.0, 1.0, 1.0))
                if nodo in self.padre:
                    g, p, e = mundo(self.padre[nodo])
                    giro, lugar, escala = g @ giro, p + llevar(g, e * lugar), e * escala
                hecho[nodo] = (giro, lugar, escala)
            return hecho[nodo]

        return {h: mundo(i)[:2] for h, i in self.nodo.items()}


class Cuerpo:
    """Los ejes anatómicos del esqueleto en reposo y los ángulos de cada pose medidos con ellos."""

    def __init__(self, glb):
        self.glb = glb
        self.lugar = {h: m[:3, 3] for h, m in glb.reposo.items()}
        self.giro = {h: np.linalg.qr(m[:3, :3])[0] * np.sign(np.diag(np.linalg.qr(m[:3, :3])[1]))
                     for h, m in glb.reposo.items()}

    def largo(self, a, b):
        return unidad(self.lugar[b] - self.lugar[a])

    def medir(self, pose):
        """{(articulación, movimiento, lado): grados por cuadro}."""
        D = {h: g @ self.giro[h].T for h, (g, _) in pose.items()}
        P = {h: p for h, (_, p) in pose.items()}
        salida = {}
        self.tronco(D, salida)
        for lado in ("Left", "Right"):
            self.brazo(D, P, lado, salida)
            self.pierna(D, P, lado, salida)
        return salida

    @staticmethod
    def bisagra(largo, siguiente):
        """Cuánto dobla una bisagra y hacia dónde, vistos en la pose y no en el giro del hueso: los rigs de los
        animadores reparten la torsión a su manera, y fiarse del hueso daba hombros imposibles en clips buenos."""
        dobla = siguiente - largo * punto(siguiente, largo)[:, None]
        return entre(largo, siguiente), unidad(dobla)

    def tronco(self, D, salida):
        for nombre, padre, hijo in (("columna", "Hips", "Chest"), ("cuello", "Chest", "Head")):
            relativo = np.swapaxes(D[padre], -1, -2) @ D[hijo]
            alto = llevar(relativo, ARRIBA)
            frente = girar_por_el_camino_corto(alto, np.broadcast_to(ARRIBA, alto.shape), llevar(relativo, FRENTE))
            salida[nombre, "flexion", ""] = np.degrees(np.arctan2(alto[:, 2], alto[:, 1]))
            salida[nombre, "lado", ""] = arcoseno(alto[:, 0])
            salida[nombre, "giro", ""] = np.degrees(np.arctan2(frente[:, 0], frente[:, 2]))

    def rotacion(self, padre, largo, cara, lado):
        """Rotación de un miembro sobre su largo: cero es lo que queda al llevarlo desde colgar por el camino corto."""
        u, b = traer(padre, largo), traer(padre, cara)
        cero = girar_por_el_camino_corto(np.broadcast_to(ABAJO, u.shape), u, np.broadcast_to(FRENTE, u.shape))
        return SIGNO[lado] * angulo_sobre(u, cero, b), u

    def brazo(self, D, P, lado, salida):
        ua, la, ha = lado + "UpperArm", lado + "LowerArm", lado + "Hand"
        u, f = unidad(P[la] - P[ua]), unidad(P[ha] - P[la])
        flexion, biceps = self.bisagra(u, f)
        rotacion, desde_pecho = self.rotacion(D["Chest"], u, biceps, lado)
        elevacion = entre(desde_pecho, ABAJO)
        rumbo = np.degrees(np.arctan2(desde_pecho[:, 2], punto(desde_pecho, COSTADO[lado])))
        rumbo = np.where(rumbo < -135.0, rumbo + 360.0, rumbo)
        salida["hombro", "elevacion", lado] = elevacion
        salida["hombro", "rumbo", lado] = rumbo
        salida["hombro", "rotacion", lado] = np.where((elevacion > C.ROTACION_HASTA) | (flexion < C.DOBLADA), np.nan,
                                                      rotacion)
        salida["codo", "flexion", lado] = flexion
        mano0 = self.giro[ha][:, 1]
        pulgar0 = unidad(FRENTE - mano0 * punto(FRENTE, mano0))
        mano, pulgar = llevar(D[ha], mano0), llevar(D[ha], pulgar0)
        doblez = salida["muneca", "doblez", lado] = entre(mano, f)
        pulgar = girar_por_el_camino_corto(mano, f, pulgar)
        delante = unidad(np.cross(np.cross(u, biceps), f))
        maximo = C.RANGOS["muneca", "doblez"][1]
        salida["antebrazo", "giro", lado] = np.where((flexion < C.DOBLADA) | (doblez > maximo), np.nan,
                                                     SIGNO[lado] * angulo_sobre(f, delante, pulgar))

    def pierna(self, D, P, lado, salida):
        ul, ll, ft, to = (lado + h for h in ("UpperLeg", "LowerLeg", "Foot", "Toes"))
        c0 = self.largo(ll, ft)
        u, c = unidad(P[ll] - P[ul]), unidad(P[ft] - P[ll])
        flexion, atras = self.bisagra(u, c)
        rotacion, desde_cadera = self.rotacion(D["Hips"], u, -atras, lado)
        salida["cadera", "flexion", lado] = np.degrees(np.arctan2(desde_cadera[:, 2], -desde_cadera[:, 1]))
        salida["cadera", "apertura", lado] = arcoseno(punto(desde_cadera, COSTADO[lado]))
        salida["cadera", "rotacion", lado] = np.where(flexion < C.DOBLADA, np.nan, rotacion)
        salida["rodilla", "flexion", lado] = flexion
        inclinada = np.degrees(np.arctan2(-c0[2], -c0[1]))
        salida["tobillo", "flexion", lado] = (entre(c, unidad(P[to] - P[ft])) - entre(c0, self.largo(ft, to))
                                              + inclinada)


def exceso_del_brazo(elevacion, rumbo):
    """Cuántos grados le sobran al brazo para volver a una dirección posible (`hombro.direccion`)."""
    b = C.BRAZO
    giro = np.maximum(b["ATRAS"] - rumbo, rumbo - b["CRUZADO"]) * np.sin(np.radians(elevacion))
    return np.minimum(np.minimum(elevacion - b["BAJO"], b["ALTO"] - elevacion), giro)


SEGMENTOS = {"brazo": ("UpperArm", "LowerArm", "Chest"), "antebrazo": ("LowerArm", "Hand", "Chest"),
             "muslo": ("UpperLeg", "LowerLeg", "Hips"), "pierna": ("LowerLeg", "Foot", "Hips")}


def rapideces(cuerpo, pose):
    """{(segmento, lado): (grados por segundo, miles de grados por segundo al cuadrado)}, cuadro a cuadro."""
    salida = {}
    for nombre, (desde, hasta, tronco) in SEGMENTOS.items():
        ejes = pose[tronco][0] @ cuerpo.giro[tronco].T
        for lado in ("Left", "Right"):
            v = traer(ejes, unidad(pose[lado + hasta][1] - pose[lado + desde][1]))
            salida[nombre, lado] = (np.degrees(np.linalg.norm(np.diff(v, axis=0), axis=1)) * FPS,
                                    np.degrees(np.linalg.norm(np.diff(v, 2, axis=0), axis=1)) * FPS ** 2 / 1000.0)
    return salida


def faltas_de_rapidez(cuerpo, pose, golpe=False):
    """Lo que se mueve más rápido, o cambia más de golpe, que lo que hace un animador (`velocidad`)."""
    lista = []
    for (nombre, lado), medidos in rapideces(cuerpo, pose).items():
        limites = (C.CUERPO["velocidad"]["golpe"] if golpe else {}).get(nombre, C.CUERPO["velocidad"][nombre])
        for v, limite, que in zip(medidos, limites, ("velocidad de ", "tirón de ")):
            if len(v) and v.max() > limite:
                lista.append(dict(que=que + nombre, lado=lado, cuadro=int(np.argmax(v)) + 1, valor=round(float(v.max())),
                                  limite=limite, cuadros=int(np.sum(v > limite))))
    return lista


def faltas(medidas):
    """Una falta por articulación y sentido, con su peor cuadro."""
    lista = []

    def anotar(que, lado, exceso, valor, limite, sentido):
        exceso = np.nan_to_num(exceso, nan=-1.0)
        peor = int(np.argmax(exceso))
        if exceso[peor] > C.TOLERANCIA:
            lista.append(dict(que=que, lado=lado, sentido=sentido, cuadro=peor, valor=round(float(valor[peor]), 1),
                              limite=limite, exceso=round(float(exceso[peor]), 1),
                              cuadros=int(np.sum(exceso > C.TOLERANCIA))))

    for (articulacion, movimiento, lado), v in medidas.items():
        if (articulacion, movimiento) not in C.RANGOS:
            continue
        minimo, maximo, negativo, positivo, _ = C.RANGOS[articulacion, movimiento]
        que = articulacion + " " + movimiento
        if minimo is not None:
            anotar(que, lado, minimo - v, v, minimo, negativo)
        if maximo is not None:
            anotar(que, lado, v - maximo, v, maximo, positivo)
    for lado in ("Left", "Right"):
        elevacion, rumbo = medidas["hombro", "elevacion", lado], medidas["hombro", "rumbo", lado]
        atras = rumbo < (C.BRAZO["ATRAS"] + C.BRAZO["CRUZADO"]) / 2.0
        exceso = exceso_del_brazo(elevacion, rumbo)
        for donde, sentido, limite in ((atras, "muy atrás", C.BRAZO["ATRAS"]), (~atras, "muy cruzado",
                                                                              C.BRAZO["CRUZADO"])):
            anotar("hombro rumbo", lado, np.where(donde, exceso, -1.0), rumbo, limite, sentido)
        for articulacion, movimiento in (("hombro", "rotacion"), ("antebrazo", "giro")):
            v = medidas[articulacion, movimiento, lado]
            salto = np.abs((np.diff(v) + 180.0) % 360.0 - 180.0)
            if len(salto) and np.nanmax(np.nan_to_num(salto)) > C.SALTO:
                peor = int(np.argmax(np.nan_to_num(salto)))
                lista.append(dict(que="salto de " + articulacion, lado=lado, sentido="en un cuadro", cuadro=peor + 1,
                                  valor=round(float(salto[peor]), 1), limite=C.SALTO,
                                  exceso=round(float(salto[peor]) - C.SALTO, 1),
                                  cuadros=int(np.sum(np.nan_to_num(salto) > C.SALTO))))
    return sorted(lista, key=lambda f: -f["exceso"])


def orden_del_golpe(pose, marcas, lado="Right"):
    """El cuadro en que cada eslabón gira más rápido durante el golpe (desde poco antes de `release` hasta poco
    después de `recover`)."""
    desde, hasta = max(0, marcas["release"] - 6), marcas["recover"] + 6
    picos = []
    for eslabon in C.ESLABONES:
        g = pose[eslabon.format(lado=lado)][0]
        paso = np.swapaxes(g[:-1], -1, -2) @ g[1:]
        rapidez = np.degrees(np.arccos(np.clip((np.trace(paso, axis1=1, axis2=2) - 1.0) / 2.0, -1.0, 1.0))) * FPS
        tramo = rapidez[desde:hasta]
        picos.append((eslabon.format(lado=lado), desde + int(np.argmax(tramo)) + 1, round(float(tramo.max()))))
    problemas = []
    if picos[0][2] < C.CADERA_MINIMA:
        problemas.append("la cadera casi no gira")
    elif picos[0][1] - picos[-1][1] > C.CADERA_TARDE:
        problemas.append("la cadera llega después que la mano")
    if not picos[0][2] < picos[1][2] < picos[2][2]:
        problemas.append("cadera, pecho y brazo no van de menos a más")
    return dict(picos=picos, problemas=problemas)


def revisar_suavidad(glb, cuerpo, a):
    import suavidad
    informe = {}
    for clip in glb.clips:
        if any(fnmatch.fnmatchcase(clip, patron) for patron in a.patrones or ["*"]):
            pose = glb.pose(clip)
            informe[clip] = suavidad.faltas_de_suavidad(cuerpo, pose, cuerpo.medir(pose), clip)
    suavidad.ranking(informe, a.peores)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(informe, fh, indent=1, ensure_ascii=False)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("glb")
    p.add_argument("patrones", nargs="*", default=["*"])
    p.add_argument("--ual", action="store_true")
    p.add_argument("--json")
    p.add_argument("--todo", action="store_true")
    p.add_argument("--suavidad", action="store_true")
    p.add_argument("--peores", type=int, default=25)
    a = p.parse_args()
    glb = Glb(a.glb, UAL if a.ual else None)
    cuerpo = Cuerpo(glb)
    if a.suavidad:
        revisar_suavidad(glb, cuerpo, a)
        return
    ruta_marcas = a.glb[:-len(".glb")] + "_markers.json"
    marcas = {}
    if os.path.exists(ruta_marcas):
        with open(ruta_marcas, encoding="utf-8") as fh:
            marcas = json.load(fh)["clips"]
    informe, bien = {}, []
    for clip in glb.clips:
        if not any(fnmatch.fnmatchcase(clip, patron) for patron in a.patrones or ["*"]):
            continue
        pose = glb.pose(clip)
        medidas = cuerpo.medir(pose)
        r = informe[clip] = dict(cuadros=len(pose["Hips"][1]), faltas=faltas(medidas))
        r["rapidez"] = faltas_de_rapidez(cuerpo, pose, any(fnmatch.fnmatchcase(clip, g) for g in C.GOLPES))
        if "release" in marcas.get(clip, {}) and any(fnmatch.fnmatchcase(clip, g) for g in C.GOLPES):
            r["orden"] = orden_del_golpe(pose, marcas[clip])
        if a.todo:
            r["rangos"] = {" ".join(k).strip(): [round(float(np.nanmin(v)), 1), round(float(np.nanmax(v)), 1)]
                           for k, v in medidas.items() if not np.all(np.isnan(v))}
        if not r["faltas"] and not r["rapidez"] and not r.get("orden", {}).get("problemas") and not a.todo:
            bien.append(clip)
            continue
        print("\n%s (%d cuadros)" % (clip, r["cuadros"]))
        for f in r["faltas"]:
            print("  %-18s %-5s cuadro %3d: %6.1f° %s, límite %.0f° (%d cuadros)" % (
                f["que"], f["lado"], f["cuadro"], f["valor"], f["sentido"], f["limite"], f["cuadros"]))
        for f in r["rapidez"]:
            print("  %-22s %-5s cuadro %3d: %d %s, límite %d (%d cuadros)" % (
                f["que"], f["lado"], f["cuadro"], f["valor"], "°/s" if f["que"].startswith("vel") else "mil °/s²", f["limite"], f["cuadros"]))
        if "orden" in r:
            print("  golpe %s: %s" % (", ".join(r["orden"]["problemas"]) or "bien encadenado", ", ".join(
                "%s c%d (%d°/s)" % t for t in r["orden"]["picos"])))
        for k, (lo, hi) in r.get("rangos", {}).items():
            print("    %-26s %7.1f a %6.1f" % (k, lo, hi))
    print("\n%d clips, %d sin faltas: %s" % (len(informe), len(bien), ", ".join(bien)))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(informe, fh, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
