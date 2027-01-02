"""Pruebas de `clips.py` sobre una copia de `personajes/`. No tocan nada del taller.

    python3 clips/probar.py
"""
import glob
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
        oficial = os.path.join(copia, "oficial", "longsword.glb")
        partes = [CLIP + "-" + x for x in ("telegraph", "strike", "recovery")]

        def tres():
            g = Archivo(oficial)
            return [g.leer(n) for n in partes]
        que([len(p["Root|translation"]) for p in tres()] == [21, 11, 30], "aprobar un golpe deja tres clips: telegraph, strike y recovery")
        entero, a = foto()[0][CLIP], 0
        peor = 0.0
        for p in tres():
            n = len(p["Root|translation"])
            peor = max(peor, *(np.abs(v + (entero[k][a] if k == "Root|translation" else 0) - entero[k][a:a + n]).max() for k, v in p.items()))
            a += n - 1
        que(peor < 1e-5 and a == 59, "y seguidos son el golpe entero")
        que("al día" in corre("aplicar", "humano")[1], "aplicar dos veces no hace nada")
        g = Archivo(glb)
        g.poner(CLIP, antes[0][CLIP])
        g.guardar()
        with open(marcas, "w", encoding="utf-8") as fh:
            json.dump({"fps": 60, "clips": antes[1]}, fh)
        sale = corre("revisar", "humano")
        que(sale[0] == 1, "si el generador pisa una corrección, revisar falla")
        que(partes[1] + ": no es lo que dice" in sale[1], "y avisa que sus piezas quedaron viejas")
        corre("aplicar", "humano")
        que(not distintos(corregido, foto()), "y aplicar la repone")
        corre("restaurar", "humano", CLIP)
        que(not distintos(antes, foto()), "restaurar devuelve el clip generado, idéntico")
        m = antes[1][CLIP]
        que([len(p["Root|translation"]) for p in tres()][:2] == [m["release"] + 1, m["recover"] - m["release"] + 1] and corre("revisar", "humano")[0] == 0,
            "y sus piezas vuelven con él")
        que(corre("retirar", "humano", CLIP, "prueba")[0] == 1, "no deja retirar un clip que usa un árbol")
        corre("retirar", "humano", "longsword-thrust-low", "prueba")
        que("longsword-thrust-low" not in foto()[0] and corre("revisar", "humano")[0] == 0, "retirar saca el clip y sus marcas")
        corre("restaurar", "humano", "longsword-thrust-low")
        que(not distintos(antes, foto()), "restaurar lo devuelve")
        nuevo, quieta = "longsword-guard-tail-loop", {k: np.repeat(v[:1], 40, 0) for k, v in pistas.items()}
        guardia = os.path.join(copia, "guardia.npz")

        def escribir_guardia(clip):
            np.savez(guardia, datos=json.dumps(dict(clip=clip, origen=clip, cuerpo="humano", marcas={"foot-l": [[0, .65]], "foot-r": [[0, .65]]})), **quieta)
        escribir_guardia(nuevo)
        que(corre("aprobar", guardia)[0] == 1 and not distintos(antes, foto()), "un clip que no existe no entra sin --nuevo")
        que(corre("aprobar", guardia, "--nuevo")[0] == 0 and distintos(antes, foto()) == [nuevo.removesuffix("-loop"), nuevo], "con --nuevo entra, y no cambia ningún otro")
        que(Archivo(oficial).cuadros(nuevo) == 40 and corre("revisar", "humano")[0] == 0, "una guardia queda entera en la biblioteca sin cuerpo")
        que(nuevo.removesuffix("-loop") in json.load(open(oficial[:-4] + "_markers.json", encoding="utf-8"))["clips"], "con sus marcas")
        que(corre("aprobar", guardia, "--nuevo")[0] == 0, "y se puede aprobar otra vez")
        corre("restaurar", "humano", nuevo)
        que(not distintos(antes, foto()) and nuevo not in Archivo(oficial).clips() and corre("revisar", "humano")[0] == 0, "restaurar lo saca de los dos lados")
        escribir_guardia("longsword-guard-derecha-loop")
        que(corre("aprobar", guardia, "--nuevo")[0] == 1 and not distintos(antes, foto()), "con un nombre fuera del estándar no entra")
        escribir_guardia(CLIP)
        que(corre("aprobar", guardia, "--nuevo")[0] == 1, "--nuevo no pisa un clip que ya existe")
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
        estados = os.path.join(copia, "humano", "export", "humano_states.json")

        def anotado(clip):
            return json.load(open(estados, encoding="utf-8")).get(FUENTE + ".glb", {}).get(clip) if os.path.exists(estados) else None

        def anotar(tabla):
            with open(estados, "w", encoding="utf-8") as fh:
                json.dump(tabla, fh)
        if os.path.exists(estados):
            os.remove(estados)
        escribir()
        que(corre("aprobar", borrador)[0] == 0 and anotado(CLIP) == "aprobada", "aprobar deja el clip aprobado")
        que(corre("restaurar", "humano", CLIP)[0] == 0 and anotado(CLIP) == "tentativa", "y restaurar, tentativo")
        que(corre("estado", "humano", CLIP, "rechazada")[0] == 1 and anotado(CLIP) == "tentativa", "no deja rechazar un clip que usa un árbol")
        que(corre("estado", "humano", "longsword-thrust-low", "rechazada")[0] == 0 and corre("revisar", "humano")[0] == 0, "rechazar uno que nadie pide")
        que("rechazada" in corre("buscar", "longsword-thrust-low", "--cuerpo", "humano")[1], "y buscar lo dice")
        anotar({FUENTE + ".glb": {"*": "rechazada"}})
        que("sin estado" in corre("revisar", "humano")[1], "en un archivo completo, un clip sin estado es un error")
        anotar({FUENTE + ".glb": {"longsword-nada": "tentativa", CLIP: "quizas"}})
        sale = corre("revisar", "humano")[1]
        que("pero el clip no está" in sale and "no es un estado" in sale, "ni un estado inventado ni un clip que no existe")
        anotar({FUENTE + ".glb": {"longsword-nada": "rechazada"}})
        que(corre("revisar", "humano")[0] == 0, "un rechazo se recuerda aunque el clip ya no esté")
        doble = os.path.join(copia, "humano", "export", "humano_doble.glb")
        g = Archivo(glb)
        for otro in g.clips():
            if otro != CLIP:
                g.quitar(otro)
        g.guardar(doble)
        anotar({})
        que("Godot no los distingue" in corre("revisar", "humano")[1], "dos archivos con el mismo clip vivo es un error")
        anotar({"humano_doble.glb": {CLIP: "rechazada"}})
        que(corre("revisar", "humano")[0] == 0, "con uno rechazado, no")
        os.remove(doble)
        tabla = {"*": "rechazada"} | {x: "tentativa" for x in Archivo(glb).clips()}
        del tabla["longsword-thrust-low"]
        tabla[CLIP] = "aprobada"
        anotar({FUENTE + ".glb": tabla})
        g = Archivo(glb)
        g.renombrar(lambda n: n.removeprefix("longsword-"))
        g.guardar(paquete)
        que(corre(*orden, "--si")[0] == 0 and anotado("longsword-thrust-low") == "tentativa", "lo nuevo que publica un generador entra tentativo")
        sueltos = os.path.join(copia, "humano", "aprobados")

        def separados():
            return sorted(os.path.basename(r)[:-4] for r in glob.glob(os.path.join(sueltos, "*", "*", "*.glb")))
        que(corre("separar", "humano")[0] == 0 and CLIP in separados() and len(separados()) == len(json.load(open(os.path.join(sueltos, "indice.json"), encoding="utf-8"))),
            "separar deja cada clip aprobado en su archivo y los lista")
        suelto = Archivo(glob.glob(os.path.join(sueltos, "*", "*", CLIP + ".glb"))[0])
        igual = suelto.leer(CLIP)
        que(suelto.clips() == [CLIP] and "meshes" not in suelto.j and all(np.array_equal(v, igual[k]) for k, v in Archivo(glb).leer(CLIP).items()), "con el mismo movimiento y sin la malla")
        corre("estado", "humano", CLIP, "tentativa", "--archivo", FUENTE + ".glb")
        que(CLIP not in separados(), "y si deja de estar aprobado, sale")
        corre("estado", "humano", CLIP, "aprobada", "--archivo", FUENTE + ".glb")
        os.remove(suelto.ruta)
        que("quedó atrás" in corre("revisar", "humano")[1], "revisar avisa si falta uno")
        shutil.rmtree(sueltos)
        os.remove(estados)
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
