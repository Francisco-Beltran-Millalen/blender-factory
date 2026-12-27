"""Medidas de un clip del hacha, leídas de la pose ya armada (cinemática directa)."""
import numpy as np

from hacha_agarre import orto
from motor import LADOS, norm


def medir(c, agarre, anim):
    h = anim.hechos
    locs, datos = h["locs"], h["datos"]
    out = dict(puno_cm=0.0, doblez={l: 0.0 for l in LADOS}, torsion={l: 0.0 for l in LADOS}, donde={},
               resbalon_cm=0.0, suela_cm=900.0, cruce_cm=900.0, cabeza_ms=0.0, filo_min_cm=900.0, salto_cm=0.0)
    anclas, antes = {}, None
    reposo_izq = None
    for t, loc in enumerate(locs):
        P, G = c.fk(loc)
        d = datos[t]
        Hl = orto(G[c.n["LeftHand"]])
        if reposo_izq is None:
            reposo_izq = Hl.T @ d["W"], Hl.T @ (d["gl"] - P[c.n["LeftHand"]])
        W = Hl @ reposo_izq[0]
        gl = P[c.n["LeftHand"]] + Hl @ reposo_izq[1]
        eje_ = W[:, 2]
        for l in LADOS:
            H = orto(G[c.n[l + "Hand"]])
            centro = P[c.n[l + "Hand"]] + H @ agarre.puno[l] - gl
            fuera = float(np.linalg.norm(centro - eje_ * (centro @ eje_))) * 100
            out["puno_cm"] = max(out["puno_cm"], fuera)
            for n in ("doblez", "torsion"):
                v = abs(float(d["manos"][l][n]))
                if v > out[n][l]:
                    out[n][l] = v
                    out["donde"][n + l] = t
        for l in LADOS:
            quieto = hasattr(anim, "pie") and not anim.pie(l, t)[3] and not anim.f.get("aire")
            if quieto:
                bola = P[c.n[l + "Toes"]][[0, 2]]
                anclas.setdefault(l, bola)
                out["resbalon_cm"] = max(out["resbalon_cm"], float(np.linalg.norm(bola - anclas[l])) * 100)
            else:
                anclas.pop(l, None)
        out["suela_cm"] = min(out["suela_cm"], float(c.piel_en(P, G, c.pies_verts)[:, 1].min()) * 100)
        cabeza = gl + eje_ * 1.0
        out["filo_min_cm"] = min(out["filo_min_cm"], float((cabeza + W[:, 1] * .24)[1]) * 100)
        for a, b, r in h["torsos"][t].capsulas:
            for u in np.linspace(-.08, 1.05, 30):
                p = gl + eje_ * u - a
                v = b - a
                s = np.clip(p @ v / (v @ v), 0, 1)
                cerca = (float(np.linalg.norm(p - v * s)) - r) * 100
                if cerca < out["cruce_cm"]:
                    out["cruce_cm"] = cerca
                    out["donde"]["cruce"] = t
        if antes is not None:
            v = float(np.linalg.norm(cabeza - antes[0])) * 60
            if v > out["cabeza_ms"]:
                out["cabeza_ms"] = v
                out["donde"]["cabeza"] = t
            salto = float(np.linalg.norm(P[c.piel] - antes[1], axis=1).max()) * 100
            if salto > out["salto_cm"]:
                out["salto_cm"] = salto
                out["donde"]["salto"] = t
        antes = cabeza, P[c.piel]
    root = [float(v["root"][2]) for v in h["canales"]]
    out["avance_m"] = root[-1] - root[0]
    return out


def linea(nombre, T, m):
    d, t = m["doblez"], m["torsion"]
    return (f"{nombre:24} {T:3}c puño {m['puno_cm']:4.1f} doblez I{d['Left']:3.0f} D{d['Right']:3.0f} torsión I{t['Left']:3.0f} D{t['Right']:3.0f} "
            f"resb {m['resbalon_cm']:4.1f} suela {m['suela_cm']:5.1f} cruce {m['cruce_cm']:5.1f} filo {m['filo_min_cm']:5.0f} "
            f"cabeza {m['cabeza_ms']:4.1f}m/s salto {m['salto_cm']:4.1f} avanza {m['avance_m']:.2f} {m['donde']}")
