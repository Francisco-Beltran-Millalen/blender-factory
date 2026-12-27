"""Saca de Reznick et al. 2021 las curvas de una zancada humana, por velocidad, a `datos/marcha_reznick.json`.

    ~/.cache/gait-venv/bin/python -I generador/extraer_marcha.py

Fuera de Blender (necesita numpy y h5py). Lee `referencias/Reznick 2021 continuously varying locomotion/Normalized.mat`
(CC0, ver `referencias/README.md`). Por cada condición en plano (caminar a 0,8, 1 y 1,2 m/s; correr a 1,8 a 2,4 m/s):
- sólo las zancadas de la pierna izquierda, de talón a talón, para que pelvis y marcadores digan lo mismo;
- promedio por persona y después entre personas (cada persona pesa igual);
- 101 muestras de 0 a 1 del ciclo, desde que pisa el talón izquierdo.
Los ángulos son los de Vicon Plug-in Gait en grados: cadera y rodilla en flexión (+), tobillo en dorsiflexión (+),
pelvis absoluta (inclinación + hacia adelante, oblicuidad + con el lado izquierdo arriba, rotación + con el lado
izquierdo adelante). La pelvis en metros es el centro de los cuatro marcadores de pelvis menos su promedio (los
derechos vienen alineados al talón derecho y se corren medio ciclo para alinearlos al izquierdo): hacia
arriba, hacia adelante (en la cinta, adelante es +y) y hacia la izquierda (−x), sin la deriva lineal de la zancada. El despegue al caminar sale
de la fuerza vertical de la placa (cae bajo el 5 % de su máximo); al correr no hay placa y sale de cuando el marcador
de la punta sube 1 cm sobre su mínimo de apoyo (al caminar, los dos métodos difieren en ±3 % del ciclo).
"""
import hashlib
import json
import os

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "referencias", "Reznick 2021 continuously varying locomotion", "Normalized.mat")
OUT = os.path.join(HERE, "datos", "marcha_reznick.json")
CONDITIONS = {"Walk": ["s0x8", "s1", "s1x2"], "Run": ["s1x8", "s2x0", "s2x2", "s2x4"]}
SAMPLES = 101
LEFT = 1
PELVIS = ("LASI", "RASI", "LPSI", "RPSI")
OFF_FRACTION = 0.05
TOE_RISE_M = 0.01


def resample(curve):
    return np.interp(np.linspace(0.0, 1.0, SAMPLES), np.linspace(0.0, 1.0, len(curve)), curve)


def details(f, person):
    pd = f["Normalized"][person]["ParticipantDetails"]
    out = {}
    for i in range(pd.shape[1]):
        name = "".join(chr(int(x)) for x in f[pd[0, i]][()].flatten())
        out[name] = f[pd[1, i]][()].flatten()
    return out


def left_strides(cond):
    sd = cond["events"]["StrideDetails"][()]
    return sd[3] == LEFT, sd[2]


def angle(cond, name, axis, mask):
    a = cond["jointAngles"][name][()]
    return np.nanmean(a[mask, axis, :], axis=0)


def pelvis_center(cond):
    m = cond["markers"]
    parts = []
    for k in PELVIS:
        mean = np.nanmean(m[k][()][:, :3, :], axis=0)
        if k.startswith("R"):
            mean = np.roll(mean[:, :-1], (mean.shape[1] - 1) // 2, axis=1)
            mean = np.concatenate([mean, mean[:, :1]], axis=1)
        parts.append(mean)
    return np.mean(np.stack(parts), axis=0)


def toe_off_force(cond, mask):
    fz = np.nanmean(np.abs(cond["forceplates"]["Force"][()][mask, 2, :]), axis=0)
    off = np.where(fz < OFF_FRACTION * fz.max())[0]
    off = off[off > len(fz) * 0.3]
    return float(off[0] / (len(fz) - 1))


def toe_off_marker(cond):
    z = np.nanmean(cond["markers"]["LTOE"][()][:, 2, :], axis=0)
    up = np.where(z > z[: len(z) * 2 // 5].min() + TOE_RISE_M)[0]
    up = up[up > len(z) * 0.2]
    return float(up[0] / (len(z) - 1))


def person_curves(cond, mode):
    mask, durations = left_strides(cond)
    pc = pelvis_center(cond)
    up = pc[2]
    fwd = pc[1] - np.linspace(pc[1][0], pc[1][-1], len(pc[1]))
    left = -pc[0]
    return {
        "stride_s": float(np.nanmean(durations[mask]) / 100.0),
        "toe_off": toe_off_force(cond, mask) if mode == "Walk" else toe_off_marker(cond),
        "hip_flex": angle(cond, "HipAngles", 0, mask),
        "knee_flex": angle(cond, "KneeAngles", 0, mask),
        "ankle_dorsi": angle(cond, "AnkleAngles", 0, mask),
        "pelvis_tilt": angle(cond, "PelvisAngles", 0, mask),
        "pelvis_obliq": angle(cond, "PelvisAngles", 1, mask),
        "pelvis_rot": angle(cond, "PelvisAngles", 2, mask),
        "pelvis_up_m": up - up.mean(),
        "pelvis_fwd_m": fwd - fwd.mean(),
        "pelvis_left_m": left - left.mean(),
    }


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def extract():
    out = {
        "source": "Reznick, Embry, Neuman, Bolívar, Fey, Gregg (2021). Lower-limb kinematics and kinetics during "
                  "continuously varying human locomotion. Scientific Data 8:282, doi 10.1038/s41597-021-01057-9. "
                  "Normalized.mat, Figshare doi 10.6084/m9.figshare.14558184, CC0.",
        "source_sha256": sha256(SOURCE),
        "extractor": "generador/extraer_marcha.py",
        "samples": SAMPLES,
        "phase": "0 = pisa el talón izquierdo; 1 = vuelve a pisar",
        "conditions": {},
    }
    with h5py.File(SOURCE, "r") as f:
        people = sorted(k for k in f["Normalized"].keys() if k.startswith("AB"))
        legs = {}
        for p in people:
            d = details(f, p)
            legs[p] = float((d["LeftLegLength"][0] + d["RightLegLength"][0]) / 2000.0)
        for mode, speeds in CONDITIONS.items():
            for s in speeds:
                per, used = [], []
                for p in people:
                    node = f["Normalized"][p][mode]
                    if s not in node or "i0" not in node[s]:
                        continue
                    per.append(person_curves(node[s]["i0"], mode))
                    used.append(p)
                keys = [k for k in per[0] if k not in ("stride_s", "toe_off")]
                cond = {
                    "mode": mode.lower(),
                    "speed_m_s": float(s[1:].replace("x", ".")),
                    "people": used,
                    "leg_length_m": round(float(np.mean([legs[p] for p in used])), 4),
                    "stride_s": round(float(np.mean([c["stride_s"] for c in per])), 4),
                    "toe_off": round(float(np.mean([c["toe_off"] for c in per])), 4),
                    "toe_off_from": "fuerza vertical" if mode == "Walk" else "marcador LTOE",
                }
                for k in keys:
                    mean = resample(np.mean([c[k] for c in per], axis=0))
                    digits = 5 if k.endswith("_m") else 2
                    cond[k] = [round(float(v), digits) for v in mean]
                out["conditions"][mode.lower() + "_" + s] = cond
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    return {k: (v["speed_m_s"], v["stride_s"], v["toe_off"], len(v["people"])) for k, v in out["conditions"].items()}


if __name__ == "__main__":
    print(extract())
