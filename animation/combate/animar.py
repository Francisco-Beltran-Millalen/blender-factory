"""Convierte una ficha (pocas poses clave) en cuadros para un cuerpo y los mide."""
import numpy as np

from motor import LADOS, SIGNO, angulo, dos_huesos, eje, entre, giro, marco, mat, norm, quat, slerp

CURVAS = {
    "lin": lambda u: u,
    "io": lambda u: u * u * (3 - 2 * u),
    "soft": lambda u: u * u * u * (u * (6 * u - 15) + 10),
    "in": lambda u: u ** 2.2,
    "out": lambda u: 1 - (1 - u) ** 2.4,
    "snap": lambda u: u ** 3,
}
NEUTRO = {"root": (0, 0), "hips": (0, 0, 0), "hrot": (0, 0, 0), "spine": (0, 0, 0), "chest": (0, 0, 0), "head": (0, 0, 0),
          "hf": (.15,), "lf": (0, 0, 0), "rf": (0, 0, 0), "lfp": (0,), "rfp": (0,), "lfy": (0,), "rfy": (0,),
          "kl": (0, 0, 1), "kr": (0, 0, 1), "kw": (0,), "lh": (.3, -1, .2), "lhw": (0,), "lhf": (0, -1, 0), "lhn": (-1, 0, 0),
          "ground": (0,), "sword": None, "el": None, "er": None}
RETRASO = {"hips": 3, "hrot": 3, "spine": 2, "chest": 1}
CODO_EXTRA = np.array([.45, -.25, -.15])


class Animador:
    def __init__(self, cuerpo, ficha):
        self.c, self.f = cuerpo, ficha
        self.T = ficha["dur"]
        self.partes = []
        for p in ficha["parts"]:
            base = self.base(p.get("base", "guardia"))
            self.partes.append(dict(p, base=base))
        for p in self.partes:
            self.resolver_claves(p)

    def base(self, nombre):
        c = self.c
        loc = c.aire if nombre == "aire" else c.guardia
        loc = tuple(x.copy() for x in loc)
        loc[0][c.n["Root"]] = c.guardia[0][c.n["Root"]]
        P, G = c.fk(loc)
        u = {}
        for nm, i in c.n.items():
            a, _, vt = np.linalg.svd(G[i])
            u[nm] = a @ vt
        return {"loc": loc, "P": {nm: P[i] for nm, i in c.n.items()}, "G": u, "aire": nombre == "aire",
                "cq": u["Chest"] @ c.Gg[c.n["Chest"]].T}

    def resolver_claves(self, parte):
        estado = dict(NEUTRO)
        claves = []
        previo = None
        for k in parte["keys"]:
            if k.get("guard"):
                estado = dict(NEUTRO, root=estado["root"])
            estado.update({n: (tuple(np.atleast_1d(v)) if n not in ("sword", "el", "er") else v)
                           for n, v in k.items() if n not in ("f", "c", "guard")})
            valores = {n: np.array(v, float) for n, v in estado.items() if n not in ("sword", "el", "er")}
            clave = {"f": k["f"], "c": k.get("c", "io"), "v": valores}
            self.espada_clave(parte, clave, estado, previo)
            claves.append(clave)
            previo = clave
        parte["claves"] = claves

    def espada_clave(self, parte, clave, estado, previo):
        c, base, v = self.c, parte["base"], clave["v"]
        mundo = parte.get("sword", "pecho") == "mundo"
        loc, info = self.torso(parte, v)
        O, Qc = info["hombros"], info["Qc"]
        grip_g = (c.empunadura - (c.Pg[c.n["LeftUpperArm"]] + c.Pg[c.n["RightUpperArm"]]) / 2) / c.brazo
        spec = estado["sword"]
        polos = [self.polo_codo(parte, l, estado["el" if l == "Left" else "er"], spec is None) for l in LADOS]
        v["el"], v["er"] = polos
        libre = v["lhw"][0] > .5
        if spec is None:
            p = c.empunadura / c.brazo if mundo else grip_g
            Rs = c.Rs.copy()
        else:
            p = np.array(spec[0], float)
            d = norm(np.array(spec[1], float))
            pista = norm(np.array(spec[2], float)) if len(spec) > 2 and spec[2] is not None else None
            R0 = entre(c.Rs[:, 2], d) @ c.Rs
            F = np.eye(3) if mundo else Qc
            origen = np.array([v["root"][0], 0, v["root"][1]]) * c.pierna if mundo else O
            mejor = None
            for a in range(0, 360, 4):
                Rs_ = eje(d, a) @ R0
                W = F @ Rs_
                g = origen + F @ (p * c.brazo)
                nota = 0.0
                for i, l in enumerate(LADOS):
                    if l == "Left" and libre:
                        continue
                    r = self.brazo_ik(loc, l, g + W @ c.muneca[l], W @ c.mano_rel[l], F @ v["el" if l == "Left" else "er"], Qc)
                    nota += r["vaiven"] ** 2 + .25 * r["torsion"] ** 2 + 40 * max(0, r["falta"]) / c.brazo
                if pista is not None:
                    nota += 2.5 * (1 - abs(float(Rs_[:, 1] @ pista)))
                if previo is not None:
                    nota += .35 * angulo(previo["Rs"], Rs_) ** 2
                if mejor is None or nota < mejor[0]:
                    mejor = (nota, Rs_)
            Rs = mejor[1]
        v["sp"] = np.array(p)
        clave["Rs"] = Rs
        clave["q"] = quat(Rs)

    def polo_codo(self, parte, lado, pedido, es_guardia):
        c = self.c
        if pedido is not None:
            return norm(np.array([pedido[0] * SIGNO[lado], pedido[1], pedido[2]], float))
        s, e, w = (c.Pg[c.n[lado + k]] for k in ("UpperArm", "LowerArm", "Hand"))
        u = norm(w - s)
        g = norm((e - s) - ((e - s) @ u) * u)
        if es_guardia:
            return g
        return norm(g + CODO_EXTRA * [SIGNO[lado], 1, 1])

    def torso(self, parte, v):
        c, base = self.c, parte["base"]
        loc = tuple(x.copy() for x in base["loc"])
        G, P = base["G"], base["P"]
        raiz = np.array([v["root"][0], 0, v["root"][1]]) * c.pierna
        c.poner_pos(loc, "Root", P["Root"] + raiz)
        Dh = giro(v["hrot"])
        Ds = Dh @ giro(v["spine"])
        Dc = Ds @ giro(v["chest"])
        Dcab = mat(slerp(np.array([0, 0, 0, 1.0]), quat(Dc), v["hf"][0])) @ giro(v["head"])
        Dcue = mat(slerp(quat(Dc), quat(Dcab), .5))
        c.poner_rot(loc, "Hips", Dh @ G["Hips"])
        c.poner_pos(loc, "Hips", P["Hips"] + raiz + v["hips"] * c.pierna)
        for nm, D in (("Spine", Ds), ("Chest", Dc), ("Neck", Dcue), ("Head", Dcab)):
            c.poner_rot(loc, nm, D @ G[nm])
        O = (c.pos(loc, "LeftUpperArm") + c.pos(loc, "RightUpperArm")) / 2
        Qc = c.rot(loc, "Chest") @ c.Gg[c.n["Chest"]].T
        return loc, {"hombros": O, "Qc": Qc, "raiz": raiz, "Dh": Dh}

    def brazo_ik(self, loc, lado, muneca, H, polo, Qc, poner=False):
        c = self.c
        a, b = c.largo[lado + "brazo"]
        clav = c.n[lado + "Shoulder"]
        Cg = c.Pg[clav]
        dg = c.Gg[c.n["Chest"]].T @ (c.Pg[c.n[lado + "Hand"]] - Cg)
        ahora = c.rot(loc, "Chest").T @ (muneca - c.pos(loc, lado + "Shoulder"))
        R = entre(dg, ahora)
        parcial = mat(slerp(np.array([0, 0, 0, 1.0]), quat(R), min(.28, np.radians(22) / max(angulo(np.eye(3), R), 1e-3))))
        cg = c.Gg[c.n["Chest"]]
        c.poner_rot(loc, lado + "Shoulder", c.rot(loc, "Chest") @ parcial @ cg.T @ c.Gg[clav])
        S = c.pos(loc, lado + "UpperArm")
        codo, mano = dos_huesos(S, muneca, a, b, polo)

        def guia(S_, E_, W_):
            u = norm(W_ - S_)
            p = (E_ - S_) - ((E_ - S_) @ u) * u
            return norm(np.cross(p, u))

        Sg, Eg, Wg = (c.Pg[c.n[lado + k]] for k in ("UpperArm", "LowerArm", "Hand"))
        ng, n = guia(Sg, Eg, Wg), guia(S, codo, mano)
        Gs, Ge, Gw = (c.Gg[c.n[lado + k]] for k in ("UpperArm", "LowerArm", "Hand"))
        alto = marco(codo - S, n) @ marco(Eg - Sg, ng).T @ Gs
        bajo = marco(mano - codo, n) @ marco(Wg - Eg, ng).T @ Ge
        d = norm(mano - codo)
        H0 = bajo @ Ge.T @ Gw
        q = quat(H @ H0.T)
        if q[3] < 0:
            q = -q
        tors = 2 * np.arctan2(q[:3] @ d, q[3])
        giro_ = eje(d, np.degrees(tors))
        vaiven = angulo(giro_ @ H0, H)
        if poner:
            c.poner_rot(loc, lado + "UpperArm", alto)
            c.poner_rot(loc, lado + "LowerArm", eje(d, np.degrees(tors) * .55) @ bajo)
            c.poner_rot(loc, lado + "Hand", H)
        return {"vaiven": vaiven, "torsion": tors, "falta": float(np.linalg.norm(muneca - S) - (a + b) * .985)}

    def parte_de(self, t):
        return [p for p in self.partes if p["keys"][0]["f"] <= t][-1]

    def muestra(self, parte, canal, t):
        claves = parte["claves"]
        if t <= claves[0]["f"]:
            a = b = claves[0]
            u = 0
        elif t >= claves[-1]["f"]:
            a = b = claves[-1]
            u = 0
        else:
            i = next(i for i in range(len(claves) - 1) if claves[i]["f"] <= t < claves[i + 1]["f"])
            a, b = claves[i], claves[i + 1]
            u = CURVAS[b["c"]]((t - a["f"]) / (b["f"] - a["f"]))
        if canal == "q":
            return mat(slerp(a["q"], b["q"], u))
        return a["v"][canal] + (b["v"][canal] - a["v"][canal]) * u

    def estado(self, t):
        parte = self.parte_de(t)
        ini, fin = parte["keys"][0]["f"], parte["keys"][-1]["f"]
        peso = max(0.0, min(1.0, (t - ini) / 5, (fin - t) / 9)) if self.f.get("lead", True) else 0
        v = {}
        for canal in parte["claves"][0]["v"]:
            v[canal] = self.muestra(parte, canal, min(t + RETRASO.get(canal, 0) * peso, fin))
        return parte, v, self.muestra(parte, "q", t)

    def pie(self, parte, v, lado, t, raiz):
        c, base = self.c, parte["base"]
        s = lado[0].lower()
        P, G = base["P"], base["G"]
        yaw, cab, apoyado = v[s + "fy"][0], v[s + "fp"][0], not base["aire"]
        if parte.get("feet", "steps") == "steps":
            antes = np.zeros(5)
            off, y, moviendo = antes, 0.0, False
            for paso in self.f.get("steps", []):
                l, t0, t1, x, z, giro_, alto, *arco = paso
                if l != lado or t < t0:
                    continue
                nuevo = np.array([x, 0, z, giro_, arco[0] if arco else antes[4]], float)
                if t >= t1:
                    antes = off = nuevo
                    continue
                u = (t - t0) / (t1 - t0)
                off = antes + (nuevo - antes) * CURVAS["io"](u)
                y = alto * np.sin(np.pi * u) ** .8
                moviendo = True
            if off[4] % 360:
                eje_ = P["Hips"][[0, 2]] / c.pierna + self.f["eje_giro"]
                sitio = P[lado + "Foot"][[0, 2]] / c.pierna + off[[0, 2]] - eje_
                a = np.radians(off[4])
                sitio = eje_ + np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]) @ sitio
                off = off.copy()
                off[[0, 2]] = sitio - P[lado + "Foot"][[0, 2]] / c.pierna
            tobillo = P[lado + "Foot"] + np.array([off[0], y, off[2]]) * c.pierna
            yaw += off[3]
            apoyado = apoyado and not moviendo
        else:
            tobillo = P[lado + "Foot"] + raiz + v[s + "f"] * c.pierna
            apoyado = False
        Y = giro((yaw, 0, 0))
        bola = tobillo + Y @ (P[lado + "Toes"] - P[lado + "Foot"])
        Rp = eje(Y @ np.array([1.0, 0, 0]), cab)
        w_tobillo = 1.0 if base["aire"] else float(v["ground"][0])
        pivote = bola + (tobillo - bola) * w_tobillo
        tobillo = pivote + Rp @ (tobillo - pivote)
        Gp = Rp @ Y @ G[lado + "Foot"]
        alto = 0.0 if apoyado else float(np.clip((bola[1] - P[lado + "Toes"][1]) / .07, 0, 1))
        alto = 1.0 if base["aire"] else alto
        Gd = mat(slerp(quat(Y), quat(Rp @ Y), alto)) @ G[lado + "Toes"]
        return {"tobillo": tobillo, "G": Gp, "dedos": Gd, "yaw": yaw, "apoyado": apoyado, "bola": bola}

    def caida_cadera(self, loc, pies):
        c, d = self.c, 0.0
        for l in LADOS:
            a, b = c.largo[l + "pierna"]
            L = (a + b) * .985
            H = c.pos(loc, l + "UpperLeg")
            r = H - pies[l]["tobillo"]
            if np.linalg.norm(r) > L:
                h = np.hypot(r[0], r[2])
                d = max(d, r[1] - np.sqrt(max(L * L - h * h, (.55 * L) ** 2)))
        return d

    def cuadros(self):
        c = self.c
        previos = []
        for t in range(self.T + 1):
            parte, v, Rs = self.estado(t)
            loc, info = self.torso(parte, v)
            pies = {l: self.pie(parte, v, l, t, info["raiz"]) for l in LADOS}
            caida = self.caida_cadera(loc, pies) if parte.get("feet", "steps") == "steps" else 0.0
            previos.append((parte, v, Rs, loc, info, pies, caida))
        baja = np.array([p[6] for p in previos])
        ancho = np.array([baja[max(0, i - 3):i + 4].max() for i in range(len(baja))])
        nucleo = np.array([1, 3, 4, 3, 1]) / 12
        suave = np.maximum(np.convolve(np.pad(ancho, 2, mode="edge"), nucleo, "valid"), baja)
        for k in (0, -1):
            suave[k] = baja[k]
        salida, extra = [], []
        for t, (parte, v, Rs, loc, info, pies, _) in enumerate(previos):
            Hp = c.pos(loc, "Hips")
            c.poner_pos(loc, "Hips", Hp - [0, suave[t], 0])
            O = info["hombros"] - [0, suave[t], 0]
            self.piernas(parte, v, loc, info, pies)
            tira = self.brazos(parte, v, Rs, loc, info, O)
            salida.append(loc)
            extra.append({"v": v, "pies": pies, "tira": tira, "suelo": not parte["base"]["aire"]})
        self.contacto(salida, extra)
        for loc in salida:
            c.aplicar_ayudas(loc)
        return salida, extra

    def piernas(self, parte, v, loc, info, pies):
        c, base = self.c, parte["base"]
        for l in LADOS:
            a, b = c.largo[l + "pierna"]
            p = pies[l]
            H = c.pos(loc, l + "UpperLeg")
            Hb, Kb, Ab = (base["P"][l + k] for k in ("UpperLeg", "LowerLeg", "Foot"))
            u = norm(Ab - Hb)
            fuera = (Kb - Hb) - ((Kb - Hb) @ u) * u
            recta = float(np.clip(1 - np.linalg.norm(fuera) / .015, 0, 1))
            polo = norm(norm(fuera) + np.array([0, 0, 1.0]) * recta)
            giro_ = giro(((v["hrot"][0] + p["yaw"]) / 2, 0, 0))
            polo = giro_ @ polo
            w = v["kw"][0]
            if w > 0:
                polo = norm(polo * (1 - w) + norm(v["k" + l[0].lower()]) * w)
            rodilla, tob = dos_huesos(H, p["tobillo"], a, b, polo)

            def guia(H_, K_, A_):
                u_ = norm(A_ - H_)
                q = (K_ - H_) - ((K_ - H_) @ u_) * u_
                return norm(np.cross(q, u_))

            ng, n = guia(Hb, Kb, Ab), guia(H, rodilla, tob)
            for hueso, nuevo, viejo in (("UpperLeg", rodilla - H, Kb - Hb), ("LowerLeg", tob - rodilla, Ab - Kb)):
                c.poner_rot(loc, l + hueso, marco(nuevo, n) @ marco(viejo, ng).T @ base["G"][l + hueso])
            c.poner_rot(loc, l + "Foot", p["G"])
            c.poner_rot(loc, l + "Toes", p["dedos"])

    def brazos(self, parte, v, Rs, loc, info, O):
        c = self.c
        mundo = parte.get("sword", "pecho") == "mundo"
        F = np.eye(3) if mundo else info["Qc"]
        g = (info["raiz"] if mundo else O) + F @ (v["sp"] * c.brazo)
        W = F @ Rs
        libre = v["lhw"][0]
        inicial = g.copy()
        for _ in range(14):
            movido = 0.0
            for l in LADOS:
                if l == "Left" and libre > .02:
                    continue
                a, b = c.largo[l + "brazo"]
                S = c.pos(loc, l + "UpperArm")
                r = g + W @ c.muneca[l] - S
                d = np.linalg.norm(r)
                en_guardia = c.dist(l + "UpperArm", l + "Hand")
                lim = np.clip(d, min((a + b) * .36, en_guardia * .98), max((a + b) * .975, en_guardia * 1.01))
                if abs(d - lim) > 1e-4:
                    g += norm(r) * (lim - d)
                    movido += abs(d - lim)
            if movido < 1e-4:
                break
        for l in LADOS:
            muneca, H = g + W @ c.muneca[l], W @ c.mano_rel[l]
            polo = F @ v["el" if l == "Left" else "er"]
            if l == "Left" and libre > 0:
                otra = info["raiz"] + v["lh"] * c.brazo
                muneca = muneca + (otra - muneca) * libre
                H = mat(slerp(quat(H), quat(self.mano_libre(v["lhf"], v["lhn"])), libre))
                polo = norm(polo * (1 - libre) + np.array([1, .3, -.3]) * libre)
                for nm, i in c.n.items():
                    if nm.startswith("Left") and nm.endswith(("Proximal", "Intermediate", "Distal", "Metacarpal")):
                        loc[1][i] = mat(slerp(quat(c.guardia[1][i]), quat(c.reposo[1][i]), libre * .8))
            self.brazo_ik(loc, l, muneca, H, polo, info["Qc"], poner=True)
        return float(np.linalg.norm(g - inicial))

    def mano_libre(self, dedos, palma):
        c = self.c
        i = c.n["LeftHand"]
        Gr = c.Grep[i]
        d0 = norm(Gr[:, 1])
        n0 = norm(np.array([-1.0, -1.0, 0]))
        n0 = norm(n0 - (n0 @ d0) * d0)
        d = norm(dedos)
        n = norm(palma - (palma @ d) * d)
        return marco(d, n) @ marco(d0, n0).T @ Gr

    def contacto(self, salida, extra):
        c = self.c
        dy = np.zeros(len(salida))
        for t, loc in enumerate(salida):
            w = extra[t]["v"]["ground"][0]
            if w > 0:
                P, G = c.fk(loc)
                dy[t] = -c.piel_en(P, G, c.cuerpo_verts)[:, 1].min() * w
        if not np.any(dy):
            return
        suave = np.convolve(np.pad(dy, 2, mode="edge"), np.array([1, 2, 3, 2, 1]) / 9, "valid")
        for t, loc in enumerate(salida):
            c.poner_pos(loc, "Hips", c.pos(loc, "Hips") + [0, suave[t], 0])

    def medir(self, salida, extra):
        c = self.c
        resbalon, mano, suela, salto, gira = 0.0, 0.0, 900.0, (0.0, "", 0), (0.0, "", 0)
        cuando = 0
        anclas = {l: None for l in LADOS}
        previo = None
        cortes = self.f.get("cortes", [])
        huesos = [(nm, i) for nm, i in c.n.items() if i in c.piel and not any(k in nm for k in ("Fix", "Half", "Skirt", "Ear", "Distal", "Intermediate", "Proximal", "Metacarpal"))]
        punta_min, hoja_baja = 9.0, 9.0
        for t, loc in enumerate(salida):
            P, G = c.fk(loc)
            for l in LADOS:
                if extra[t]["pies"][l]["apoyado"]:
                    bola = P[c.n[l + "Toes"]]
                    if anclas[l] is None:
                        anclas[l] = bola.copy()
                    resbalon = max(resbalon, float(np.linalg.norm((bola - anclas[l])[[0, 2]])))
                else:
                    anclas[l] = None
            r = c.n["RightHand"]
            u, _, vt = np.linalg.svd(G[r])
            Rs = u @ vt @ c.mano_rel["Right"].T
            g = P[r] - Rs @ c.muneca["Right"]
            if extra[t]["v"]["lhw"][0] < .02:
                mano = max(mano, float(np.linalg.norm(P[c.n["LeftHand"]] - (g + Rs @ c.muneca["Left"]))))
            if extra[t]["suelo"]:
                hoja_baja = min(hoja_baja, float((c.espada_local @ Rs.T + g)[:, 1].min()))
            if extra[t]["suelo"]:
                baja_pie = float(c.piel_en(P, G, c.pies_verts)[:, 1].min()) * 100
                if baja_pie < suela:
                    suela, cuando = baja_pie, t
            if previo is not None and t not in cortes:
                for nm, i in huesos:
                    d = float(np.linalg.norm(P[i] - previo[0][i]))
                    if d > salto[0]:
                        salto = (d, nm, t)
                    a = G[i][:, 1] / np.linalg.norm(G[i][:, 1])
                    b = previo[1][i][:, 1] / np.linalg.norm(previo[1][i][:, 1])
                    ang = float(np.degrees(np.arccos(np.clip(a @ b, -1, 1))))
                    if ang > gira[0]:
                        gira = (ang, nm, t)
            previo = (P, G)
        return {"resbalon_cm": resbalon * 100, "mano_cm": mano * 100, "suela_cm": suela, "suela_cuadro": cuando, "hoja_min_cm": hoja_baja * 100,
                "salto": f"{salto[0] * 100:.1f}cm {salto[1]}@{salto[2]}", "giro": f"{gira[0]:.0f}° {gira[1]}@{gira[2]}",
                "tiron_cm": max(e["tira"] for e in extra) * 100}
