#!/usr/bin/env python3
"""No deja entrar archivos con rutas de la carpeta personal de quien trabaja: el repo es público. También mira dentro de los .blend.

    python3 .githooks/privado.py            lo que está por entrar en el commit
    python3 .githooks/privado.py --todo     todo lo que está en git
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RUTA = re.compile(rb"(?:/home/|/Users/|[A-Z]:\\Users\\)" + re.escape(Path.home().name.encode()) + rb"[!-~]{0,120}")


def git(*orden):
    return subprocess.run(["git", *orden], capture_output=True, check=True).stdout


def mirar(nombre):
    datos = git("show", f":{nombre}")
    if datos[:4] == b"\x28\xb5\x2f\xfd":            # un .blend comprimido
        datos = subprocess.run(["zstd", "-dcq"], input=datos, capture_output=True, check=True).stdout
    return nombre, sorted({m.decode() for m in RUTA.findall(datos)})


todo = "--todo" in sys.argv
nombres = git("ls-files", "-z") if todo else git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z")
with ThreadPoolExecutor(6) as grupo:
    malos = [(n, r) for n, r in grupo.map(mirar, filter(None, nombres.decode().split("\0"))) if r]
for nombre, rutas in malos:
    print(f"{nombre}: ruta privada {rutas[0]}" + (f" y {len(rutas) - 1} más" if len(rutas) > 1 else ""))
if malos:
    sys.exit("En Blender: File > External Data > Make All Paths Relative, y guardar.")
