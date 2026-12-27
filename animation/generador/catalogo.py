"""Arma el catálogo de la biblioteca (`manifest.json`, `README.md`, `LICENSE`, `index.html`) y la revisa. Lo llama `biblioteca.sh`.

    BIBLIOTECA=carpeta python3 generador/catalogo.py carpeta_con_las_revisiones

Junta lo que midió `biblioteca.py`, los marcadores y obstáculos de `export/`, las categorías, y lo que `revisar_cuerpo.py` le
encontró a cada clip: `issues` dice cuáles conviene afinar antes de mostrarlos. Falla si a un clip le falta un archivo o si un
archivo no tiene los cuadros que dice.
"""
import ast
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from categorias import CATEGORIAS, CUERPO, EXPORTA, FUENTES, base, clasificar, espejo, reparto  # noqa: E402
from revisar_cuerpo import Glb  # noqa: E402

SALIDA, FPS, NO_CIERRA = os.environ["BIBLIOTECA"], 60, 1.0     # grados
ORIGENES = {
    "workshop": "Generated or keyed in this workshop. CC0 1.0.",
    "ual": "Retargeted from Quaternius' Universal Animation Library (1 and 2), CC0 1.0.",
    "workshop+ual": "Generated in this workshop around a section taken from the Universal Animation Library, CC0 1.0.",
}
TITULO = {"goblin": "Goblin", "humano": "Human", "orca": "Female orc"}[CUERPO]
CON_UAL = {"dive-roll", "drop-roll", "slide", "slide-hold"}
LICENCIA = ("The animations in this folder are dedicated to the public domain under CC0 1.0 Universal.\n"
            "https://creativecommons.org/publicdomain/zero/1.0/\n")


def original_de(clip):
    """De qué clip es copia un `-r`. En la orca conserva la dirección y cambia el pie que despega: es el espejo del que va al otro lado."""
    nombre = base(clip)
    if CUERPO == "orca" and espejo(clip):
        nombre = "-".join({"left": "right", "right": "left"}.get(p, p) for p in nombre.split("-"))
    return nombre + ("-loop" if clip.endswith("-loop") else "")


def leer(ruta):
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)


def clips_de_la_ual():
    with open(os.path.join(AQUI, "retarget_ual.py"), encoding="utf-8") as fh:
        for nodo in ast.parse(fh.read()).body:
            if isinstance(nodo, ast.Assign) and any(getattr(t, "id", "") == "CLIPS" for t in nodo.targets):
                return {fila.elts[2].value for fila in nodo.value.elts}
    raise LookupError("retarget_ual.py no tiene CLIPS")


def problemas(r):
    """Lo que `revisar_cuerpo` encontró, contado por clase."""
    cuenta = {"joint_range": len(r["faltas"]), "speed": len(r["rapidez"]),
              "strike_order": len(r.get("orden", {}).get("problemas", []))}
    return {k: v for k, v in cuenta.items() if v}


def animaciones(ruta):
    with open(ruta, "rb") as fh:
        cabeza = fh.read(20)
        j = json.loads(fh.read(int.from_bytes(cabeza[12:16], "little")))
    return {a["name"]: round(max(j["accessors"][s["input"]]["max"][0] for s in a["samplers"]) * FPS) + 1 for a in j["animations"]}


def costura(pose):
    """Cuánto salta el hueso que peor cierra entre el último cuadro de un ciclo y el primero."""
    return max(np.degrees(np.arccos(np.clip((np.trace(g[0].T @ g[-1]) - 1) / 2, -1, 1))) for g, _ in pose.values())


def revisar(clips):
    mal = []
    for c in clips:
        for formato, r in c["files"].items():
            ruta = os.path.join(SALIDA, r)
            if not os.path.exists(ruta) or os.path.getsize(ruta) < 1000:
                mal.append("falta " + r)
            elif formato == "glb" and animaciones(ruta) != {c["name"]: c["frames"]}:
                mal.append("%s trae %s" % (r, animaciones(ruta)))
            elif formato == "bvh" and "Frames: %d\n" % c["frames"] not in open(ruta, encoding="utf-8").read():
                mal.append("%s no tiene %d cuadros" % (r, c["frames"]))
        if not os.path.exists(os.path.join(SALIDA, c["preview"])):
            mal.append("falta " + c["preview"])
    for nombre, (_, suyos) in reparto().items():
        junto = animaciones(os.path.join(SALIDA, nombre, nombre + ".glb"))
        if junto != {c["name"]: c["frames"] for c in clips if c["category"] == nombre} or set(junto) != set(suyos):
            mal.append("%s.glb no trae los mismos clips que la carpeta" % nombre)
    return mal


def leeme(m):
    lineas = [
        "# %s animation library" % TITULO, "",
        "%d skeleton-only humanoid clips in %d categories, for prototypes and retargeting. CC0." % (len(m["clips"]), len(m["categories"])), "",
        "Open `index.html` in a browser to see every clip moving, filter and search.", "",
        "| Category | Clips | What it has |", "|---|---|---|",
        *["| [`%s/`](%s) | %d | %s |" % (c["name"], c["name"], c["clips"], c["description"]) for c in m["categories"]], "",
        "## Use", "",
        "- **All the clips of a category at once**: `<category>/<category>.glb`. In Godot, set it to import as *Animation Library*.",
        "- **One clip**: `<category>/glb/`, `fbx/` or `bvh/`. Each category folder can be shared by itself.",
        "- **Retargeting**: bone names follow Godot's `SkeletonProfileHumanoid`; Unity's Humanoid maps them too.", "",
        "## Conventions", "",
        "- %d fps, metres. In glTF the character faces +Z." % FPS,
        "- `-loop`: the clip cycles and its last frame equals the first, except where `issues` has `loop_seam`. Godot removes the suffix and turns the loop on.",
        "- `-r`: " + ("same direction, taking off from the other foot." if CUERPO == "orca" else "mirrored copy."),
        "- `Weapon`, only in categories with `weapon_bone`: the sword, child of `RightHand`. It stretches, turns or flies on its own; attach the mesh to it.",
        "- `Root` carries the travel when `root_motion` is true; `Hips` hangs from it.",
        *(["- `jump_height_m`: the bones do not rise with the jump, so the game must lift the character: a parabola of that height between the",
           "  `takeoff` and `land` markers."] if any("jump_height_m" in c for c in m["clips"]) else []), "",
        "## `manifest.json`", "",
        "One entry per clip: `category`, `group`, `description`, `frames`, `seconds`, `loop`, `mirror_of`, `root_motion`, `travel_m`,",
        "`turn_degrees`, `speed_m_s` (loops that travel), `markers` (frame numbers), `obstacles`, `origin`, `issues` and `files`.", "",
        "`issues` counts what the workshop's body check found: `joint_range`, `speed`, `strike_order`; `loop_seam` is the jump, in degrees. A clip with issues plays fine in",
        "a prototype, but is worth tuning before showing it. %d of %d clips have none." % (sum(not c["issues"] for c in m["clips"]), len(m["clips"])), "",
        "## Sources and licenses", "",
        *["- `%s` (%d clips): %s" % (k, sum(c["origin"] == k for c in m["clips"]), v) for k, v in ORIGENES.items()],
        "- Some timings and angles of the %s clips were measured on %s reference animations. No keyframe of"
        % (("gait", "third-party") if CUERPO == "orca" else ("weapon and side-step", "commercial")),
        "  those files is included.",
    ]
    return "\n".join(lineas) + "\n"


def main():
    revisiones = {g: leer(os.path.join(sys.argv[1], g + ".json")) for g in FUENTES}
    marcas = {g: leer(os.path.join(EXPORTA, g + "_markers.json"))["clips"] for g in FUENTES}
    tablas = {g: leer(os.path.join(EXPORTA, g + ".json"))["clips"] for g in FUENTES if os.path.exists(os.path.join(EXPORTA, g + ".json"))}
    de_la_ual, clips, huesos = clips_de_la_ual(), [], None
    con_arma = {}
    for categoria in CATEGORIAS:
        parte = os.path.join(SALIDA, categoria["nombre"], "clips.json")
        datos = leer(parte)
        con_arma[categoria["nombre"]] = "Weapon" in datos["bones"]
        suyos = [b for b in datos["bones"] if b != "Weapon"]
        if huesos not in (None, suyos):
            raise SystemExit("%s: otro esqueleto" % categoria["nombre"])
        huesos = suyos
        for c in datos["clips"]:
            nombre, corto = c["name"], c["name"].removesuffix("-loop")
            _, grupo, texto = clasificar(nombre)
            ciclo = nombre.endswith("-loop")
            original = original_de(nombre)
            clips.append(dict(
                name=nombre, category=categoria["nombre"], group=grupo, description=texto, frames=c["frames"], seconds=c["seconds"], loop=ciclo,
                mirror_of=original if espejo(nombre) else None, root_motion=c["root_motion"], travel_m=c["travel_m"],
                turn_degrees=c["turn_degrees"],
                speed_m_s=round(float(np.linalg.norm(c["travel_m"])) / c["seconds"], 3) if ciclo and c["root_motion"] else None,
                markers=marcas[c["source"]].get(corto, {}), obstacles=tablas.get(c["source"], {}).get(corto, {}).get("obstacles", []),
                origin="ual" if nombre in de_la_ual else "workshop+ual" if base(nombre) in CON_UAL else "workshop",
                issues=problemas(revisiones[c["source"]][nombre]), source=c["source"],
                preview="%s/preview/%s.webp" % (categoria["nombre"], original), files=c["files"]))
            alto = tablas.get(c["source"], {}).get(corto, {}).get("jump_height_m")
            if alto is not None:
                clips[-1]["jump_height_m"] = alto
    fuentes = {g: Glb(os.path.join(EXPORTA, g + ".glb")) for g in FUENTES}
    for c in clips:
        salto = costura(fuentes[c["source"]].pose(c["name"])) if c["loop"] else 0
        if salto > NO_CIERRA:
            c["issues"]["loop_seam"] = round(float(salto), 1)
    mal = revisar(clips)
    if mal:
        raise SystemExit("LA BIBLIOTECA NO ESTÁ BIEN\n  " + "\n  ".join(mal))
    for c in clips:
        del c["source"]
    m = dict(fps=FPS, license="CC0-1.0", bones=huesos, origins=ORIGENES, categories=[
        dict(name=c["nombre"], description=c["texto"], clips=sum(x["category"] == c["nombre"] for x in clips),
             weapon_bone=con_arma[c["nombre"]], pack="%s/%s.glb" % (c["nombre"], c["nombre"])) for c in CATEGORIAS], clips=clips)
    with open(os.path.join(AQUI, "indice.html"), encoding="utf-8") as fh:
        indice = fh.read().replace("/*MANIFEST*/null", json.dumps(m, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")).replace("Goblin animation library", TITULO + " animation library")
    for nombre, texto in (("manifest.json", json.dumps(m, indent=1, ensure_ascii=False) + "\n"), ("README.md", leeme(m)), ("LICENSE", LICENCIA),
                          ("index.html", indice)):
        with open(os.path.join(SALIDA, nombre), "w", encoding="utf-8") as fh:
            fh.write(texto)
    for categoria in CATEGORIAS:
        os.remove(os.path.join(SALIDA, categoria["nombre"], "clips.json"))
        with open(os.path.join(SALIDA, categoria["nombre"], "LICENSE"), "w", encoding="utf-8") as fh:
            fh.write(LICENCIA)     # cada carpeta se comparte sola
    print("CATÁLOGO", len(clips), "clips,", sum(not c["issues"] for c in clips), "sin nada que afinar")


main()
