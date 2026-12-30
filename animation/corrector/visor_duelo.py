"""Muestra en el visor de duelo-godot los borradores de espada larga, junto al clip de siempre. Es sólo para mirar: aprobar es otra cosa.

    python3 corrector/visor_duelo.py        (lo llama el addon, y después `visor_duelo.sh`)

Escribe en el juego el envío `duelo-longsword` con los borradores agregados y una ficha por borrador en `data/trials/`. Para sacarlos:
`clips/clips.py enviar duelo-longsword --si`, y borrar sus fichas.
"""
import glob
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
TALLER = os.path.dirname(AQUI)
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(TALLER, "clips"))
from clips import FPS, Cuerpo, corto, escribir_json, leer_npz  # noqa: E402

JUEGO = os.environ.get("DUELO", os.path.normpath(os.path.join(TALLER, "..", "..", "duelo-godot")))
PREFIJO = "longsword-"
RANURAS = {"up": 0, "right": 1, "down": 2, "left": 3, "counter_slash": 1, "right_to_left": 3, "left_to_right": 1}
ENCADENA = {"right_to_left": 1, "left_to_right": 3}


def uid(ruta):
    with open(ruta, encoding="utf-8") as fh:
        return re.search(r"uid://\w+", fh.read()).group(0)


def lista_del_visor(clips):
    """`data/trials/a_mano.tres`: cada corrección, a su propio ritmo y con los ajustes que hoy usa el juego."""
    with open(os.path.join(JUEGO, "data", "moves", "longsword.tres"), encoding="utf-8") as fh:
        libro = fh.read()
    bloques = dict(re.findall(r'\[sub_resource type="Resource" id="(\w+)"\]\n(.*?)\n(?=\[)', libro, re.S))
    ranura = dict(re.findall(r'^(\w+) = SubResource\("(\w+)"\)', libro.split("[resource]")[1], re.M))
    src = os.path.join(JUEGO, "src")
    guiones = dict(trial="fencing/strike_trial.gd", variant="fencing/strike_variant.gd", move="fencing/move_def.gd", parry="fencing/parry_answer.gd")
    cabeza = [f'[ext_resource type="Script" uid="{uid(os.path.join(src, r) + ".uid")}" path="res://src/{r}" id="{k}"]' for k, r in guiones.items()]
    listas = []
    for clip, origen in clips:
        lugar = next((r for r, b in ranura.items() if r in RANURAS and f'&"longsword/{origen}"' in bloques[b]), None)
        if lugar is None:
            print(f"{clip}: no es un golpe del visor; queda en el juego, pero no en la lista")
            continue
        golpe = bloques[ranura[lugar]].replace(f"longsword/{origen}", f"longsword/{clip}")
        parada = re.search(r'parry = SubResource\("(\w+)"\)', golpe).group(1)
        puro = re.sub(r"^(windup_speed|release_speed|recover_speed) = .*\n", "", golpe, flags=re.M) + "\nwindup_speed = 1.0\nrelease_speed = 1.0\nrecover_speed = 1.0"
        cuerpo = [f'[sub_resource type="Resource" id="{parada}"]\n{bloques[parada]}\n']
        for k, (titulo, nota, datos, tuning) in enumerate((
                (clip, "Tu corrección, al ritmo exacto que tiene en Blender.", puro, "\ntuning = Dictionary[StringName, float]({\n&\"hold_pace\": 1.0\n})"),
                (clip + ", ritmo del juego", "Tu corrección con las rapideces y la pausa que hoy usa el juego.", golpe, "")), 1):
            cuerpo += [f'[sub_resource type="Resource" id="move_{k}"]\n{datos}\n',
                       f'[sub_resource type="Resource" id="variant_{k}"]\nscript = ExtResource("variant")\ntitle = "{titulo}"\nnote = "{nota}"\nmove = SubResource("move_{k}"){tuning}\n']
        mas = f'slot = &"{lugar}"\naim = {RANURAS[lugar]}'
        if lugar == "counter_slash":
            mas += "\nis_answer = true"
        if lugar in ENCADENA:
            mas += f"\nis_chained = true\nafter = {ENCADENA[lugar]}"
        texto = "\n".join(['[gd_resource type="Resource" script_class="StrikeTrial" format=3]\n', *cabeza, "", *cuerpo, "[resource]",
                           'script = ExtResource("trial")', f'title = "{clip}"', mas,
                           'variants = Array[ExtResource("variant")]([SubResource("variant_1"), SubResource("variant_2")])', ""])
        escribir_si_cambia(os.path.join(JUEGO, "data", "trials", clip + ".tres"), con_uid(clip, texto))
        listas.append(clip)
    return listas


def con_uid(clip, texto):
    """El mismo golpe conserva siempre su identificador."""
    n, letras = int.from_bytes(clip.encode(), "big") % 25 ** 12, ""
    for _ in range(12):
        n, r = divmod(n, 25)
        letras += "abcdefghijklmnopqrstuvwxy"[r]
    return texto.replace("format=3]", f'format=3 uid="uid://b{letras}"]', 1)


def escribir_si_cambia(ruta, texto):
    if not os.path.exists(ruta) or open(ruta, encoding="utf-8").read() != texto:
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)


def main():
    f = next(f for f in Cuerpo("humano").fuentes if f.nombre == "humano_longsword")
    f.glb.renombrar(lambda n: n.removeprefix(PREFIJO))
    marcas, clips = {k.removeprefix(PREFIJO): v for k, v in f.marcas.items()}, []
    for ruta in sorted(glob.glob(os.path.join(AQUI, "work", "borradores", PREFIJO + "*.npz"))):
        datos, pistas = leer_npz(ruta)
        clip = datos["clip"].removeprefix(PREFIJO)
        f.glb.poner(clip, pistas)
        marcas[corto(clip)] = datos["marcas"]
        clips.append((clip, datos["origen"].removeprefix(PREFIJO)))
    destino = os.path.join(JUEGO, "assets", "characters", "barbarian", "barbarian_longsword")
    f.glb.guardar(destino + ".glb")
    escribir_json(destino + "_markers.json", {"fps": FPS, "clips": marcas}, separators=(",", ":"))
    lista_del_visor(clips)


if __name__ == "__main__":
    main()
