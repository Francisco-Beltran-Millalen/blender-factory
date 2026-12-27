import csv
import json
import statistics
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCES = {
    "male": "https://tools.openlab.psu.edu/publicData/ANSUR_II_MALE_Public.csv",
    "female": "https://tools.openlab.psu.edu/publicData/ANSUR_II_FEMALE_Public.csv",
}
MEASURES = [
    "acromialheight",
    "acromionradialelength",
    "axillaheight",
    "biacromialbreadth",
    "bicepscircumferenceflexed",
    "bicristalbreadth",
    "bideltoidbreadth",
    "buttockdepth",
    "buttockheight",
    "cervicaleheight",
    "chestbreadth",
    "chestcircumference",
    "waistcircumference",
    "chestdepth",
    "chestheight",
    "crotchheight",
    "forearmcircumferenceflexed",
    "hipbreadth",
    "iliocristaleheight",
    "kneeheightmidpatella",
    "lateralmalleolusheight",
    "neckcircumference",
    "neckcircumferencebase",
    "radialestylionlength",
    "suprasternaleheight",
    "tenthribheight",
    "trochanterionheight",
    "interscyei",
    "interscyeii",
    "waistbreadth",
    "waistdepth",
    "waistheightomphalion",
    "wristcircumference",
    "wristheight",
    "balloffootcircumference",
    "balloffootlength",
    "bimalleolarbreadth",
    "bizygomaticbreadth",
    "earlength",
    "footbreadthhorizontal",
    "footlength",
    "handbreadth",
    "handcircumference",
    "handlength",
    "headbreadth",
    "headcircumference",
    "headlength",
    "heelbreadth",
    "anklecircumference",
    "interpupillarybreadth",
    "mentonsellionlength",
    "palmlength",
    "tragiontopofhead",
]


NORMAL_BMI = [18.5, 25.0]
TENTHS_OF_MM = {"interpupillarybreadth"}


def bmi(row):
    return float(row["weightkg"]) / 10 / (float(row["stature"]) / 1000) ** 2


def load(path):
    with open(path, encoding="latin-1") as handle:
        return list(csv.DictReader(handle))


def main():
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "work" / "ansur2"
    cache.mkdir(parents=True, exist_ok=True)
    rows = {}
    for sex, url in SOURCES.items():
        path = cache / url.rsplit("/", 1)[1]
        if not path.exists():
            urllib.request.urlretrieve(url, path)
        rows[sex] = load(path)
    normal = {sex: [row for row in data if NORMAL_BMI[0] <= bmi(row) < NORMAL_BMI[1]] for sex, data in rows.items()}
    ratios = {}
    for measure in MEASURES:
        entry = {}
        for suffix, groups in (("", rows), ("_normal_bmi", normal)):
            per_sex = {sex: statistics.mean(float(row[measure]) / (10 if measure in TENTHS_OF_MM else 1) / float(row["stature"]) for row in data) for sex, data in groups.items()}
            entry.update({f"male{suffix}": round(per_sex["male"], 5), f"female{suffix}": round(per_sex["female"], 5), f"androgynous{suffix}": round((per_sex["male"] + per_sex["female"]) / 2, 5)})
        ratios[measure] = entry
    payload = {
        "source": "ANSUR II public data (Gordon et al., 2014), U.S. Army anthropometric survey 2010-2012",
        "urls": SOURCES,
        "subjects": {sex: len(data) for sex, data in rows.items()},
        "subjects_normal_bmi": {sex: len(data) for sex, data in normal.items()},
        "normal_bmi_range": {"range": NORMAL_BMI, "source": "WHO adult BMI classification, normal weight 18.5-24.9 kg/m2; weightkg in ANSUR II is in tenths of kg"},
        "method": "per subject measure/stature, mean per sex; androgynous = mean of the male and female means; *_normal_bmi uses only subjects in the normal BMI range",
        "stature_mm": {sex: round(statistics.mean(float(row["stature"]) for row in data), 1) for sex, data in rows.items()},
        "ratios": ratios,
    }
    out = ROOT / "references" / "anthropometry" / "ansur2-ratios.json"
    out.write_text(json.dumps(payload, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
