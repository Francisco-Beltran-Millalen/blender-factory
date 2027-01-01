"""Caminar, trotar, correr y saltar en 8 direcciones, para una raza montada con `rig/montar_raza.py`.

    blender -b --factory-startup --python-exit-code 1 personajes/orca/orca_cuerpo.blend --python generador/ocho_direcciones.py -- [muestra]

Usa el método de `locomotion.py` sin tocar lo del goblin: el ciclo sale de la velocidad y de `personajes/<raza>/marcha.toml`. Escribe
`<raza>_marcha.blend` (una acción por clip y `marcha.json` con sus medidas) y, si se pide, `<raza>_marcha_muestra.blend`: todo seguido,
avanzando de verdad sobre un piso con cuadrícula.

Los nombres son `<marcha>-<dirección>-loop`, `<marcha>-<dirección>-jump` (`-r` si despega con el otro pie) y `jump-<dirección>`.
  adelante   el ciclo de `gait`
  atrás      el mismo al revés, con el peso detrás (como `backward_gait`)
  diagonales el de adelante o el de atrás con la pelvis girada 45° (como `diagonales.py`)
  costados   caminando y trotando, paso lateral (`strafe`); corriendo, la carrera girada 90°
Los 8 ciclos de una marcha duran lo mismo y el pie izquierdo pisa en la misma fase, así el juego los puede mezclar.

Diferencias con el goblin, todas acá: las puntas y las rodillas de la malla miran 21° y 15° hacia afuera, y al caminar se enderezan
(`Piernas`); los huesos de ayuda no llevan claves, los mueven sus reglas; y los dedos llevan una pose fija.
"""
import json
import math
import os
import sys
import tomllib

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
CARPETA = os.path.dirname(bpy.data.filepath)
L = {"LOCOMOTION_AUTORUN": False}
with open(os.path.join(AQUI, "locomotion.py"), encoding="utf-8") as _fh:
    exec(compile(_fh.read(), "locomotion.py", "exec"), L)
RAZA = L["CHARACTER"]["name"]
with open(os.path.join(CARPETA, "marcha.toml"), "rb") as _fh:
    FICHA = tomllib.load(_fh)
DEDOS = {"reposo": {}}      # un cuerpo sin `dedos.json` lleva los dedos de su propia pose de reposo
if os.path.exists(os.path.join(CARPETA, "dedos.json")):
    with open(os.path.join(CARPETA, "dedos.json"), encoding="utf-8") as _fh:
        DEDOS = json.load(_fh)
FPS, sstep, cos2, rot = L["FPS"], L["sstep"], L["cos2"], L["rot"]
AYUDAS = ("ShoulderHalf", "ArmpitFix", "ArmUpRef", "HipFix", "HipProbe", "Tabard")
DIRECCIONES = {"forward": 0, "forward-left": 45, "left": 90, "back-left": 135, "back": 180, "back-right": -135, "right": -90, "forward-right": -45}
GRAVEDAD = 9.81
FRENA = 10                       # cuadros antes de caer en que el pie empieza a frenar
PREPARA, CARGA = 0.34, 0.6      # parte del ciclo que prepara el salto, y de ella, la que empuja


# ------------------------------------------------------------------ las piernas
def ejes(largo, bisagra):
    x = largo.normalized()
    y = (bisagra - x * bisagra.dot(x)).normalized()
    return Matrix((x, y, x.cross(y))).transposed()


class Piernas:
    """`solve` de locomotion con la punta y la rodilla de cada pierna mirando adonde pide la ficha, no adonde miran en la malla."""

    def __init__(self, rig):
        self.solve = L["solve"]
        self.reposo = {}
        self.az, self.zb = rig.ankle_z, rig.H["LeftToes"].z
        for S, sg in (("Left", 1.0), ("Right", -1.0)):
            H = rig.H
            pie = H[S + "Toes"] - H[S + "Foot"]
            linea = H[S + "Foot"] - H[S + "UpperLeg"]
            saca = H[S + "LowerLeg"] - H[S + "UpperLeg"]
            saca = saca - linea * saca.dot(linea) / linea.dot(linea)      # hacia dónde sale la rodilla de la línea cadera-tobillo
            rumbo = lambda v: math.degrees(math.atan2(v.x, -v.y))
            self.reposo[S] = dict(pie=rumbo(pie), rodilla=rumbo(saca),
                                  muslo=ejes(H[S + "LowerLeg"] - H[S + "UpperLeg"], rot("Z", rumbo(saca)) @ Vector((1, 0, 0))),
                                  canilla=ejes(H[S + "Foot"] - H[S + "LowerLeg"], rot("Z", rumbo(saca)) @ Vector((1, 0, 0))))

    def rueda(self, cabeceo):
        """Cuánto se adelanta el tobillo al rodar sobre la punta (+) o el talón (-), sin contar el avance."""
        a = math.radians(abs(cabeceo))
        if cabeceo >= 0:
            return L["BALL_FWD"] * (1 - math.cos(a)) + (self.az - self.zb) * math.sin(a)
        return -(L["HEEL_BACK"] * (1 - math.cos(a)) + self.az * math.sin(a))

    def __call__(self, sp, rig):
        sp = dict(sp)
        rumbo = {}
        for lado, sg in (("L", 1.0), ("R", -1.0)):
            gira = sp.get(lado + "_toe_in", 0.0)
            rumbo[lado] = FICHA["pies"]["afuera"] - gira
            # el pie rueda a lo largo de su punta: sin esto la base de los dedos resbalaba de costado
            sp[lado + "_x"] += math.sin(math.radians(rumbo[lado])) * self.rueda(sp[lado + "_pitch"])
            sp[lado + "_knee_in"] = -(FICHA["pies"]["rodilla"] - gira)
        D, pos, corta = self.solve(sp, rig)
        for lado, S, sg in (("L", "Left", 1.0), ("R", "Right", -1.0)):
            r = self.reposo[S]
            bisagra = rot("Z", -sg * sp[lado + "_knee_in"]) @ Vector((1, 0, 0))
            D[S + "UpperLeg"] = ejes(pos[S + "LowerLeg"] - pos[S + "UpperLeg"], bisagra) @ r["muslo"].transposed()
            D[S + "LowerLeg"] = ejes(pos[S + "Foot"] - pos[S + "LowerLeg"], bisagra) @ r["canilla"].transposed()
            va, vuelve = rot("Z", sg * rumbo[lado]), rot("Z", -r["pie"])
            D[S + "Foot"] = va @ rot("X", sp[lado + "_pitch"]) @ vuelve
            D[S + "Toes"] = va @ rot("X", sp[lado + "_pitch"] + sp[lado + "_toe"]) @ vuelve
        return D, pos, corta


# -------------------------------------------------------------------- los ciclos
class Ciclo:
    """Fichas de un ciclo de `n` cuadros según la fase, y de qué fase a qué fase vuela cada paso (`despega`, `cae`, pie de apoyo)."""

    def __init__(self, fichas, n, zancada, lateral, vuelo, dedos):
        self.fichas, self.n, self.zancada, self.lateral, self.vuelo, self.dedos = fichas, n, zancada, lateral, vuelo, dedos

    def paso(self):
        """Metros por cuadro (izquierda, adelante)."""
        v = self.zancada / self.n
        return (v, 0.0) if self.lateral else (0.0, v)

    def alinear(self, rig, meta):
        """Corre el ciclo para que el pie izquierdo pise en la fase `meta` y devuelve esa fase."""
        toca = rig.H["LeftToes"].z + 0.012 * rig.hips_z / 0.66
        baja = [L["solve"](self.fichas(i / self.n), rig)[1]["LeftToes"].z < toca for i in range(self.n)]
        pisa = next(i for i in range(self.n) if baja[i] and not baja[i - 1])
        if meta is None:
            return pisa
        corre, fichas = (pisa - meta) / self.n, self.fichas
        self.fichas = lambda u: fichas(u + corre)
        self.vuelo = (self.vuelo[0] - corre, self.vuelo[1] - corre, self.vuelo[2])
        return meta


def marcha(nombre, rig, atras=False):
    ajuste = dict(FICHA["marcha"][nombre])
    dedos = ajuste.pop("dedos")
    g, _ = L["MODEL"]["derive"](FICHA["velocidad"][nombre], FICHA["estilo"], rig.L1 + rig.L2, rig.hips_z, rig.hip_half_width)
    g["frames"] = 2 * round(g["frames"] / 2)
    g["stride"] = FICHA["velocidad"][nombre] * g["frames"] / FPS
    g["toe_in"] = 0.0
    g.update(ajuste)
    if atras:
        a = FICHA["atras"][nombre]
        g.update(stride=g["stride"] * a["zancada"], lean=a["lean"], hips_fwd=g["hips_fwd"] + a["cadera"], arch=0.0)
    z0 = L["solve_z0"](g, rig) - g["crouch"]
    g["arm_phase"] = L["leg_phase"](g, rig, z0)
    d = g["duty"]
    if atras:
        return Ciclo(lambda u: L["gait"](-u, g, rig, z0), g["frames"], -g["stride"], False, (1.0, 1.5 - d, "L"), dedos), g
    return Ciclo(lambda u: L["gait"](u, g, rig, z0), g["frames"], g["stride"], False, (d, 0.5, "L"), dedos), g


def costado(nombre, g, rig):
    """Paso lateral hacia la izquierda, con los cuadros de la marcha `g`."""
    p = dict(L["STRAFE"], **FICHA["costado"][nombre])
    p.update(frames=g["frames"], stride=p["stride_share"] * g["stride"], bob=abs(p["rebote"]) * g["bounce"])
    p["hips_z"] = L["strafe_hips_z"](p, rig)

    def fichas(u):
        sp = L["strafe"](u, p, rig)
        if p["rebote"] < 0:      # caminando la cadera va más alta sobre el pie apoyado, no más baja
            sp["hips_z"] += p["bob"] * (1 + 2 * cos2(2 * (u - p["duty"] / 2)))
        for s in "LR":
            # `strafe_feet` corre el tobillo hacia atrás al levantar el talón, y rodando sobre la punta va hacia adelante: resbalaba 6 mm por cuadro
            sp[s + "_f"] += 2 * L["BALL_FWD"] * (1 - math.cos(math.radians(sp[s + "_pitch"])))
            sp[s + "_in"] += g["arm_in"] - 5.0
            sp[s + "_elbow"] = 0.75 * g["elbow"]
            sp[s + "_hand"] = 3.0
        return sp

    return Ciclo(fichas, g["frames"], p["stride"], True, (0.5 + p["trail_duty"], 1.0, "R"), p["dedos"])


# -------------------------------------------------------------------- los saltos
def aire(alto):
    return round(2 * math.sqrt(2 * alto / GRAVEDAD) * FPS)


def empuje(alto):
    """Metros por segundo con que el cuerpo deja el suelo, los mismos con que vuelve."""
    return GRAVEDAD * aire(alto) / FPS / 2


def curva(claves, i):
    """Un valor que pasa por las claves [(cuadro, valor)...] sin pararse en cada una ni pasarse (cúbica monótona)."""
    x, y = zip(*claves)
    if i <= x[0] or i >= x[-1]:
        return y[0] if i <= x[0] else y[-1]
    n = len(x)
    h = [x[j + 1] - x[j] for j in range(n - 1)]
    m = [(y[j + 1] - y[j]) / h[j] for j in range(n - 1)]
    d = [0.0] + [0.0 if m[j - 1] * m[j] <= 0 else 2 * m[j - 1] * m[j] / (m[j - 1] + m[j]) for j in range(1, n - 1)] + [0.0]
    j = next(j for j in range(n - 1) if i <= x[j + 1])
    return hermite(y[j], d[j] * h[j], y[j + 1], d[j + 1] * h[j], (i - x[j]) / h[j])


def hermite(a, va, b, vb, t):
    """De `a` a `b` con esas velocidades (por tramo entero) en las puntas."""
    return a * (2 * t ** 3 - 3 * t * t + 1) + va * (t ** 3 - 2 * t * t + t) + b * (3 * t * t - 2 * t ** 3) + vb * (t ** 3 - t * t)


class Pie:
    """Dónde queda el tobillo cuando la base de los dedos está en un punto del suelo y el talón levantado."""

    def __init__(self, rig):
        self.az, self.zb, self.largo = rig.ankle_z, rig.H["LeftToes"].z, rig.L1 + rig.L2
        self.cadera, self.atras = rig.hip_half_width, rig.ankle_y - rig.H["LeftUpperLeg"].y

    def tobillo(self, grados):
        r = math.radians(grados)
        return L["BALL_FWD"] * (1 - math.cos(r)) + (self.az - self.zb) * math.sin(r), self.zb + L["BALL_FWD"] * math.sin(r) + (self.az - self.zb) * math.cos(r)

    def alto(self, x, f, grados, estira):
        """La altura de la cadera con la pierna estirada esa parte y el pie a (x hacia afuera, f adelante) del cuerpo."""
        corre, z = self.tobillo(grados)
        plano = math.hypot(x - self.cadera, f + corre - self.atras)
        return z + math.sqrt(max((estira * self.largo) ** 2 - plano ** 2, 0.0))

    def talon(self, x, f, cadera_z, pide):
        """Los grados que hay que levantar el talón para que la pierna alcance, por lo menos `pide`."""
        g = pide
        while g < 78 and self.alto(x, f, g, 0.992) < cadera_z:
            g += 1.0
        return g


def salto_en_marcha(c, k, rig):
    """El último tramo del apoyo carga y empuja, el vuelo del ciclo se alarga y se abre, y termina en el ciclo al pisar.
    La cadera llega al despegue con la velocidad con que después sube, si la pierna de apoyo da para tanto."""
    despega, cae, apoyo = c.vuelo
    otro = "R" if apoyo == "L" else "L"
    sentido = -1.0 if c.zancada < 0 else 1.0
    antes = max(12, round(PREPARA * c.n))
    vuela = aire(k["alto"])
    pie, v = Pie(rig), c.paso()
    fin = c.fichas(despega)
    lado = 1 if apoyo == "L" else -1
    tope = pie.alto(fin[apoyo + "_x"] - lado * fin["hips_x"], fin[apoyo + "_f"] - pie.tobillo(max(0.0, fin[apoyo + "_pitch"]))[0] - fin["hips_f"],
                    k["punta"], 0.962) - fin["hips_z"]
    empuja = round(CARGA * antes)
    sube = max(0.0, min(tope, empuje(k["alto"]) * empuja / FPS / 2 - k["carga"]))
    a = antes - empuja
    m = antes + round(0.45 * vuela)
    total = antes + vuela
    fichas = []
    for i in range(total + 1):
        t = max(0.0, (i - antes) / vuela)
        w = math.sin(math.pi * t) ** 2
        sp = c.fichas(despega - (antes - i) / c.n if i <= antes else despega + (cae - despega) * t)
        if i <= a:
            z = -k["carga"] * sstep(i / a)
        elif i <= antes:
            z = -k["carga"] + (k["carga"] + sube) * ((i - a) / empuja) ** 2
        else:
            z = sube * (1 - sstep(t))
        sp["hips_z"] += z
        # el talón de apoyo termina de subir con el cuerpo, y en el aire vuelve
        falta = k["punta"] - fin[apoyo + "_pitch"]
        gira = falta * (max(0.0, (i - a) / empuja) ** 2 if i <= antes else 1 - sstep(t / 0.5))
        if falta > 0 and gira > 0:
            antes_g = max(0.0, sp[apoyo + "_pitch"])
            uno, dos = pie.tobillo(antes_g), pie.tobillo(antes_g + gira)
            sp[apoyo + "_f"] += dos[0] - uno[0]
            sp[apoyo + "_z"] += dos[1] - uno[1]
            sp[apoyo + "_pitch"] += gira
            sp[apoyo + "_toe"] -= gira * (1 - t)
        carga = curva([(0, 0), (a, 1), (antes, 0), (total, 0)], i)
        sp["lean_h"] += sentido * k["inclina"] * (carga + w)
        if c.lateral:
            hacia = 1 if otro == "L" else -1
            # la rodilla que guía sube con el empuje; la pierna que empujó queda estirada y se recoge debajo; la guía se abre a buscar el suelo
            en = lambda *claves: curva([(antes + t_ * vuela, valor) for t_, valor in claves], i)
            sp[apoyo + "_x"] += en((0, 0), (0.14, 0.08), (0.62, -0.17), (1, 0))
            sp[apoyo + "_z"] += en((0, 0), (0.14, 0.03), (0.60, 0.27), (1, 0))
            sp[otro + "_x"] += en((-0.25, 0), (0.18, -0.09), (0.72, 0.07), (1, 0))
            sp[otro + "_z"] += en((-0.35, 0), (0.18, 0.24), (0.78, 0.05), (1, 0))
            for h in ("sp_roll", "ch_roll"):
                sp[h] += hacia * curva([(0, 0), (a, -3), (antes, 6), (m, 2), (total - 2, 3), (total, 0)], i)
            sp[otro + "_in"] += curva([(0, 0), (a, 8), (m, -34), (total, 0)], i)
            sp[otro + "_arm"] += curva([(0, 0), (a, -10), (m, 6), (total, 0)], i)
            sp[otro + "_elbow"] += curva([(0, 0), (m, -20), (total, 0)], i)
            sp[apoyo + "_arm"] += curva([(0, 0), (a, 22), (antes + 0.2 * vuela, -34), (total, 0)], i)
            sp[apoyo + "_in"] += curva([(0, 0), (m, -12), (total, 0)], i)
        else:
            sp[otro + "_f"] += sentido * k["delante_f"] * w
            sp[otro + "_z"] += k["delante_z"] * curva([(a, 0), (antes, 0.45), (antes + 0.35 * vuela, 1), (total, 0)], i)
            sp[apoyo + "_f"] += sentido * k["detras_f"] * w
            sp[apoyo + "_z"] += k["detras_z"] * curva([(antes, 0), (antes + 0.6 * vuela, 1), (total, 0)], i)
            for lado_brazo, signo in ((apoyo, -1), (otro, 1)):
                sp[lado_brazo + "_arm"] += k["brazo"] * curva([(0, 0), (a, 1), (antes, signo), (m, signo), (total, 0)], i)
                sp[lado_brazo + "_in"] += curva([(antes, 0), (m, -14), (total, 0)], i)
        falta = total - i
        if falta < FRENA:      # el pie que cae ya viene hacia atrás respecto del cuerpo: pisa frenado y no se clava de golpe
            atrae = 0.6 * falta * (1 - falta / FRENA) ** 2
            sp[otro + "_f"] += v[1] * atrae
            sp[otro + "_x"] += (1 if otro == "L" else -1) * v[0] * atrae
        fichas.append(sp)
    return fichas, [(v[0] * i, v[1] * i, 0.0) for i in range(len(fichas))], (antes, total), (despega - antes / c.n, cae)


def salto_quieta(rig, izquierda, adelante):
    """Desde quieta, a cualquier lado. Se agacha y ya cae hacia donde va; las piernas se estiran enteras al empujar; en el aire los pies
    pasan de quedar atrás a esperar el suelo adelante, y las piernas reciben doblándose. Hacia adelante y atrás van los dos pies juntos;
    cuanto más de costado, más empuja la pierna de atrás y más antes cae la otra.

    La física manda los tiempos: la cadera sale con la velocidad del vuelo, cae con la misma, y el cuerpo viaja parejo mientras está en el
    aire. Los pies apoyados no se mueven del suelo."""
    k = FICHA["salto"]["quieta"]
    lejos = math.hypot(izquierda, adelante)
    dx, df = (izquierda / lejos, adelante / lejos) if lejos else (0.0, 0.0)
    lat = abs(dx)
    corto = 0.72 if df < -0.5 else 1.0 - 0.2 * lat
    sale, llega = k["sale"] * corto * (lejos > 0), k["llega"] * corto * (lejos > 0)      # cuánto va el cuerpo delante de los pies al despegar, y detrás al caer
    pie, base = Pie(rig), quieta(0.0, rig)
    ancho, z0 = base["L_x"], base["hips_z"]
    guia, sigue = ("L", "R") if dx >= 0 else ("R", "L")
    vuela, v0 = aire(k["alto"]), empuje(k["alto"])
    v = (lejos - sale - llega) / vuela                                                    # metros por cuadro
    # hasta dónde sube la cadera antes de soltar el suelo, y a qué altura lo vuelve a tocar
    arriba = min(pie.alto(ancho + sale * lat, -sale * df, k["punta"], 0.962), z0 + 0.17)
    abajo = min(pie.alto(ancho + llega * lat, llega * df, 14.0, 0.955), z0 + 0.02)
    a = k["baja"]
    b = a + max(6, round(2 * (arriba - z0 + k["carga"]) / v0 * FPS))
    c = b + vuela
    d = c + max(5, round(2 * (abajo - z0 + k["recibe"]) / v0 * FPS))
    n = d + k["sube"]
    m = b + round(0.45 * vuela)
    sale_c, llega_c = (min(b, 2 * sale / v), 2 * llega / v) if lejos else (1, 1)

    def viaje(i):
        if i <= b:
            x = max(0.0, 1 - (b - i) / sale_c)
            return sale * x * x
        if i <= c:
            return sale + v * (i - b)
        x = min(1.0, (i - c) / llega_c)
        return lejos - llega * (1 - x) ** 2

    def cadera(i):
        if i <= a:
            return z0 - k["carga"] * sstep(i / a)
        if i <= b:
            return z0 - k["carga"] + (arriba - z0 + k["carga"]) * ((i - a) / (b - a)) ** 2
        if i <= c:
            return arriba + (abajo - arriba) * sstep((i - b) / vuela)
        if i <= d:
            return z0 - k["recibe"] + (abajo - z0 + k["recibe"]) * (1 - (i - c) / (d - c)) ** 2
        return z0 - k["recibe"] * (1 - sstep((i - d) / (n - d)))

    tiempos = (0, a, (a + b) / 2, b, m, c, d, n)
    en = lambda i, *valores: curva(list(zip(tiempos, valores)), i)
    suelta = {guia: b - round(6 * lat), sigue: b}
    pisa = {guia: c, sigue: c + round(8 * lat)}
    talones = {}
    fichas, camino = [], []
    for i in range(n + 1):
        sp = quieta(0.0, rig)
        s, z = viaje(i), cadera(i)
        cuerpo = (dx * s, df * s)
        sp["hips_z"] = z
        sp["hips_x"] -= dx * en(i, 0, 0.05, 0.03, 0, 0, 0, 0, 0)                      # de costado, primero carga la pierna que va a empujar
        sp["lean_h"] += en(i, 0, 25, 17, 2 + 9 * df, 6 + 3 * df, 9 - 3 * df, 24, 0)
        for h in ("sp_pitch", "ch_pitch"):
            sp[h] += en(i, 0, 8, 4, -5, 3, 4, 8, 0)
        for h in ("sp_roll", "ch_roll"):
            sp[h] += dx * en(i, 0, -5, 2, 8, 3, 3, 6, 0)
        sp["yaw"] += dx * en(i, 0, -6, 2, 14, 10, 5, 2, 0)
        sp["roll"] -= dx * en(i, 0, -3, 2, 7, 4, 5, 3, 0)                                   # la cadera del lado que guía sube al abrir la pierna
        for lado, sg in (("L", 1.0), ("R", -1.0)):
            u, p = suelta[lado], pisa[lado]
            p0 = (sg * ancho, 0.0)
            p1 = (p0[0] + izquierda, p0[1] + adelante)
            if i <= u:
                x, f = p0[0] - cuerpo[0], p0[1] - cuerpo[1]
                pide = k["punta"] * max(0.0, (i - a) / (b - a)) ** 2.5
                g = talones[lado] = pie.talon(sg * x - sg * sp["hips_x"], f - sp["hips_f"], z, pide)
                alto = 0.0
            elif i < p:
                t = (i - u) / (p - u)
                r0, r1 = viaje(u), viaje(p)
                # el pie que se suelta o pisa con el otro apoyado sale y llega quieto respecto del suelo; en el despegue se queda un poco atrás
                sale_v = (viaje(u + 0.5) - viaje(u - 0.5) if u < b else 0.25 * v) * (p - u)
                llega_v = (viaje(p + 0.5) - viaje(p - 0.5) if p > c else 0.5 * v) * (p - u)
                x = hermite(p0[0] - dx * r0, -dx * sale_v, p1[0] - dx * r1, -dx * llega_v, t)
                f = hermite(p0[1] - df * r0, -df * sale_v, p1[1] - df * r1, -df * llega_v, t)
                x += dx * (0.10 if lado == guia else -0.07) * math.sin(math.pi * t) ** 2
                g = talones[lado] * (1 - sstep(t / 0.65)) + 14 * sstep((t - 0.45) / 0.55)
                recoge = k["recoge"] * (1 - 0.35 * lat * (lado == guia)) * (0.8 if lejos == 0 else 1.0)
                alto = recoge * math.sin(math.pi * t ** (1.25 - 0.45 * lat * (lado == guia))) ** (1.6 - 0.7 * lat)
            else:
                x, f = p1[0] - cuerpo[0], p1[1] - cuerpo[1]
                g = 14 * (1 - sstep((i - p) / 6))
                g = pie.talon(sg * x - sg * sp["hips_x"], f - sp["hips_f"], z, g) if i > d else g
                alto = 0.0
            corre, tz = pie.tobillo(g)
            sp[lado + "_x"], sp[lado + "_f"], sp[lado + "_z"] = sg * x, f + corre, tz + alto
            sp[lado + "_pitch"], sp[lado + "_toe"] = g, -g * (1 - 0.5 * min(1.0, alto / 0.08))
            # brazos: atrás al cargar, suben doblados con el empuje, se abren en el aire y bajan al recibir
            es_guia = lat * (lado == guia)
            es_otro = lat * (lado == sigue)
            sp[lado + "_arm"] += en(i, 0, 40, 14, -46 + 34 * es_guia, -36 + 34 * es_guia, -16, 4, 0)
            sp[lado + "_elbow"] += en(i, 0, 14, 30, 62 - 26 * es_guia, 44 - 22 * es_guia, 32, 24, 0)
            sp[lado + "_in"] += en(i, 0, -3 + 8 * es_guia, -6, -14 - 16 * es_guia, -24 - 14 * es_guia + 8 * es_otro, -24, -12, 0)
            sp[lado + "_cross"] = en(i, 0, 0, 6, 16, 6, 0, 0, 0)
        fichas.append(sp)
        camino.append((cuerpo[0], cuerpo[1], 0.0))
    return fichas, camino, (b, c)


def quieta(t, rig):
    """De pie, erguida: el reposo de `idle` con los pies más juntos y la mano suelta."""
    sp = L["idle"](t, rig)
    for s in "LR":
        sp[s + "_x"] = 0.125
        sp[s + "_in"] += 6.0
        sp[s + "_elbow"] += 6.0
        sp[s + "_hand"] = 3.0
    # con los pies más juntos que en la malla la pierna llega más arriba: la cadera sube hasta dejarla casi estirada
    lado, fondo = 0.125 - rig.hip_half_width, rig.ankle_y - rig.H["LeftUpperLeg"].y
    sp["hips_z"] += rig.ankle_z + math.sqrt((0.988 * (rig.L1 + rig.L2)) ** 2 - lado * lado - fondo * fondo) - rig.H["LeftUpperLeg"].z + 0.012
    sp["lean_h"] += 3.0
    sp["sp_pitch"] -= 2.0
    sp["ch_pitch"] -= 2.0
    return sp


def reposo(t, rig):
    """La cadera descansa sobre la pierna izquierda y la derecha queda suelta, un poco adelante; respira."""
    sp = quieta(t, rig)
    sp["hips_x"] += 0.045
    sp["hips_z"] -= 0.014
    sp["roll"] -= 5.0
    sp["yaw"] -= 4.0
    sp["sp_roll"] += 3.5
    sp["ch_roll"] += 3.0
    sp["sp_yaw"] += 2.0
    sp["ch_yaw"] += 2.0
    sp["L_x"], sp["R_x"], sp["R_f"] = 0.075, 0.150, 0.075
    sp["R_toe_in"] = -12.0
    return sp


# ------------------------------------------------------------------- la escritura
class Clip:
    def __init__(self, cuadros, camino, ciclo, corta, aire=None, une=None):
        self.cuadros, self.camino, self.ciclo, self.corta, self.aire, self.une = cuadros, camino, ciclo, corta, aire, une


def resolver(rig, fichas, dedos):
    cuadros, corta = [], 0
    G = {b: rig.R[b] @ Quaternion(q).to_matrix() @ rig.R[b].transposed() for lado in DEDOS[dedos].values() for b, q in lado.items()}
    for sp in fichas:
        D, pos, c = L["solve"](sp, rig)
        corta += c
        for b in rig.order:
            if b in G:
                D[b] = D[rig.par[b]] @ G[b]
        cuadros.append(dict(D=D, pos=pos))
    return cuadros, corta


def girar(rig, cuadros, camino, grados, partes):
    """El cuerpo girado hacia donde va: cada hueso con su parte, y las piernas y el avance enteros."""
    entero = rot("Z", grados)

    def parte(b):
        if b[-3:] in ("Leg", "oot", "oes"):
            return 1.0
        while b not in partes:
            b = rig.par[b]
        return partes[b]

    eje = {b: rot("Z", grados * parte(b)) for b in rig.order}
    nuevos = []
    for c in cuadros:
        D = {b: eje[b] @ c["D"][b] for b in rig.order}
        nuevos.append(dict(D=D, pos={"Hips": entero @ c["pos"]["Hips"]}))
    if partes["Hips"] != 1.0:      # la pelvis gira menos que las piernas: las caderas se corren y la pierna vuelve a buscar el pie
        for viejo, c in zip(cuadros, nuevos):
            for S in ("Left", "Right"):
                pie = entero @ viejo["pos"][S + "Foot"]
                cadera = c["pos"]["Hips"] + c["D"]["Hips"] @ (rig.H[S + "UpperLeg"] - rig.H["Hips"])
                rodilla = entero @ viejo["pos"][S + "LowerLeg"]
                polo = rodilla - cadera
                nueva, _, _ = L["two_bone_ik"](cadera, pie, rig.L1, rig.L2, polo)
                for h, antes, ahora in (("UpperLeg", rodilla - entero @ viejo["pos"][S + "UpperLeg"], nueva - cadera),
                                        ("LowerLeg", pie - rodilla, pie - nueva)):
                    c["D"][S + h] = antes.rotation_difference(ahora).to_matrix() @ c["D"][S + h]
    recorrido = []
    for izquierda, adelante, giro in camino:
        v = entero @ Vector((izquierda, -adelante, 0.0))
        recorrido.append((v.x, -v.y, giro))
    return nuevos, recorrido


class Despeje:
    """La mano no entra en la cadera ni en el muslo: cada brazo se abre desde el hombro lo justo, repartido en el tiempo para que no tiemble.
    La piel se toma rígida por hueso, que cerca de la mano alcanza; `aire` son los metros que quedan entre las dos."""
    AIRE, TOPE, ANTES, REPARTE = 0.010, 32, 3, 5

    def __init__(self, rig):
        self.rig = rig
        self.cuerpo, self.mano = {}, {}
        for lado, S in (("L", "Left"), ("R", "Right")):
            self.cuerpo[S] = self.puntos([p for p in FICHA["despeje"]["cuerpo"] for p in (p.replace("*", lado),)], self.tronco, 1)
            self.mano[S] = self.puntos([FICHA["despeje"]["mano"].replace("*", lado)], lambda b: b, 2)

    @staticmethod
    def tronco(b):
        lado = "Left" if b.startswith("Left") else "Right"
        return lado + "UpperLeg" if "Leg" in b or "HipFixThigh" in b else "Hips"

    def puntos(self, piezas, hueso, cada):
        """{hueso: (posiciones, normales)} en reposo, cada vértice con el hueso que más lo mueve."""
        r = {}
        for n in piezas:
            o = bpy.data.objects[n]
            for v in list(o.data.vertices)[::cada]:
                b = hueso(o.vertex_groups[max(v.groups, key=lambda g: g.weight).group].name)
                r.setdefault(b, []).append((*v.co, *v.normal))
        return {b: (np.array(q)[:, :3], np.array(q)[:, 3:]) for b, q in r.items()}

    def llevar(self, puntos, c):
        P, N = [], []
        for b, (p, n) in puntos.items():
            D = np.array(c["D"][b])
            P.append((p - np.array(self.rig.H[b])) @ D.T + np.array(c["pos"][b]))
            N.append(n @ D.T)
        return np.concatenate(P), np.concatenate(N)

    def falta(self, c, S):
        """Grados que hay que abrir ese brazo en ese cuadro."""
        P, N = self.llevar(self.cuerpo[S], c)
        M, _ = self.llevar(self.mano[S], c)
        hombro = np.array(c["pos"][S + "UpperArm"])
        eje = np.array(c["D"]["Chest"] @ Vector((0, -1, 0)))

        def libre(g):
            R = np.array(Matrix.Rotation(math.radians(g if S == "Left" else -g), 3, Vector(eje)))
            Q = (M - hombro) @ R.T + hombro
            d = ((Q[:, None] - P[None]) ** 2).sum(2)
            j = d.argmin(1)
            return not ((((Q - P[j]) * N[j]).sum(1) < self.AIRE) & (d.min(1) < 0.09 ** 2)).any()

        if libre(0):
            return 0
        poco, mucho = 0, self.TOPE
        while mucho - poco > 1:
            g = (poco + mucho) / 2
            poco, mucho = (poco, g) if libre(g) else (g, mucho)
        return mucho

    def angulos(self, clip):
        r = {}
        for S in ("Left", "Right"):
            a = np.array([self.falta(c, S) for c in clip.cuadros[::2]], float).repeat(2)[:len(clip.cuadros)]      # uno de cada dos: `ANTES` lo cubre
            k = self.ANTES + self.REPARTE
            if clip.ciclo:
                a = a[:-1]
                a = np.concatenate([np.take(a, range(-2 * k, 0), mode="wrap"), a, np.take(a, range(2 * k), mode="wrap")])
            else:
                a = np.pad(a, 2 * k, mode="edge")
            alto = np.array([a[max(0, i - k):i + k + 1].max() for i in range(len(a))])
            peso = np.hanning(2 * k + 3)[1:-1]
            a = np.convolve(alto, peso / peso.sum(), "same")[2 * k:-2 * k]
            r[S] = np.append(a, a[0]) if clip.ciclo else a
        return r

    def abrir(self, clip, angulos):
        rig = self.rig
        for i, c in enumerate(clip.cuadros):
            eje = c["D"]["Chest"] @ Vector((0, -1, 0))
            for S, sg in (("Left", 1), ("Right", -1)):
                R = Matrix.Rotation(math.radians(sg * angulos[S][i]), 3, eje)
                for b in c["D"]:
                    if b.startswith(S) and b[len(S):].startswith(("UpperArm", "LowerArm", "Hand", "Thumb", "Index", "Middle", "Ring", "Little")):
                        c["D"][b] = R @ c["D"][b]


def ubicar(rig, clips):
    """Las articulaciones de cada cuadro a partir de sus giros."""
    for clip in clips:
        for c in clip.cuadros:
            pos = {}
            for b in rig.order:
                p = rig.par[b]
                pos[b] = c["pos"]["Hips"] if p is None else pos[p] + c["D"][p] @ (rig.H[b] - rig.H[p])
            c["pos"] = pos


def despejar(rig, clips):
    d, abre = Despeje(rig), {}
    ubicar(rig, clips.values())
    for n, clip in sorted(clips.items(), key=lambda par: not par[1].ciclo):
        a = d.angulos(clip)
        if clip.une:      # entra y sale con el brazo donde lo tiene el ciclo
            suyo = abre[n.split("-jump")[0] + "-loop"]
            total, ultimo = len(suyo["Left"]) - 1, len(clip.cuadros) - 1
            for S in a:
                for i in range(len(clip.cuadros)):
                    for lejos, fase in ((i, clip.une[0]), (ultimo - i, clip.une[1])):
                        w = 1 - sstep(lejos / 4)
                        a[S][i] = a[S][i] * (1 - w) + w * suyo[S][round(fase * total) % total]
        abre[n] = a
    for n, clip in clips.items():
        d.abrir(clip, abre[n])
    ubicar(rig, clips.values())
    return {n: max(a["Left"].max(), a["Right"].max()) for n, a in abre.items()}


def todos(rig):
    clips = {}
    n = L["IDLE_FRAMES"]
    cuadros, corta = resolver(rig, [reposo(i / n, rig) for i in range(n + 1)], "relaxed")
    clips["idle-loop"] = Clip(cuadros, [(0.0, 0.0, 0.0)] * (n + 1), True, corta)
    espejo = L["mirror_spec"]
    for m in FICHA["marcha"]:
        adelante, g = marcha(m, rig)
        meta = adelante.alinear(rig, None)
        atras, _ = marcha(m, rig, True)
        atras.alinear(rig, meta)
        fuentes = {"forward": adelante, "back": atras}
        if m in FICHA["costado"]:
            izq = costado(m, g, rig)
            izq.alinear(rig, meta)
            fuentes["left"] = izq
            der = Ciclo(lambda u, f=izq.fichas: espejo(f(u + 0.5)), izq.n, -izq.zancada, True, None, izq.dedos)
        hechos = {}
        for d, c in fuentes.items():
            cuadros, corta = resolver(rig, [c.fichas(i / c.n) for i in range(c.n + 1)], c.dedos)
            v = c.paso()
            hechos[d] = Clip(cuadros, [(v[0] * i, v[1] * i, 0.0) for i in range(c.n + 1)], True, corta)
        if m in FICHA["costado"]:
            cuadros, corta = resolver(rig, [der.fichas(i / der.n) for i in range(der.n + 1)], der.dedos)
            v = der.paso()
            hechos["right"] = Clip(cuadros, [(v[0] * i, v[1] * i, 0.0) for i in range(der.n + 1)], True, corta)
        saltos = {}
        if m in FICHA["salto"]:
            for d, c in fuentes.items():
                fichas, camino, vuelo, une = salto_en_marcha(c, dict(FICHA["salto"][m], **(FICHA["salto"][m + "_costado"] if c.lateral else {})), rig)
                cuadros, corta = resolver(rig, fichas, c.dedos)
                saltos[d, ""] = Clip(cuadros, camino, False, corta, vuelo, une)
                cuadros, corta = resolver(rig, [espejo(sp) for sp in fichas], c.dedos)
                saltos[{"left": "right"}.get(d, d), "-r"] = Clip(cuadros, L["mirror_path"](camino), False, corta, vuelo, (une[0] + 0.5, une[1] + 0.5))
            if m in FICHA["costado"]:      # hacia cada costado se despega con el pie de atrás; no hay versión con el otro
                saltos["right", ""] = saltos.pop(("right", "-r"))
        for d, angulo in DIRECCIONES.items():
            for grupo, claves in ((hechos, [d]), (saltos, [(d, ""), (d, "-r")])):
                for clave in claves:
                    nombre = "%s-%s%s" % (m, d, "-loop" if grupo is hechos else "-jump" + clave[1])
                    if clave in grupo:
                        clips[nombre] = grupo[clave]
                        continue
                    base, gira = ("forward", angulo) if abs(angulo) <= 90 else ("back", angulo - math.copysign(180, angulo))
                    de = grupo.get(base if grupo is hechos else (base, clave[1]))
                    if de is None or (d in fuentes or d == "right") and m in FICHA["costado"] and abs(angulo) == 90:
                        continue
                    partes = FICHA["giro_costado"] if abs(gira) == 90 else FICHA["giro"]
                    cuadros, camino = girar(rig, de.cuadros, de.camino, gira, partes)
                    clips[nombre] = Clip(cuadros, camino, de.ciclo, de.corta, de.aire, de.une)
    k = FICHA["salto"]["quieta"]
    for d, angulo in {"up": None, **DIRECCIONES}.items():
        r = math.radians(angulo or 0)
        lejos = 0.0 if angulo is None else math.hypot(k["costado"] * math.sin(r), (k["avance"] if abs(angulo) < 90 else k["atras"]) * math.cos(r))
        fichas, camino, vuelo = salto_quieta(rig, lejos * math.sin(r), lejos * math.cos(r))
        cuadros, corta = resolver(rig, fichas, "soft")
        clips["jump-" + d] = Clip(cuadros, camino, False, corta, vuelo)
    return clips


def alto_en(clip, nombre, i):
    """Lo que el juego sube al cuerpo en el cuadro i de un salto."""
    if not clip.aire or not clip.aire[0] < i < clip.aire[1]:
        return 0.0
    marcha_ = nombre.split("-")[0]
    k = FICHA["salto"].get(marcha_ if marcha_ in FICHA["marcha"] else "quieta")
    if nombre.startswith((marcha_ + "-left", marcha_ + "-right")):
        k = dict(k, **FICHA["salto"].get(marcha_ + "_costado", {}))
    s = (i - clip.aire[0]) / (clip.aire[1] - clip.aire[0])
    return 4 * k["alto"] * s * (1 - s)


def medir(clips):
    r = {}
    for n, c in clips.items():
        t = (len(c.cuadros) - 1) / FPS
        x, y, _ = c.camino[-1]
        r[n] = dict(cuadros=len(c.cuadros) - 1, segundos=round(t, 3), izquierda_m=round(x, 3), adelante_m=round(y, 3),
                    velocidad_m_s=round(math.hypot(x, y) / t, 2), pierna_no_llega=c.corta)
        if c.aire:
            r[n].update(despega_s=round(c.aire[0] / FPS, 3), cae_s=round(c.aire[1] / FPS, 3), alto_m=round(max(alto_en(c, n, i) for i in range(len(c.cuadros))), 3))
        if c.une:
            r[n].update(entra_en_fase=round(c.une[0] % 1, 3), sale_en_fase=round(c.une[1] % 1, 3))
    return r


# ------------------------------------------------------------------- la muestra
def muestra(rig, clips, salida):
    """Una sola acción con todo seguido y avanzando; el salto sube el objeto entero, como hará el juego."""
    orden = ["idle-loop"]
    for m in FICHA["marcha"]:
        orden += ["%s-%s-loop" % (m, d) for d in DIRECCIONES]
    orden += ["jump-up"] + ["jump-" + d for d in DIRECCIONES]
    for m in ("jog", "run"):
        orden += ["%s-%s-jump" % (m, d) for d in DIRECCIONES]
    escena = bpy.context.scene
    cuadros, camino, altos, marcas = [], [], [], []
    for n in orden:
        c, piezas = clips[n], []
        if c.ciclo:
            total = len(c.cuadros) - 1
            piezas = [(c, i % total, n) for i in range(max(total, round(150 / total) * total))]
        elif c.une:      # entra corriendo y sigue corriendo
            ciclo = clips[n.split("-jump")[0] + "-loop"]
            total = len(ciclo.cuadros) - 1
            entra, sale = round(c.une[0] * total), round(c.une[1] * total)
            piezas = [(ciclo, i % total, n) for i in range(entra - total - (entra % total) , entra)]
            piezas += [(c, i, n) for i in range(len(c.cuadros) - 1)]
            piezas += [(ciclo, i % total, n) for i in range(sale, sale + total)]
        else:
            piezas = [(c, min(max(i - 12, 0), len(c.cuadros) - 1), n) for i in range(len(c.cuadros) + 26)]
        marcas.append((n, len(cuadros)))
        x = y = 0.0
        antes = None
        for clip, i, _ in piezas:
            if antes and antes[0] is clip and i == antes[1] + 1 or antes and i and antes[0] is not clip:
                q, p = clip.camino[i], clip.camino[i - 1]
                x, y = x + q[0] - p[0], y + q[1] - p[1]
            elif antes and i != antes[1]:
                q, p = clip.camino[1], clip.camino[0]
                x, y = x + q[0] - p[0], y + q[1] - p[1]
            cuadros.append(clip.cuadros[i])
            camino.append((x, y, 0.0))
            altos.append(alto_en(clip, n, i))
            antes = (clip, i)
    a = L["write_action"]("muestra", cuadros, rig, camino)
    ob = rig.ob
    ob.animation_data.action, ob.animation_data.action_slot = a, a.slots[0]
    bolsa = L["anim_utils"].action_get_channelbag_for_slot(a, a.slots[0])
    L["set_keys"](bolsa, "location", 2, "Salto", altos)
    for n, f in marcas:
        escena.timeline_markers.new(n, frame=f)
    escena.frame_start, escena.frame_end, escena.render.fps = 0, len(cuadros) - 1, FPS

    def tinta(nombre, v):
        t = bpy.data.materials.new(nombre)
        t.diffuse_color = v
        return t

    def plano(nombre, caras, mat):
        malla = bpy.data.meshes.new(nombre)
        malla.from_pydata([p for c in caras for p in c], [], [tuple(range(4 * i, 4 * i + 4)) for i in range(len(caras))])
        malla.materials.append(mat)
        o = bpy.data.objects.new(nombre, malla)
        escena.collection.objects.link(o)
        o.hide_select = True

    T = 18
    plano("piso", [[(-T, -T, -.012), (T, -T, -.012), (T, T, -.012), (-T, T, -.012)]], tinta("piso", (.25, .27, .31, 1)))
    lineas = []
    for i in range(-2 * T, 2 * T + 1):
        w = 0.012 if i % 2 == 0 else 0.005
        x = i / 2
        lineas += [[(x - w, -T, -.006), (x + w, -T, -.006), (x + w, T, -.006), (x - w, T, -.006)],
                   [(-T, x - w, -.005), (T, x - w, -.005), (T, x + w, -.005), (-T, x + w, -.005)]]
    plano("cuadrícula de medio metro", lineas, tinta("línea", (.45, .48, .54, 1)))
    camara = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
    escena.collection.objects.link(camara)
    escena.camera, camara.data.lens = camara, 62
    mira = Vector((3.1, -4.9, 0.85))
    camara.rotation_euler = (-mira + Vector((0, 0, -0.12))).to_track_quat("-Z", "Y").to_euler()
    ac = bpy.data.actions.new("cámara")
    ranura = ac.slots.new(id_type="OBJECT", name="Cámara")
    camara.animation_data_create()
    camara.animation_data.action, camara.animation_data.action_slot = ac, ranura
    b = L["anim_utils"].action_ensure_channelbag_for_slot(ac, ranura)
    for eje, valores in ((0, [c[0] + mira.x for c in camino]), (1, [-c[1] + mira.y for c in camino])):
        L["set_keys"](b, "location", eje, "location", valores)
    camara.location.z = 1.0 + mira.z
    ob.hide_set(True)
    for area in (a for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == "VIEW_3D"):
        area.spaces[0].region_3d.view_perspective = "CAMERA"
    escena.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=salida, compress=True)
    print("MUESTRA", salida, len(orden), "clips,", len(cuadros), "cuadros")


def main():
    ob = bpy.data.objects[L["RIG_NAME"]]
    rig = L["Rig"](ob)
    rig.order = [b for b in rig.order if not any(a in b for a in AYUDAS)]
    L["solve"] = Piernas(rig)
    clips = todos(rig)
    abre = despejar(rig, clips)
    print("DESPEJE grados que se abre el brazo:", ", ".join("%s %.0f" % (n, g) for n, g in abre.items() if g > 12) or "nunca más de 12")
    informe = medir(clips)
    pide = "muestra" in sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else False
    ob.animation_data_create()
    for n, c in clips.items():
        L["write_action"](n, c.cuadros, rig, c.camino)
    with open(os.path.join(CARPETA, "marcha.json"), "w", encoding="utf-8") as fh:
        json.dump(informe, fh, indent=1, ensure_ascii=False)
    a = bpy.data.actions["walk-forward-loop"]
    ob.animation_data.action, ob.animation_data.action_slot = a, a.slots[0]
    base = os.path.join(CARPETA, RAZA)
    bpy.ops.wm.save_as_mainfile(filepath=base + "_marcha.blend", compress=True)
    for n, d in informe.items():
        print("CLIP %-26s %3d cuadros %5.2f m/s (%+.2f, %+.2f)%s" % (n, d["cuadros"], d["velocidad_m_s"], d["izquierda_m"], d["adelante_m"],
                                                                 "  no llega en %d" % d["pierna_no_llega"] if d["pierna_no_llega"] else ""))
    if pide:
        muestra(rig, clips, base + "_marcha_muestra.blend")


if globals().get("OCHO_AUTORUN", True):      # `caminar.py` lo carga para usar sólo las funciones
    main()
