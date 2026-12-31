"""Every rule of rules.py on small made-up pieces: one that must pass and one that must fail.
    python3 pieces/test_pieces.py     (from anywhere; numpy only, no Blender, under a second)"""
import copy
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rules
from piece import PIECES, VENDOR, face_pieces

wrong = 0


def that(good, text):
    global wrong
    wrong += not good
    print("ok   " if good else "FAIL ", text)


def made(points, faces, ports, piece="leg", zone="calf", includes=None, sex="male", lines=None):
    zones = [zone] * len(faces) if isinstance(zone, str) else list(zone)
    return dict(piece=piece, sex=sex, standard=1, points=[[float(x) for x in p] for p in points], faces=[list(f) for f in faces],
                zone=zones,
                ports=ports, lines=lines or {}, landmarks={}, includes=includes or {})


def tube(rings=3, **more):
    """A square tube of quads standing left of the middle, open at both ends: two ports of four."""
    corners = [(.1, -.05), (.2, -.05), (.2, .05), (.1, .05)]
    points = [(x, y, .1 * r) for r in range(rings) for x, y in corners]
    faces = [[4 * r + i, 4 * r + (i + 1) % 4, 4 * r + 4 + (i + 1) % 4, 4 * r + 4 + i] for r in range(rings - 1) for i in range(4)]
    return made(points, faces, dict(low=[0, 1, 2, 3], high=[4 * rings - 4 + i for i in range(4)]), **more)


def fan(n, **more):
    """n quads round one point."""
    turn = lambda k, r: (.5 + r * np.cos(np.pi * k / n), 0, .5 + r * np.sin(np.pi * k / n))
    points = [(.5, 0, .5)] + [turn(k, .1 if k % 2 == 0 else .13) for k in range(2 * n)]
    faces = [[0, 1 + 2 * i, 2 + 2 * i, 1 + (2 * i + 2) % (2 * n)] for i in range(n)]
    return made(points, faces, dict(rim=list(range(1, 2 * n + 1))), **more)


def changed(d, **keys):
    out = copy.deepcopy(d)
    out.update(keys)
    return out


def moved(d, point, to):
    out = copy.deepcopy(d)
    out["points"][point] = list(to)
    return out


def pair(rule, good, bad, text):
    that(not good and bad, f"{rule:4}{text}: {len(good)} and {len(bad)}" + ("" if not good else f"   {good}"))


good = tube()
p = good["points"]

entry = dict(module="leg", joined=["foot"], ports=dict(low=4, high=4), quads=16, sexes=["male", "female"], tests=["bent"])
table = dict(leg=entry, foot=dict(entry, joined=["leg"], ports=dict(low=4)))
pair("S1", rules.table("leg", table), rules.table("leg", dict(table, foot=dict(table["foot"], ports=dict(low=5)))),
     "joined pieces share a port / of another count")
pair("S1", rules.table("leg", table), rules.table("leg", dict(table, foot=dict(table["foot"], joined=[]))),
     "joined both ways / only one way")
pair("S1", rules.table("leg", table), rules.table("leg", dict(table, leg={k: v for k, v in entry.items() if k != "quads"})),
     "a whole entry / no budget")
pair("S1", rules.built(good, table), rules.built(good, dict(table, leg=dict(entry, quads=14))), "within the budget / over it")
pair("S1", rules.built(good, table), rules.built(changed(good, ports=dict(low=[0, 1, 2], high=good["ports"]["high"])), table),
     "ports as declared / one short")

with tempfile.TemporaryDirectory() as folder:
    with open(os.path.join(folder, "leg.py"), "w") as f:
        f.write("def build(sex):\n    pass\n")
    before = rules.commands(table, folder)
    with open(os.path.join(folder, "alone.py"), "w") as f:
        f.write('if __name__ == "__main__":\n    pass\n')
    pair("S2", before, rules.commands(table, folder), "one command / a module run by hand")

pair("S3", rules.form(good), rules.form({k: v for k, v in good.items() if k != "lines"}), "the keys of section 3 / one missing")
pair("S3", rules.form(good), rules.form(changed(good, faces=good["faces"] + [[0, 1, 2, 99]])), "numbers of points / one too high")
pair("S3", rules.form(good), rules.form(changed(good, zone=good["zone"][:-1])), "a zone per face / one short")

pair("S4", rules.space(good), rules.space(moved(good, 0, (-.1, 0, 0))), "left half / a point right of the middle")
pair("S4", rules.space(good), rules.space(moved(good, 0, (1e-6, 0, 0))), "on the middle or well off it / off by a hair")
pair("S4", rules.space(good), rules.space(moved(good, 0, (.1, 0, 1.4))), "floor to crown / over the crown")
own = changed(good, piece="hand", points=[[5 * x for x in q] for q in p])
pair("S4", rules.space(own), rules.space(changed(good, piece="hand")), "its own length is 1 / the length of the body")

pair("S5", rules.surface(good), rules.surface(changed(good, faces=good["faces"][:-1] + [good["faces"][-1][:3]])), "quads / a triangle")
extra = changed(good, points=p + [[.3, 0, .1], [.3, 0, .2]], faces=good["faces"] + [[1, 12, 13, 5]], zone=good["zone"] + ["calf"])
pair("S5", rules.surface(good), [x for x in rules.surface(extra) if "3 faces" in x], "two faces on an edge / three")
pair("S5", rules.surface(good), rules.surface(changed(good, points=p + [[.5, 0, .5]])), "every point in a face / a loose one")
pair("S5", rules.surface(good), rules.surface(changed(good, faces=good["faces"] + [good["faces"][0]], zone=good["zone"] + ["calf"])),
     "one face on four points / two")
pair("S5", rules.surface(good), rules.surface(changed(good, faces=[good["faces"][0][::-1]] + good["faces"][1:])),
     "turned alike / one the other way")
pair("S5", rules.surface(good), rules.surface(changed(good, faces=[f[::-1] for f in good["faces"]])), "normals out / all in")
pair("S5", rules.surface(fan(5)), rules.surface(fan(6)), "a pole of five / of six")
pair("S5", rules.surface(fan(6, piece="foot", zone="toes")), rules.surface(fan(6, piece="foot", zone="foot")),
     "six between the toes / elsewhere in the foot")
pair("S5", rules.surface(fan(6, piece="leg", zone="toes", includes=dict(foot=0))), rules.surface(fan(6, zone="toes")),
     "six in the foot of a leg / in a leg without one")

pair("S6", rules.openings(good), rules.openings(changed(good, ports=dict(low=good["ports"]["low"]))),
     "open edges in ports / a ring without one")
wall = made([(0, 0, 0), (.1, 0, 0), (.1, 0, .1), (0, 0, .1)], [[0, 1, 2, 3]], dict(low=[0, 1], side=[1, 2], high=[2, 3]))
pair("S6", rules.openings(wall), rules.openings(moved(wall, 0, (.01, 0, 0))), "an open edge on the middle line / beside it")

female = changed(good, sex="female", points=[[x, 1.1 * y, z] for x, y, z in p])
pair("S7", rules.sexes(good, female), rules.sexes(good, changed(female, faces=female["faces"][:-1], zone=female["zone"][:-1])),
     "same faces / one less")
pair("S7", rules.sexes(good, female), rules.sexes(good, changed(female, zone=["knee"] + female["zone"][1:])), "same zones / one other")
pair("S7", rules.sexes(good, female), rules.sexes(good, changed(female, ports=dict(female["ports"], low=[1, 2, 3, 0]))),
     "same ports / one turned round")
# the woman has a ring set into the first face: four new points at the end, five faces where he has one
ring = changed(female, piece="chest", points=female["points"] + [female["points"][i] for i in female["faces"][0]],
               faces=[[12, 13, 14, 15]] + [[female["faces"][0][i - 1], female["faces"][0][i], 12 + i, 12 + (i - 1) % 4]
                                           for i in range(4)] + female["faces"][1:],
               zone=["breast"] * 5 + female["zone"][1:])
man = changed(good, piece="chest")
pair("S7", rules.sexes(man, ring, dict(female=["breast"])), rules.sexes(man, ring), "a zone of her own / the same without saying so")
# the upper ring of faces is all of the leg below: points from number 4 on are its own
below = lambda d, n: changed(d, faces=d["faces"][:4 + n], zone=d["zone"][:4 + n], includes=dict(leg=4), piece="pelvis")
pair("S7", rules.sexes(below(good, 4), below(female, 3)), rules.sexes(changed(below(good, 4), includes={}),
                                                                      changed(below(female, 3), includes={})),
     "a face less in what is below / in the piece itself")

pair("S8", rules.repeat(good, copy.deepcopy(good)), rules.repeat(good, moved(good, 0, (.1001, -.05, 0))),
     "two runs alike / a point that moves")

pair("S10", rules.bends(good, dict(bent=p), ["bent"]), rules.bends(good, dict(bent=moved(good, 0, (.16, .0, .2))["points"]), ["bent"]),
     "no fold / a quad folded over")
pair("S10", rules.bends(good, dict(bent=p), ["bent"]), rules.bends(good, {}, ["bent"]), "the pose is there / missing")
long = [[x, y, 8 * z] for x, y, z in p]
pair("S10", rules.bends(good, dict(bent=long), ["bent"]), rules.bends(good, dict(bent=long), ["bent"], 4),
     "no limit to the stretch / over 4 times")

here = rules.third_party("leg")
kept, VENDOR["hbm"] = VENDOR["hbm"], dict(VENDOR["hbm"], files=["work/vendor/nothing.blend"])
lost = rules.third_party("leg")
VENDOR["hbm"] = kept
if here:
    print("skip S12 the files of others are not in this copy:", *here)
else:
    that(len(lost) == 1 and "nothing.blend" in lost[0] and "https://" in lost[0],
         f"S12 a missing file is named, with where to get it: {lost}")

joint = tube(includes=dict(foot=4), piece="leg")
that(face_pieces(joint) == ["foot"] * 4 + ["foot"] * 4 and face_pieces(changed(joint, includes=dict(foot=8))) == ["leg"] * 4 + ["foot"] * 4,
     "a face belongs to the latest joined of the pieces of its points")
that([n for n in PIECES if rules.table(n)] == [], "pieces.toml: every entry is whole and fits those it is joined to")
that(rules.commands() == [], "pieces/: nothing but pieces.py is run by hand")
sys.exit(bool(wrong))
