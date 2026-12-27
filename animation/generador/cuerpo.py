"""Lee la ontología del cuerpo (`cuerpo.toml`: ahí están las reglas y ahí se cambian) y la deja lista para
`revisar_cuerpo.py`. Sin Blender."""
import os
import tomllib

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cuerpo.toml"), "rb") as _fh:
    CUERPO = tomllib.load(_fh)

ARTICULACIONES = {nombre: datos for nombre, datos in CUERPO.items() if "padre" in datos}

# (articulación, movimiento): (mínimo, máximo, lado negativo, lado positivo, fuente). `None`: ese lado no se revisa
RANGOS = {(nombre, movimiento): (*(None if v == "libre" else float(v) for v in m["rango"]), *m["lados"], m["fuente"])
          for nombre, datos in ARTICULACIONES.items() for movimiento, m in datos.items()
          if isinstance(m, dict) and "rango" in m}

for _nombre, _datos in ARTICULACIONES.items():
    if _datos["padre"] != "pelvis" and _datos["padre"] not in ARTICULACIONES:
        raise ValueError("cuerpo.toml: el padre de %s no existe: %s" % (_nombre, _datos["padre"]))
for _clave, _rango in RANGOS.items():
    if _rango[4] not in CUERPO["fuentes"]:
        raise ValueError("cuerpo.toml: %s no dice de dónde sale: %s" % (" ".join(_clave), _rango[4]))

BRAZO = {k.upper(): float(v) for k, v in CUERPO["hombro"]["direccion"].items()}
TOLERANCIA = float(CUERPO["revision"]["tolerancia"])
SALTO = float(CUERPO["revision"]["salto"])
DOBLADA = float(CUERPO["revision"]["doblada"])
ROTACION_HASTA = float(CUERPO["revision"]["rotacion_hasta"])
ESLABONES = CUERPO["golpe"]["eslabones"]
GOLPES = CUERPO["golpe"]["clips"]
CADERA_MINIMA = CUERPO["golpe"]["cadera_minima"]
CADERA_TARDE = CUERPO["golpe"]["cadera_tarde"]

# Los huesos del esqueleto del juego que hacen falta para medir
HUESOS = ["Hips", "Spine", "Chest", "Neck", "Head"] + [
    lado + hueso for lado in ("Left", "Right")
    for hueso in ("Shoulder", "UpperArm", "LowerArm", "Hand", "UpperLeg", "LowerLeg", "Foot", "Toes")]
