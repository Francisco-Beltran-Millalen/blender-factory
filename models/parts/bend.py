"""Bends a hinge and measures what the loops keep. Needs only numpy: no rig, no picture.

The weights follow Ben Mathis' rule (`references/topology/limbs/BenMathis_limb_deformations.gif`): all of the upper bone above the joint,
half at the joint, all of the lower bone below. Every mesh gets the same weights, so what differs is the mesh.

    volume   area of the cut through the bent joint, against the same cut of a perfect mitre. 1 = nothing lost. The inner side counts
             only as far as the mitre reaches: beyond it the calf presses on the thigh, and that would hide a loss
    outer    loops within one radius of the joint on the side that stretches (kneecap, point of the elbow)
    inner    the same on the side that folds
"""
import numpy as np


def unit(v):
    return v / np.linalg.norm(v)


def section(points, triangles, origin, normal, inner, most=np.inf):
    """Area of the outline that a plane cuts around the origin, and how far it reaches on the inner side. Beyond `most` nothing counts."""
    d = (points - origin) @ normal
    a = unit(inner - (inner @ normal) * normal)
    b, where, segments, parent = np.cross(normal, a), {}, [], {}

    def root(i):
        while parent.setdefault(i, i) != i:
            i = parent[i]
        return i
    for t in triangles:
        s, cut = d[t], []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if (s[i] < 0) != (s[j] < 0):
                key = (min(t[i], t[j]), max(t[i], t[j]))
                p = points[t[i]] + (points[t[j]] - points[t[i]]) * s[i] / (s[i] - s[j]) - origin
                where[key] = np.array([p @ a, p @ b])
                cut.append((key, s[i] < 0))
        if len(cut) == 2:
            p, q = [k for k, _ in sorted(cut, key=lambda c: c[1])]
            segments.append((p, q))
            parent[root(p)] = root(q)
    if not segments:
        raise ValueError("the plane does not cut the limb")
    outlines = {}
    for p, q in segments:
        outlines.setdefault(root(p), []).append((p, q))
    # bent, the calf can touch the plane and leave small outlines beside the one of the joint: the joint is the largest that comes near
    close = min(np.linalg.norm(p) for p in where.values()) * 2
    areas = []
    for outline in outlines.values():
        if min(np.linalg.norm(where[p]) for p, _ in outline) > close:
            continue
        if sorted(p for p, _ in outline) != sorted(q for _, q in outline):
            raise ValueError("the outline around the joint is open")
        # between each piece and the axis; clamping the inner coordinate cuts the outline with a straight line
        total = sum((min(where[p][0], most) + min(where[q][0], most)) / 2 * (where[q][1] - where[p][1]) for p, q in outline)
        areas.append((abs(total), max(where[p][0] for p, _ in outline)))
    return max(areas)


def loops(points, faces, origin, axis, side, radius):
    """How many edges the limb shows along one side, within one radius of the joint."""
    across, found = np.cross(axis, side), []
    for a, b in {(min(p), max(p)) for f in faces for p in zip(f, np.roll(f, -1))}:
        s, t = (points[a] - origin) @ across, (points[b] - origin) @ across
        if (s < 0) != (t < 0):
            p = points[a] + (points[b] - points[a]) * s / (s - t) - origin
            if p @ side > 0 and abs(p @ axis) < radius:
                found.append(p @ axis)
    found.sort()
    return sum(1 for i, z in enumerate(found) if i == 0 or z - found[i - 1] > radius * .05)


def bend(points, faces, upper, joint, lower, inner, degrees=90, shape=False):
    """`shape`: also returns the bent points, to look at them. `upper`, `joint`, `lower`: the three points of the limb. `inner`: direction towards which it folds."""
    points, upper, joint, lower = (np.asarray(x, float) for x in (points, upper, joint, lower))
    axis = unit(unit(joint - upper) + unit(lower - joint))
    inner = unit(np.asarray(inner, float) - (np.asarray(inner, float) @ axis) * axis)
    triangles = [[f[0], f[i], f[i + 1]] for f in faces for i in range(1, len(f) - 1)]
    straight, reach = section(points, triangles, joint, axis, inner)
    radius = np.sqrt(straight / np.pi)
    along = (points - joint) @ axis
    weight = np.clip(.5 + along / (1.2 * radius), 0, 1)
    rest, hinge = points - joint, np.cross(axis, inner)

    def turned(v, angle):
        return v * np.cos(angle) + np.cross(hinge, v) * np.sin(angle) + np.outer(v @ hinge, hinge) * (1 - np.cos(angle))

    def at(angle):
        """The bent points, and what is left of the section."""
        bent = joint + rest * (1 - weight)[:, None] + turned(rest, angle) * weight[:, None]
        middle = unit(turned(axis[None], angle / 2)[0])
        return bent, section(bent, triangles, joint, middle, inner, reach / np.cos(angle / 2))[0] * np.cos(angle / 2) / straight
    # one angle alone jumps when an edge enters or leaves the cut
    volume = np.median([at(np.radians(degrees + d))[1] for d in (-20, -10, 0, 10, 20)])
    result = {"volume": round(float(volume), 3), "outer": loops(points, faces, joint, axis, -inner, radius), "inner": loops(points, faces, joint, axis, inner, radius),
              "radius": round(float(radius), 4)}
    return (result, at(np.radians(degrees))[0]) if shape else result
