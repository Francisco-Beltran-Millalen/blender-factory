"""Genera `barbarian_axe.glb`, sus marcadores y las medidas del hacha.

    python3 generar_hacha.py [--clips a,b]

Con `--clips` sólo mide esos y deja el juego como está.
"""
import json
import os
import sys

sys.dont_write_bytecode = True
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import numpy as np  # noqa: E402

import fichas_combos  # noqa: E402
import fuente  # noqa: E402
import hacha  # noqa: E402
import medir2  # noqa: E402
from fichas_hacha import ATAQUES, BASES, CLIPS  # noqa: E402
from glb import escribir  # noqa: E402
from libre import crear  # noqa: E402
from motor import Cuerpo, quat  # noqa: E402

JUEGO = os.environ.get("JUEGO", os.path.normpath(os.path.join(AQUI, "..", "..", "..", "combat-godot")))


def pistas(cuerpo, cuadros):
    out = {}
    for i in cuerpo.piel:
        T = np.array([loc[0][i] for loc in cuadros])
        S = np.array([loc[2][i] for loc in cuadros])
        R = np.array([quat(loc[1][i]) for loc in cuadros])
        for k in range(1, len(R)):
            if R[k] @ R[k - 1] < 0:
                R[k] = -R[k]
        out[i] = (T, R, S)
    return out


def main():
    if "--pisar" not in sys.argv:
        raise SystemExit("Sustituido por hacha_generar.py: este script pisaría barbarian_axe.glb con los clips viejos.")
    args = sys.argv[1:]
    solo = args[args.index("--clips") + 1].split(",") if "--clips" in args else None
    carpeta = os.path.join(JUEGO, "assets", "characters", "barbarian")
    salida = os.path.join(JUEGO, "work", "anim2")
    cuerpo = Cuerpo(os.path.join(carpeta, "barbarian.glb"))
    hacha.armar(cuerpo)
    todos = dict(BASES, **CLIPS)
    previas = {n: crear(cuerpo, CLIPS[c], todos).cuadros()[0][CLIPS[c]["marks"]["recover"]]
               for n, c in (("izquierda", "axe-light-left"), ("vertical", "axe-heavy-up"), ("derecha", "axe-light-right"))}
    combos = fichas_combos.clips_hacha({n: fuente.canales(cuerpo, x) for n, x in previas.items()})
    todos.update(combos)
    arma = hacha.medidas()
    anims, marcas, medidas, crudos = {}, {}, {}, {}
    for clip, ficha in dict(CLIPS, **combos).items():
        if solo and clip not in solo:
            continue
        a = crear(cuerpo, ficha, todos)
        cuadros, extra = a.cuadros()
        if clip in fichas_combos.PREVIOS:
            fuente.fundir(cuerpo, cuadros, previas[fichas_combos.PREVIOS[clip]], 10)
        m = dict(a.medir(cuadros, extra), cuadros=a.T, **medir2.medir(cuerpo, cuadros, a.f if not a.fuente else {}, arma))
        m["vaiven_max"] = round(max(np.degrees(e["v"].get("_vaiven" + l, 0)) for e in extra for l in ("Left", "Right")))
        m["mano_cm"] = medir2.mano_izquierda(cuerpo, cuadros)
        medidas[clip], crudos[clip] = m, cuadros
        anims[clip] = pistas(cuerpo, cuadros)
        if ficha.get("marks"):
            marcas[clip] = ficha["marks"]
        print(f"{clip:25} {a.T:3}c resb {m['resbalon_cm']:4.1f} mano {m['mano_cm']:4.1f} suela {m['suela_cm']:5.1f}@{m['suela_cuadro']:<3}"
              f"hoja {m['hoja_min_cm']:4.0f} tirón {m['tiron_cm']:4.1f} cabeza {m['cabeza_ms']:4.1f}m/s@{m['cabeza_en']} "
              f"cruce {m['cruce_cm']}@{m['cruce_en']} vaivén {m['vaiven_max']} {m.get('picos', '')}", flush=True)
    if solo:
        escribir(os.path.join(salida, "axe_prueba.glb"), cuerpo.glb, anims)
        for clip in solo:
            print(clip, json.dumps({k: medidas[clip].get(k) for k in ("velocidades", "a_1m_de_alto", "cabeza_al_frente")}))
        return
    empalmes = {"guardia_vs_" + c: round(medir2.guardia_exacta(cuerpo, crudos[c][0], crudos["axe-guard-loop"][0]), 2)
                for c in CLIPS if c.startswith("axe-") and not c.endswith("loop") and c != "axe-block-hit"}
    for hold, base, k in (("axe-heavy-up-hold-loop", "axe-heavy-up", 32), ("axe-heavy-spin-hold-loop", "axe-heavy-spin", 30),
                          ("axe-block-hold-loop", "axe-block", 20), ("axe-block-hold-loop", "axe-block-hit", 0)):
        empalmes[f"{hold}_vs_{base}@{k}"] = round(medir2.guardia_exacta(cuerpo, crudos[hold][0], crudos[base][k]), 2)
    empalmes["encadenar_cruce_cm"] = medir2.encadenar(cuerpo, crudos, marcas, ATAQUES, arma["largo"])
    escribir(os.path.join(carpeta, "barbarian_axe.glb"), cuerpo.glb, anims)
    with open(os.path.join(carpeta, "barbarian_axe_markers.json"), "w", encoding="utf-8") as fh:
        json.dump({"fps": 60, "clips": marcas}, fh)
    P, G = cuerpo.fk(crudos["axe-guard-loop"][0])
    origen, base, escala = hacha.en_la_mano(cuerpo, P, G)
    filo = [(origen + base @ np.array([0, y, hacha.FILO[2]])) / escala for y in hacha.FILO[:2]]
    info = dict(origen=(origen / escala).tolist(), base_columnas=base.T.tolist(), euler_yxz_grados=euler(base),
                cuaternion_xyzw=quat(base).tolist(), escala_hueso=escala.tolist(), filo_en_hueso=[p.tolist() for p in filo])
    with open(os.path.join(salida, "hacha_info.json"), "w", encoding="utf-8") as fh:
        json.dump(info, fh, indent=1)
    with open(os.path.join(salida, "hacha_medidas.json"), "w", encoding="utf-8") as fh:
        json.dump(dict(clips=medidas, empalmes=empalmes), fh, indent=1)
    print(json.dumps(empalmes))
    print(json.dumps(info))


def euler(R):
    x = np.arcsin(np.clip(-R[1, 2], -1, 1))
    y = np.arctan2(R[0, 2], R[2, 2])
    z = np.arctan2(R[1, 0], R[1, 1])
    return np.degrees([x, y, z]).round(2).tolist()


main()
