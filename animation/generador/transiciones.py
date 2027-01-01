"""De una pose a otra con un solo paso: un pie queda clavado y el otro cambia de lugar.

Arrancar, frenar, cambiar de sentido, girar caminando y girar en el lugar son el mismo caso con otros extremos. Se dan las dos puntas
(quieto, o un ciclo justo cuando pisa un pie), cuánto gira el cuerpo y cuánto dura, y de ahí sale todo lo demás:

  - el pie clavado está en un lugar conocido respecto de las dos poses, así que la diferencia es lo que recorre `Root`;
  - `Root` sale con la velocidad de una punta y llega con la de la otra;
  - el otro pie sale de donde lo tiene la primera pose y pisa donde lo quiere la segunda;
  - el cuerpo pasa de una a otra, inclinado hacia donde acelera, y las piernas se resuelven al final.

Los cuadros son los de `locomotion.solve`: {D: giro de cada hueso respecto del reposo, pos: articulaciones}, vistos desde `Root`, con el
frente en -Y. Este archivo no sabe de marchas ni de nombres: sirve para cualquier par de poses.
"""
import math

from mathutils import Matrix, Quaternion, Vector

LADOS = {"L": "Left", "R": "Right"}
OTRO = {"L": "R", "R": "L"}
ARRIBA = Vector((0, 0, 1))


def sstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def rz(rad):
    return Matrix.Rotation(rad, 3, "Z")


def rx(grados):
    return Matrix.Rotation(math.radians(grados), 3, "X")


def corto(a):
    """El mismo ángulo entre -pi y pi."""
    return (a + math.pi) % (2 * math.pi) - math.pi


def ejes(largo, bisagra):
    x = largo.normalized()
    y = (bisagra - x * bisagra.dot(x)).normalized()
    return Matrix((x, y, x.cross(y))).transposed()


def n_bisagra(n, bisagra):
    return n.cross(bisagra).normalized()


class Pies:
    """Las medidas del pie y cómo leerlo y ponerlo: base de los dedos, talón, rumbo y cabeceo."""

    def __init__(self, rig, talon, base, punta):
        self.rig = rig
        self.base = Vector((0, -base, rig.H["LeftToes"].z - rig.ankle_z))       # del tobillo a la base de los dedos, con el pie plano
        self.talon = Vector((0, talon, -rig.ankle_z))
        self.punta = Vector((0, -punta, 0))
        self.alto = rig.H["LeftToes"].z
        self.reposo = {}
        for l, S in LADOS.items():
            H = rig.H
            pie = H[S + "Toes"] - H[S + "Foot"]
            linea = H[S + "Foot"] - H[S + "UpperLeg"]
            saca = H[S + "LowerLeg"] - H[S + "UpperLeg"]
            saca = saca - linea * saca.dot(linea) / linea.dot(linea)
            bisagra = rz(math.atan2(saca.x, -saca.y)) @ Vector((1, 0, 0))
            muslo, canilla = ejes(H[S + "LowerLeg"] - H[S + "UpperLeg"], bisagra), ejes(H[S + "Foot"] - H[S + "LowerLeg"], bisagra)
            self.reposo[l] = dict(rumbo=math.atan2(pie.x, -pie.y), muslo=muslo, canilla=canilla)

    def leer(self, c, l):
        """El pie de un cuadro, desde `Root`: rumbo (radianes), cabeceo y dedos (grados), base de los dedos y, vistas desde el pie,
        la bisagra de la rodilla (del muslo y de la canilla) y hacia dónde se dobla."""
        S, r = LADOS[l], self.reposo[l]
        M = c["D"][S + "Foot"] @ rz(r["rumbo"])
        T = c["D"][S + "Toes"] @ rz(r["rumbo"])
        rumbo = math.atan2(M[1][0], M[0][0])
        cabeceo = math.degrees(math.atan2(M[2][1], M[2][2]))
        dedos = math.degrees(math.atan2(T[2][1], T[2][2])) - cabeceo
        tobillo = c["pos"][S + "Foot"]
        bisagra = rz(-rumbo) @ (c["D"][S + "UpperLeg"] @ r["muslo"].col[1])
        canilla = rz(-rumbo) @ (c["D"][S + "LowerLeg"] @ r["canilla"].col[1])
        n = (tobillo - c["pos"][S + "UpperLeg"]).normalized()
        dobla = c["pos"][S + "LowerLeg"] - c["pos"][S + "UpperLeg"]
        dobla = dobla - n * dobla.dot(n)
        # con la pierna casi recta la rodilla no dice hacia dónde se dobla: lo dice la bisagra
        w = sstep((dobla.length - 0.01) / 0.04)
        dobla = (dobla.normalized() * w if w else Vector()) + (rz(rumbo) @ n_bisagra(rz(-rumbo) @ n, bisagra)) * (1 - w)
        dobla = rz(-rumbo) @ dobla.normalized()
        return dict(rumbo=rumbo, cabeceo=cabeceo, dedos=dedos, tobillo=tobillo.copy(), bisagra=bisagra, canilla=canilla, dobla=dobla,
                    base=tobillo + rz(rumbo) @ rx(cabeceo) @ self.base,
                    ladeo=[((rz(rumbo) @ rx(g)).transposed() @ m).to_quaternion() for g, m in ((cabeceo, M), (cabeceo + dedos, T))])

    def bajo(self, p):
        """A qué altura del suelo está lo más bajo del pie (la planta: el talón o la base de los dedos)."""
        G = rz(p["rumbo"]) @ rx(p["cabeceo"])
        return min((p["tobillo"] + G @ self.talon).z, (p["tobillo"] + G @ self.base).z - self.alto)

    def apoyo(self, p):
        """Dónde queda la base de los dedos con ese pie plano, sin que resbale: el talón apoyado rueda hacia la planta."""
        if p["cabeceo"] >= 0:
            return Vector((p["base"].x, p["base"].y, self.alto))
        talon = p["tobillo"] + rz(p["rumbo"]) @ rx(p["cabeceo"]) @ self.talon
        q = talon + rz(p["rumbo"]) @ (self.base - self.talon)
        return Vector((q.x, q.y, self.alto))

    def clavado(self, base, rumbo, cabeceo):
        """El tobillo de un pie apoyado en `base`, rodando sobre la base de los dedos (+) o sobre el talón (-)."""
        G = rz(rumbo) @ rx(cabeceo)
        if cabeceo >= 0:
            return base - G @ self.base
        return base + rz(rumbo) @ (self.talon - self.base) - G @ self.talon

    def ladear(self, c, l, ladeos, pesos):
        """Le devuelve al pie lo que se inclina hacia el costado, que `rumbo` y `cabeceo` no dicen."""
        S, vuelve = LADOS[l], rz(-self.reposo[l]["rumbo"])
        for j, h in enumerate(("Foot", "Toes")):
            q = Quaternion()
            for ladeo, w in zip(ladeos, pesos):
                q = q @ Quaternion().slerp(ladeo[j], w)
            c["D"][S + h] = c["D"][S + h] @ vuelve.transposed() @ q.to_matrix() @ vuelve

    def poner(self, c, l, tobillo, rumbo, cabeceo, dedos, bisagra, canilla, dobla):
        """Resuelve la pierna del cuadro hasta ese tobillo. Devuelve cuánto le faltó para llegar."""
        S, r, rig = LADOS[l], self.reposo[l], self.rig
        cadera = c["pos"]["Hips"] + c["D"]["Hips"] @ (rig.H[S + "UpperLeg"] - rig.H["Hips"])
        eje = rz(rumbo) @ bisagra
        v = tobillo - cadera
        d = min(v.length, (rig.L1 + rig.L2) * 0.9985)
        n = v.normalized()
        a = (rig.L1 ** 2 - rig.L2 ** 2 + d * d) / (2 * d)
        h = math.sqrt(max(rig.L1 ** 2 - a * a, 0.0))
        frente = rz(rumbo) @ dobla
        frente = (frente - n * frente.dot(n)).normalized()
        rodilla, pie = cadera + n * a + frente * h, cadera + n * d
        c["D"][S + "UpperLeg"] = ejes(rodilla - cadera, eje) @ r["muslo"].transposed()
        c["D"][S + "LowerLeg"] = ejes(pie - rodilla, rz(rumbo) @ canilla) @ r["canilla"].transposed()
        vuelve = rz(-r["rumbo"])
        c["D"][S + "Foot"] = rz(rumbo) @ rx(cabeceo) @ vuelve
        c["D"][S + "Toes"] = rz(rumbo) @ rx(cabeceo + dedos) @ vuelve
        return v.length - d


class Punta:
    """Un extremo de la transición: `pose(fase)` da un cuadro, y `fase` es dónde está (o termina) el ciclo. Quieto no avanza."""

    def __init__(self, cuadros, fase=0, velocidad=(0.0, 0.0), despega=None):
        self.cuadros, self.fase, self.despega = cuadros, fase, despega      # `despega`: cuadros hasta que suelta el pie que da el paso
        self.v = Vector((velocidad[0], -velocidad[1], 0.0))                  # metros por segundo (izquierda, adelante)
        self.quieto = self.v.length < 1e-6

    def pose(self, corre=0.0):
        """El cuadro a `corre` cuadros de la punta, entre dos si hace falta."""
        n = len(self.cuadros) - 1
        x = 0.0 if self.quieto else (self.fase + corre) % n
        i = int(x)
        return mezclar(self.cuadros[i], self.cuadros[(i + 1) % n], x - i) if x - i > 1e-6 else self.cuadros[i]


def mezclar(a, b, w):
    D = {h: a["D"][h].to_quaternion().slerp(b["D"][h].to_quaternion(), w).to_matrix() for h in a["D"]}
    return dict(D=D, pos={h: a["pos"][h].lerp(b["pos"][h], w) for h in a["pos"]})


def inclinar(D, eje, grados, cabeza=0.0):
    """Todo el tronco hacia un lado, repartido desde el ombligo; las piernas se resuelven después."""
    for h in D:
        if any(h.endswith(p) for p in ("Leg", "Foot", "Toes")):
            continue
        parte = {"Hips": 0.4, "Spine": 0.7, "Neck": 0.55, "Head": cabeza}.get(h, 0.4 if "Skirt" in h else 1.0)
        D[h] = Matrix.Rotation(math.radians(grados * parte), 3, eje) @ D[h]


def paso(pies, a, b, clavado, giro, segundos, k, fps=60, asienta=0.0, suelta=None):
    """La transición de la punta `a` a la punta `b` sobre el pie `clavado` ("L" o "R"), girando `giro` grados a la izquierda.

    `b` se mira en el momento en que pisa el otro pie. `k` es la sección [transicion] de la ficha del cuerpo. Devuelve los cuadros, el camino
    de `Root` (izquierda, adelante, giro en radianes) y lo que le faltó a la pierna en el peor cuadro.

    `suelta`: al trotar hay vuelo entre las dos pisadas. Es el cuadro en que el pie clavado se despega; el otro ya viene en el aire, y la
    velocidad cambia de una punta a la otra mientras dura el apoyo."""
    rig, libre = pies.rig, OTRO[clavado]
    n = round(segundos * fps)
    total = n + round(asienta * fps)
    giro = math.radians(giro)
    pa, pb = a.pose(), b.pose()
    fa, fb = {l: pies.leer(pa, l) for l in "LR"}, {l: pies.leer(pb, l) for l in "LR"}
    fijo = pies.apoyo(fa[clavado])                      # en el suelo, que es `Root` en el cuadro 0
    fin = fijo - rz(giro) @ pies.apoyo(fb[clavado])
    T = n / fps
    v0, v1 = a.v, rz(giro) @ b.v
    if suelta:
        dobla = [sstep(i / suelta) for i in range(n + 1)]
        lleva_v = [v0 * (1 - e) + v1 * e for e in dobla]
        pasa = [Vector()]
        for i in range(n):
            pasa.append(pasa[-1] + (lleva_v[i] + lleva_v[i + 1]) / (2 * fps))
        fin = pasa[-1].copy()
    fin.z = 0.0

    def camino(i):
        """`Root` en el suelo y su aceleración: sale y llega con la velocidad de cada punta."""
        s = min(1.0, i / n)
        if suelta:
            j = min(i, n)
            return pasa[j].copy(), (lleva_v[min(j + 1, n)] - lleva_v[max(j - 1, 0)]) * fps / 2
        p = v0 * T * (s ** 3 - 2 * s * s + s) + fin * (3 * s * s - 2 * s ** 3) + v1 * T * (s ** 3 - s * s)
        ac = (v0 * T * (6 * s - 4) + fin * (6 - 12 * s) + v1 * T * (6 * s - 2)) / (T * T)
        return p, ac if i <= n else Vector()

    def vuelta(i):
        return giro * sstep((i / n - 0.04) / 0.86)

    # cuánto corrió cada ciclo: el de salida se va apagando y el de llegada termina justo en su punta
    peso = [sstep(i / total) for i in range(total + 1)]
    sale, llega = [0.0], [0.0] * (total + 1)
    for i in range(total):
        sale.append(sale[-1] + 1 - (peso[i] + peso[i + 1]) / 2)
    for i in reversed(range(total)):
        llega[i] = llega[i + 1] - (peso[i] + peso[i + 1]) / 2

    levanta = -1 if suelta else round(k["levanta"] * fps) if a.quieto else min(a.despega, n - 8)
    pisa = n
    cuadros, recorrido, suelto, marcos = [], [], {}, []
    if suelta:
        suelto = {x: fa[libre][x] for x in ("base", "rumbo", "cabeceo")}
    for i in range(total + 1):
        A, B = a.pose(sale[i]), b.pose(llega[i])
        c = mezclar(A, B, peso[i])
        p, ac = camino(i)
        th = vuelta(i)
        s = min(1.0, i / n)
        ventana = math.sin(math.pi * s) ** 2
        # inclinado hacia donde acelera, visto desde el cuerpo
        local = rz(-th) @ ac
        if local.length > 1e-6:
            g = min(14.0, math.degrees(math.atan(local.length / 9.81)) * k["inclina"]) * ventana
            inclinar(c["D"], ARRIBA.cross(local).normalized(), g)
        # la cabeza y el pecho van primero
        falta = math.copysign(min(1.0, abs(giro) / 1.5), giro) * (sstep(s / 0.25) * (1 - sstep((s - 0.35) / 0.6))) if giro else 0.0
        for h in c["D"]:
            parte = {"Hips": 0.0, "Spine": 0.25, "Neck": 0.7, "Head": 1.0}.get(h, 0.0 if ("Leg" in h or "Foot" in h or "Toes" in h or "Skirt" in h) else 0.45)
            c["D"][h] = rz(math.radians(k["adelanta"]) * falta * parte) @ c["D"][h]
        c["pos"] = {"Hips": c["pos"]["Hips"] - ARRIBA * k["baja"] * ventana * (1 + 0.6 * min(1.0, abs(giro) / 3.0))}
        cuadros.append(c)
        recorrido.append((p.x, -p.y, th))
        marcos.append((p, th, A, B, s))

    def rumbo_clavado(i):
        """El pie de apoyo gira sobre la punta con el cuerpo, un poco atrasado."""
        r0 = fa[clavado]["rumbo"]
        r1 = giro + r0 + corto(fb[clavado]["rumbo"] - r0)
        return r0 + (r1 - r0) * sstep((i / n - 0.10) / 0.82), abs(corto(r1 - r0)) if abs(giro) < 3 else abs(r1 - r0)

    destino = {}
    for l in "LR":      # el pie que pisa en `b`, en el suelo
        destino[l] = fin + rz(giro) @ fb[l]["base"]

    alcance = (rig.L1 + rig.L2) * 0.994
    pedidos, baja = [], [0.0] * (total + 1)
    for i, c in enumerate(cuadros):
        p, th, A, B, s = marcos[i]
        fuera = rz(-th)
        ha, hb = {l: pies.leer(A, l) for l in "LR"}, {l: pies.leer(B, l) for l in "LR"}
        w = peso[i]
        pedido = {}
        for l in "LR":
            bisagra = {x: ha[l][x].lerp(hb[l][x], w).normalized() for x in ("bisagra", "canilla", "dobla")}
            if l == clavado and suelta and i > suelta:
                w1 = sstep((i - suelta) / (n - suelta))
                cab = pedidos[suelta][l]["cabeceo"]
                antes, queda = pedidos[suelta - 1][l], pedidos[suelta][l]      # desde aquí el pie va con el cuerpo, no con el suelo
                base = queda["base"] + (queda["base"] - antes["base"]) * 2 * (1 - math.exp((suelta - i) / 2))
                pedido[l] = dict(base=base, rumbo=queda["rumbo"], cabeceo=cab, dedos=-max(0.0, cab) * (1 - w1), **bisagra, suelo=False,
                                 sube=k["alto"] * w1, ciclo=[(hb[l], w1, False)])
            elif l == clavado:
                r, cuanto = rumbo_clavado(i)
                # el cabeceo de cada ciclo mientras ese ciclo tiene el pie en el suelo, y la punta si gira
                va = ha[l]["cabeceo"] * (1 - sstep(s / 0.45))
                vb = hb[l]["cabeceo"] * sstep((s - 0.45) / 0.55)
                gira = k["punta"] * min(1.0, cuanto / 0.8) * math.sin(math.pi * min(1.0, max(0.0, (s - 0.05) / 0.90))) ** 1.0
                cab = va + vb if va + vb < 0 and gira < 1e-3 else max(va + vb, gira) if gira > 0.5 else va + vb
                pedido[l] = dict(base=fuera @ (fijo - p), rumbo=r - th, cabeceo=cab, dedos=-max(0.0, cab), **bisagra, suelo=True)
            elif i <= levanta:
                base = pies.apoyo(fa[l])
                cab = ha[l]["cabeceo"] if not a.quieto else 0.0
                pedido[l] = dict(base=fuera @ (base - p), rumbo=fa[l]["rumbo"] - th, cabeceo=cab, dedos=-max(0.0, cab), **bisagra, suelo=True, deja=ha[l])
                suelto = dict(base=base, rumbo=fa[l]["rumbo"], cabeceo=cab)
            elif i < pisa:
                q = i / pisa if suelta else (i - levanta) / (pisa - levanta)
                e = sstep((q - 0.06) / 0.86)
                base = suelto["base"].lerp(destino[l], e)
                if suelta:
                    base = p + rz(th) @ fa[l]["base"].lerp(fb[l]["base"], e)
                r1 = suelto["rumbo"] + (giro + corto(fb[l]["rumbo"] - suelto["rumbo"]) if abs(giro) < 1e-6 else giro + corto(fb[l]["rumbo"] - fa[l]["rumbo"]))
                r = suelto["rumbo"] + (r1 - suelto["rumbo"]) * e
                if suelta:
                    r = th + fa[l]["rumbo"] + corto(fb[l]["rumbo"] - fa[l]["rumbo"]) * e
                # la punta se queda abajo al soltarse y sube antes de pisar
                c0, c1 = suelto["cabeceo"], fb[l]["cabeceo"]
                cab = c0 * (1 - sstep(q / 0.6)) + c1 * sstep((q - 0.5) / 0.45) + 14.0 * math.sin(math.pi * min(1.0, q / 0.6)) ** 2
                # rodea al pie clavado en vez de atravesarlo
                lado = 1.0 if l == "L" else -1.0
                medio = rz(th) @ Vector((lado, 0, 0))
                junto = (base - fijo).dot(medio)
                if junto < 0.15:
                    base = base + medio * (0.15 - junto) * math.sin(math.pi * q) ** 2
                pedido[l] = dict(base=fuera @ (base - p), rumbo=r - th, cabeceo=cab, dedos=-max(0.0, cab) * (1 - sstep(q / 0.5)), **bisagra,
                                 suelo=False, sube=k["alto"] * math.sin(math.pi * q ** 0.8) ** 1.5, ciclo=[])
                # sale con el vuelo del ciclo que deja y termina con el del que empieza: así la pierna alcanza y la rodilla no salta
                if not a.quieto:
                    pedido[l]["ciclo"].append((ha[l], 1 - sstep(q / 0.45), True))
                if not b.quieto:
                    pedido[l]["ciclo"].append((hb[l], sstep((q - 0.35) / 0.55), False))
            else:
                f = fb[l]
                cab = f["cabeceo"] if total == n else 0.0
                pedido[l] = dict(base=fuera @ (fin + rz(giro) @ pies.apoyo(f) - p), rumbo=giro + f["rumbo"] - th,
                                 cabeceo=cab, dedos=f["dedos"] if total == n else 0.0, **bisagra, suelo=True)
        pedidos.append(pedido)
        # el talón de atrás se levanta lo justo para alcanzar; si el pie está adelante, baja la cadera
        for l, q in pedido.items():
            S = LADOS[l]
            cadera = c["pos"]["Hips"] + c["D"]["Hips"] @ (rig.H[S + "UpperLeg"] - rig.H["Hips"])
            if not q["suelo"]:
                continue
            lejos = lambda g: (pies.clavado(q["base"], q["rumbo"], g) - cadera).length > alcance
            punta = rz(q["rumbo"]) @ Vector((0, -1, 0))
            if q["cabeceo"] >= 0 and lejos(q["cabeceo"]) and (q["base"] - cadera).dot(punta) < 0.08:
                poco, mucho = q["cabeceo"], 55.0
                for _ in range(18):
                    m = (poco + mucho) / 2
                    poco, mucho = (m, mucho) if lejos(m) else (poco, m)
                q["cabeceo"], q["dedos"] = mucho, -mucho
                if l == libre and i <= levanta:
                    suelto["cabeceo"] = mucho
            t = pies.clavado(q["base"], q["rumbo"], q["cabeceo"])
            plano = math.hypot(t.x - cadera.x, t.y - cadera.y)
            baja[i] = max(baja[i], cadera.z - t.z - math.sqrt(max(alcance ** 2 - plano ** 2, 0.01)))
    for _ in range(2):      # la cadera baja de a poco
        r = 5
        ancho = [max(baja[max(0, i - r):i + r + 1]) for i in range(total + 1)]
        baja = [sum(ancho[max(0, i - r):i + r + 1]) / len(ancho[max(0, i - r):i + r + 1]) for i in range(total + 1)]
    for l in "LR":           # el talón no sube de un cuadro al otro más de lo que sube el de una marcha
        g = [q[l]["cabeceo"] for q in pedidos]
        s = [sum(g[max(0, i - 2):i + 3]) / len(g[max(0, i - 2):i + 3]) for i in range(total + 1)]
        for i, q in enumerate(pedidos):
            borde = min(1.0, min(i, total - i) / 3)
            nuevo = g[i] + (s[i] - g[i]) * borde
            if q[l]["suelo"]:
                q[l]["dedos"] = -max(0.0, nuevo)
            q[l]["cabeceo"] = nuevo
    falta, lleva = 0.0, dict(tobillo=Vector(), rumbo=0.0, cabeceo=0.0, dedos=0.0) if suelta else None      # `lleva`: en qué se aparta el pie, al soltarse, del ciclo que deja
    for i, (c, pedido) in enumerate(zip(cuadros, pedidos)):
        borde = min(1.0, min(i, total - i) / 6)
        c["pos"]["Hips"] = c["pos"]["Hips"] - ARRIBA * baja[i] * sstep(borde)
        for l, q in pedido.items():
            if q["suelo"]:
                t = pies.clavado(q["base"], q["rumbo"], q["cabeceo"])
                if "deja" in q:
                    f = q["deja"]
                    lleva = dict(tobillo=t - f["tobillo"], rumbo=corto(q["rumbo"] - f["rumbo"]), cabeceo=q["cabeceo"] - f["cabeceo"], dedos=q["dedos"] - f["dedos"])
            else:
                G = rz(q["rumbo"]) @ rx(q["cabeceo"])
                t = q["base"] - G @ pies.base
                p = dict(tobillo=t, rumbo=q["rumbo"], cabeceo=q["cabeceo"])
                t = t + ARRIBA * (q["sube"] - pies.bajo(p))
                for f, w, aparte in q["ciclo"]:
                    if aparte:
                        f = {x: f[x] + lleva[x] for x in lleva}
                    t = t.lerp(f["tobillo"], w)
                    q["rumbo"] += corto(f["rumbo"] - q["rumbo"]) * w
                    q["cabeceo"] += (f["cabeceo"] - q["cabeceo"]) * w
                    q["dedos"] += (f["dedos"] - q["dedos"]) * w
                p = dict(tobillo=t, rumbo=q["rumbo"], cabeceo=q["cabeceo"])
                t = t + ARRIBA * max(0.0, -pies.bajo(p))
            falta = max(falta, pies.poner(c, l, t, q["rumbo"], q["cabeceo"], q["dedos"], q["bisagra"], q["canilla"], q["dobla"]))
            if suelta:
                w = peso[i]
                pesos = (1 - sstep(i / 4), sstep((i - suelta) / (n - suelta))) if l == clavado else (1 - w, w)
                pies.ladear(c, l, [pies.leer(marcos[i][x], l)["ladeo"] for x in (2, 3)], pesos)
    return cuadros, recorrido, falta
