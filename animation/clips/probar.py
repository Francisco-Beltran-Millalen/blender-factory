"""Pruebas de `clips.py` sobre una copia de `personajes/`. No tocan nada del taller.

    python3 clips/probar.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from archivo_glb import Archivo  # noqa: E402

REAL = os.path.join(os.path.dirname(AQUI), "personajes")
CLIP, FUENTE = "longsword-slash-right", "humano_longsword"
malas = []


def que(bien, texto):
    print(("  bien  " if bien else "  FALLA ") + texto)
    if not bien:
        malas.append(texto)


def main():
    with tempfile.TemporaryDirectory() as copia:
        shutil.copytree(os.path.join(REAL, "humano", "export"), os.path.join(copia, "humano", "export"))
        ambiente = dict(os.environ, PERSONAJES=copia, PYTHONDONTWRITEBYTECODE="1")
        glb = os.path.join(copia, "humano", "export", FUENTE + ".glb")
        marcas = glb[:-4] + "_markers.json"

        def corre(*orden):
            r = subprocess.run([sys.executable, os.path.join(AQUI, "clips.py"), *orden], env=ambiente, capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr

        def foto():
            g = Archivo(glb)
            return {c: g.leer(c) for c in g.clips()}, json.load(open(marcas, encoding="utf-8"))["clips"]

        def distintos(a, b):
            return sorted({c for c in a[0].keys() | b[0].keys() if c not in a[0] or c not in b[0] or a[0][c].keys() != b[0][c].keys()
                           or any(not np.array_equal(a[0][c][k], b[0][c][k]) for k in a[0][c])}
                          | {c for c in a[1].keys() | b[1].keys() if a[1].get(c) != b[1].get(c)})
        antes = foto()
        # si el taller ya tiene ese clip corregido, la copia parte de él como si fuera el generado
        g = Archivo(glb)
        for a in g.j["animations"]:
            a.pop("extras", None)
        g.cambiado = True
        g.guardar()
        que(not distintos(antes, foto()), "volver a guardar un glb no cambia ningún clip")

        pistas = {k: v[:60].copy() for k, v in antes[0][CLIP].items()}
        datos = dict(clip=CLIP + "-mano", origen=CLIP, cuerpo="humano", marcas={"windup": 0, "release": 20, "recover": 30, "foot-l": [], "foot-r": []})
        borrador = os.path.join(copia, "borrador.npz")

        def escribir(**cambios):
            np.savez(borrador, datos=json.dumps(datos | cambios), **pistas)
        escribir(marcas={"release": 900})
        que(corre("aprobar", borrador)[0] == 1 and not distintos(antes, foto()), "una marca fuera del clip no se aprueba, y no cambia nada")
        escribir()
        que(corre("aprobar", borrador)[0] == 0 and distintos(antes, foto()) == [CLIP], "aprobar cambia ese clip y ningún otro")
        corregido = foto()
        que(Archivo(glb).cuadros(CLIP) == 60, "y queda con el largo nuevo")
        que("al día" in corre("aplicar", "humano")[1], "aplicar dos veces no hace nada")
        g = Archivo(glb)
        g.poner(CLIP, antes[0][CLIP])
        g.guardar()
        with open(marcas, "w", encoding="utf-8") as fh:
            json.dump({"fps": 60, "clips": antes[1]}, fh)
        que(corre("revisar", "humano")[0] == 1, "si el generador pisa una corrección, revisar falla")
        corre("aplicar", "humano")
        que(not distintos(corregido, foto()), "y aplicar la repone")
        corre("restaurar", "humano", CLIP)
        que(not distintos(antes, foto()), "restaurar devuelve el clip generado, idéntico")
        que(corre("retirar", "humano", CLIP, "prueba")[0] == 1, "no deja retirar un clip que usa un árbol")
        corre("retirar", "humano", "longsword-thrust-low", "prueba")
        que("longsword-thrust-low" not in foto()[0] and corre("revisar", "humano")[0] == 0, "retirar saca el clip y sus marcas")
        corre("restaurar", "humano", "longsword-thrust-low")
        que(not distintos(antes, foto()), "restaurar lo devuelve")
        g = Archivo(glb)
        g.poner(CLIP, pistas)
        g.renombrar(lambda n: n.removeprefix("longsword-"))
        paquete = os.path.join(copia, "paquete.glb")
        g.guardar(paquete)
        with open(paquete[:-4] + "_markers.json", "w", encoding="utf-8") as fh:
            json.dump({"clips": {k.removeprefix("longsword-"): v for k, v in (antes[1] | {CLIP: datos["marcas"]}).items()}}, fh)
        orden = ("publicar", "humano", FUENTE, paquete, "--prefijo", "longsword")
        que(corre(*orden)[0] == 1 and not distintos(antes, foto()), "un generador no pisa clips sin --si")
        que(corre(*orden, "--si")[0] == 0 and distintos(antes, foto()) == [CLIP], "y con --si cambia sólo el que cambió")
        for malo in ("longsword-slash-derecha", "longsword-slash-right-v2", "Slash", "jog-loop-forward"):
            g = Archivo(glb)
            g.renombrar(lambda n: malo if n == "longsword-thrust-low" else n)
            g.guardar()
            que(malo + ":" in corre("revisar", "humano")[1], f"no acepta el nombre {malo}")
            g.renombrar(lambda n: "longsword-thrust-low" if n == malo else n)
            g.guardar()
    print("todo bien" if not malas else f"{len(malas)} mal")
    sys.exit(1 if malas else 0)


if __name__ == "__main__":
    main()
