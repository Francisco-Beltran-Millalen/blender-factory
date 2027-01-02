"""Cada animación aprobada en su propio `.glb`, ordenada por categoría: `personajes/<cuerpo>/aprobados/<categoría>/<grupo>/<clip>.glb`.

    python3 clips/clips.py separar <cuerpo>

Son copias de `export/`, sin la malla: el esqueleto y una sola animación, con el nombre del archivo. No se editan. Una vez creada la carpeta,
`clips.py` la rehace cada vez que cambia un clip o su estado, y `revisar` avisa si quedó atrás. `indice.json` las lista.
"""
import glob
import os

from archivo_glb import FPS, Archivo
from clips import APROBADA, clasificar, corto, escribir_json, iguales, leer_json

INDICE = "indice.json"


def carpeta(c):
    return os.path.join(c.carpeta, "aprobados")


def fichas(c):
    """{ruta dentro de la carpeta: (fuente, clip, ficha)} de todo lo aprobado."""
    fuera = {}
    for f, clip in c.todos():
        if c.estado(f, clip) != APROBADA:
            continue
        categoria, grupo, texto = clasificar(c.nombre, clip)
        ruta = f"{categoria}/{grupo}/{clip}.glb"
        fuera[ruta] = f, clip, {"clip": clip, "archivo": ruta, "categoria": categoria, "grupo": grupo, "estado": APROBADA, "texto": texto,
                                "segundos": round((f.glb.cuadros(clip) - 1) / FPS, 3), "ciclo": clip.endswith("-loop"), "fuente": f.archivo,
                                "marcas": f.marcas.get(corto(clip), {})}
    return fuera


def al_dia(ruta, pistas, clip):
    if not os.path.exists(ruta):
        return False
    g = Archivo(ruta)
    return g.clips() == [clip] and iguales(g.leer(clip), pistas)


def hay(c):
    """Los `.glb` que están en la carpeta."""
    return {os.path.relpath(r, carpeta(c)).replace(os.sep, "/") for r in glob.glob(os.path.join(carpeta(c), "*", "*", "*.glb"))}


def separar(c):
    """Deja la carpeta igual a lo aprobado. Devuelve (escritos, sacados)."""
    tocan, desnudos, escritos = fichas(c), {}, []
    for ruta, (f, clip, _) in tocan.items():
        destino, pistas = os.path.join(carpeta(c), ruta), f.glb.leer(clip)
        if al_dia(destino, pistas, clip):
            continue
        if f.archivo not in desnudos:
            desnudos[f.archivo] = Archivo(f.ruta)
            desnudos[f.archivo].solo_esqueleto()
        g = desnudos[f.archivo]
        g.poner(clip, pistas, {"estado": APROBADA})
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        g.guardar(destino)
        g.quitar(clip)
        escritos.append(ruta)
    sacados = sorted(hay(c) - set(tocan))
    for ruta in sacados:
        os.remove(os.path.join(carpeta(c), ruta))
    os.makedirs(carpeta(c), exist_ok=True)
    escribir_json(os.path.join(carpeta(c), INDICE), [x for _, _, x in tocan.values()], indent=1)
    return escritos, sacados


def revisar(c):
    if not os.path.isdir(carpeta(c)):
        return []
    tocan = fichas(c)
    mal = [r for r, (f, clip, _) in tocan.items() if not al_dia(os.path.join(carpeta(c), r), f.glb.leer(clip), clip)]
    mal += sorted(hay(c) - set(tocan))
    if not mal and leer_json(os.path.join(carpeta(c), INDICE)) != [x for _, _, x in tocan.values()]:
        mal = [INDICE]
    return [f"aprobados/ quedó atrás: {', '.join(mal[:4])}{'…' if len(mal) > 4 else ''}. Corre: clips/clips.py separar {c.nombre}"] if mal else []
