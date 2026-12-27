"""Mide un golpe caminado: resbalón de cada pie en el mundo, vuelo, avance, pisada contra contacto, agarre y cruces."""
import numpy as np

from motor import LADOS, norm

CAPSULAS = (("Hips", "Neck", .15), ("Head", "Head", .11), ("LeftUpperLeg", "LeftLowerLeg", .085),
            ("RightUpperLeg", "RightLowerLeg", .085), ("LeftLowerLeg", "LeftFoot", .065), ("RightLowerLeg", "RightFoot", .065))


def al_segmento(p, a, b):
    ab = b - a
    u = 0.0 if ab @ ab < 1e-9 else float(np.clip((p - a) @ ab / (ab @ ab), 0, 1))
    return float(np.linalg.norm(p - a - ab * u))


def entre_segmentos(a, b, c, d):
    return min(al_segmento(a + (b - a) * u, c, d) for u in np.linspace(0, 1, 9))


def medir(andar, cuadros, estados, marca):
    c, s = andar.c, andar.s
    T = len(cuadros) - 1
    resbalon = {l: 0.0 for l in LADOS}
    vuelo = {l: 0.0 for l in LADOS}
    ancla = {l: None for l in LADOS}
    agarre, suelo_pie, suelo_hoja, cruce, piernas, dos_en_aire = 0.0, 9.0, 9.0, 9.0, 9.0, 0
    punta, avance = [], []
    r, i = c.n["RightHand"], c.n["LeftHand"]
    for t, loc in enumerate(cuadros):
        P, G = c.fk(loc)
        for l in LADOS:
            bola = P[c.n[l + "Toes"]]
            if not estados[t][l]["aire"] and estados[t][l]["p"] >= 0:
                if ancla[l] is None:
                    ancla[l] = bola.copy()
                resbalon[l] = max(resbalon[l], float(np.linalg.norm((bola - ancla[l])[[0, 2]])))
            else:
                ancla[l] = None
            if estados[t][l]["aire"]:
                vuelo[l] = max(vuelo[l], estados[t][l]["y"] * s)
        dos_en_aire += all(estados[t][l]["aire"] for l in LADOS)
        suelo_pie = min(suelo_pie, float(c.piel_en(P, G, c.pies_verts)[:, 1].min()))
        u, _, vt = np.linalg.svd(G[r])
        Rs = u @ vt @ c.mano_rel["Right"].T
        g = P[r] - Rs @ c.muneca["Right"]
        u, _, vt = np.linalg.svd(G[i])
        puno = P[i] + (u @ vt) @ andar.puno
        d = puno - g
        agarre = max(agarre, float(np.linalg.norm(d - (d @ Rs[:, 2]) * Rs[:, 2])), abs(float(d @ Rs[:, 2]) - andar.puno_z))
        hoja = c.espada_local @ Rs.T + g
        suelo_hoja = min(suelo_hoja, float(hoja[:, 1].min()))
        lejos = c.espada_local[:, 2].max()
        for z in np.linspace(.22 * s, lejos, 14):
            p = g + Rs[:, 2] * z
            for a, b, radio in CAPSULAS:
                alto = np.array([0, .1 * s if a == "Head" else 0, 0])
                cruce = min(cruce, al_segmento(p, P[c.n[a]], P[c.n[b]] + alto) - radio * s)
        for a, b in (("Foot", "LowerLeg"),):
            piernas = min(piernas, entre_segmentos(P[c.n["Left" + a]], P[c.n["Left" + b]], P[c.n["Right" + a]], P[c.n["Right" + b]]))
        piernas = min(piernas, entre_segmentos(P[c.n["LeftToes"]], P[c.n["LeftFoot"]], P[c.n["RightToes"]], P[c.n["RightFoot"]]))
        punta.append(float((g + Rs[:, 2] * lejos - P[c.n["Root"]])[2]))
        avance.append(float(P[c.n["Root"]][2]))
    out = dict(cuadros=T, avance_m=round(avance[-1] - avance[0], 2),
               resbalon_cm={l[0]: round(v * 100, 2) for l, v in resbalon.items()},
               vuelo_cm={l[0]: round(v * 100) for l, v in vuelo.items()}, agarre_cm=round(agarre * 100, 2),
               suela_cm=round(suelo_pie * 100, 1), hoja_suelo_cm=round(suelo_hoja * 100), hoja_cuerpo_cm=round(cruce * 100),
               entre_pies_cm=round(piernas * 100), ambos_en_aire=dos_en_aire)
    if "release" in marca:
        a, b = marca["release"], marca["recover"]
        out["release"], out["recover"] = a, b
        out["contacto"] = a + int(np.argmax(punta[a:b + 1]))
        pisadas = []
        for l in LADOS:
            pisadas += [(t, l[0]) for t in range(1, T + 1) if estados[t - 1][l]["aire"] and not estados[t][l]["aire"]]
        out["pisadas"] = [f"{l}{t}" for t, l in sorted(pisadas)]
    return out
