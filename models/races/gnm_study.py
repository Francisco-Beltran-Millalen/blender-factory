"""GNM Head as a plain Blender mesh with sliders, beside the tiefling. No add-on needed.

blender -b --factory-startup --python races/gnm_study.py
"""

import colorsys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "work" / "gnm"
EYE_LEVEL = 1.585
COMPONENTS = 20
SIDE = 0.36
CLASSES = ("Oriente Medio", "Asia", "Europa", "África")
EXPRESSIONS = {5: "Feliz", 10: "Sonrisa ancha", 0: "Sorpresa", 1: "Asco", 18: "Gruñido",
               11: "Comisuras abajo", 6: "Ojos entrecerrados", 12: "Beso", 17: "Labios adentro",
               15: "Boca izquierda", 16: "Boca derecha", 13: "Guiño izquierdo", 14: "Guiño derecho",
               3: "Cara comprimida", 4: "Cara estirada"}
GROUPS = {"skin": (0.62, 0.35, 0.27), "scleras": (0.85, 0.85, 0.85), "irises": (0.8, 0.4, 0.02),
          "pupils": (0.02, 0.02, 0.02), "teeth": (0.9, 0.88, 0.8), "gums": (0.6, 0.2, 0.2),
          "tongue": (0.7, 0.25, 0.25)}

gnm = np.load(DATA / "head.npz")
names = list(gnm["vertex_group_names"])
groups = gnm["vertex_groups"]
template = gnm["template_vertex_positions"]


def decode(path, labels, latent):
    net = np.load(path)
    out = np.hstack([latent, labels]).astype("f")
    for i, kind in enumerate(net["activations"]):
        out = out @ net[f"kernel_{i}"] + net[f"bias_{i}"]
        if (kind.decode() if isinstance(kind, bytes) else str(kind)) == "relu":
            out = np.maximum(out, 0)
    return out


def shape(coefficients, basis="vertex_identity_basis"):
    return np.tensordot(coefficients, gnm[basis][:len(coefficients)], 1)


def label(gender, people):
    row = np.zeros(6)
    row[gender], row[2 + people] = 1, 1
    return row


bpy.ops.wm.read_factory_settings(use_empty=False)
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
scene = bpy.context.scene

eyes = template[groups[names.index("eyes")] > 0.5]
lift = EYE_LEVEL - eyes[:, 1].mean()


def turn(points, move=0.0):
    """GNM is Y up and looks along +Z; Blender is Z up and we look at -Y."""
    return np.stack([points[:, 0], -points[:, 2], points[:, 1] + move], 1)


cornea = groups[names.index("eye_exteriors")] > 0.5
quads = [q for q in gnm["quads"] if not cornea[q].all()]
mesh = bpy.data.meshes.new("GNM")
mesh.from_pydata(turn(template, lift).tolist(), [], [[int(i) for i in q] for q in quads])
order = list(GROUPS)
member = np.array([groups[names.index(n)] > 0.5 for n in order])
for name, colour in GROUPS.items():
    material = bpy.data.materials.new("GNM_" + name)
    material.diffuse_color = (*colour, 1)
    mesh.materials.append(material)
for face, quad in zip(mesh.polygons, quads):
    inside = np.flatnonzero(member[:, quad].all(1))
    face.material_index = int(inside[-1]) if len(inside) else 0
    face.use_smooth = True
head = bpy.data.objects.new("GNM_Cabeza", mesh)
scene.collection.objects.link(head)
for name in names:
    if name.endswith("_region"):
        weights = groups[names.index(name)]
        group = head.vertex_groups.new(name=name.removesuffix("_region"))
        for i in np.flatnonzero(weights > 0.01):
            group.add([int(i)], float(weights[i]), "REPLACE")

head.shape_key_add(name="Media", from_mix=False)


def slider(name, shift, low=0.0, high=1.5):
    key = head.shape_key_add(name=name, from_mix=False)
    key.data.foreach_set("co", (turn(template + shift, lift)).ravel())
    key.slider_min, key.slider_max = low, high
    key.value = 0
    return key


rng = np.random.default_rng(1)
people = np.repeat(np.arange(4), 30)
means = {}
for gender in (0, 1):
    codes = decode(DATA / "id.npz", np.array([label(gender, p) for p in people]),
                   rng.normal(size=(120, int(np.load(DATA / "id.npz")["latent_dim"]))))
    means[gender] = codes.mean(0)
    slider(("Tipo: mujer", "Tipo: hombre")[gender], shape(means[gender]))
    if gender == 0:
        for p, name in enumerate(CLASSES):
            slider("Tipo: mujer, " + name, shape(codes[people == p].mean(0)))
        for n, i in enumerate((3, 17, 38, 51, 70, 84, 99, 115)):
            slider(f"Persona {n + 1}", shape(codes[i]), 0, 3)
for i in range(COMPONENTS):
    slider(f"Forma {i + 1:02}", gnm["vertex_identity_basis"][i], -3, 3)
latent = int(np.load(DATA / "ex.npz")["latent_dim"])
for index, name in EXPRESSIONS.items():
    code = decode(DATA / "ex.npz", np.eye(20)[[index]], np.zeros((1, latent)))[0]
    slider("Gesto: " + name, shape(code, "expression_basis"))
head.data.shape_keys.key_blocks["Tipo: mujer"].value = 1

regions = [n for n in names if n.endswith("_region")]
weight = np.array([groups[names.index(n)] for n in regions])
zones = bpy.data.meshes.new("GNM_Zonas")
skin = groups[names.index("skin_exterior")] > 0.5
outer = [q for q in quads if skin[q].all()]
female = turn(template + shape(means[0]), lift)
zones.from_pydata(female.tolist(), [], [[int(i) for i in q] for q in outer])
plain = bpy.data.materials.new("Zona_ninguna")
plain.diffuse_color = (0.5, 0.5, 0.5, 1)
zones.materials.append(plain)
for i, name in enumerate(regions):
    material = bpy.data.materials.new("Zona_" + name.removesuffix("_region"))
    material.diffuse_color = (*colorsys.hsv_to_rgb(i * 0.38 % 1, 0.5, 0.8), 1)
    zones.materials.append(material)
for face, quad in zip(zones.polygons, outer):
    score = weight[:, quad].mean(1)
    face.material_index = int(score.argmax()) + 1 if score.max() > 0.3 else 0
    face.use_smooth = True
zone = bpy.data.objects.new("GNM_Zonas", zones)
zone.location.x = SIDE
scene.collection.objects.link(zone)

with bpy.data.libraries.load(str(DATA.parent / "tiefling_turns" / "head_fit_baked.blend")) as (src, dst):
    dst.objects = ["LowPolyNueva"]
tiefling = dst.objects[0]
tiefling.name = "Tiefling"
tiefling.location.x = -SIDE
scene.collection.objects.link(tiefling)

bpy.context.view_layer.objects.active = head
head.select_set(True)
for screen in bpy.data.screens:
    for area in screen.areas:
        for space in area.spaces:
            if space.type == "VIEW_3D":
                space.shading.type = "SOLID"
                space.shading.color_type = "MATERIAL"
                space.shading.show_shadows = True
                space.shading.show_specular_highlight = False
                space.clip_start = 0.001
                space.region_3d.view_location = (0, 0, 1.56)
                space.region_3d.view_distance = 1.3
                space.region_3d.view_rotation = (0.7071, 0.7071, 0, 0)
            elif space.type == "PROPERTIES":
                space.context = "DATA"
out = DATA / "gnm_study.blend"
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True)
print("KEYS", len(head.data.shape_keys.key_blocks), "FACES", len(mesh.polygons))
