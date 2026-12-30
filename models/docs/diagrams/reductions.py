#!/usr/bin/env python3
"""Draws reductions.svg, beside this file: the ways to change the number of loops. Rules: ../methods/topology.md.

    python3 docs/diagrams/reductions.py

A "loop" here is one column of faces: "3 -> 1" is three edges on the top border of the pattern and one on the bottom.
Every pattern is checked before it is drawn; a wrong count stops the script.
"""
import os
from collections import Counter

TOP, P = 1, 2  # y of the last straight row above a pattern, and of its first inner row


def column_rows(xs, y0, y1):
    return [[(a, y0), (b, y0), (b, y1), (a, y1)] for a, b in zip(xs, xs[1:])]


def reduction(n):
    """n -> n-2, all quads: the outer two columns meet each other and turn back."""
    m = n - 2
    inner = [(x, P) for x in range(1, n)]
    low = [(n * k / m, 3) for k in range(m + 1)]
    faces = column_rows(range(n + 1), 0, TOP)
    faces.append([(0, TOP), (1, TOP), inner[0], low[0]])
    faces += [[(k, TOP), (k + 1, TOP), inner[k], inner[k - 1]] for k in range(1, n - 1)]
    faces.append([(n - 1, TOP), (n, TOP), low[-1], inner[-1]])
    faces += [[inner[k], inner[k + 1], low[k + 1], low[k]] for k in range(m)]
    faces += column_rows([x for x, _ in low], 3, 4)
    return faces


def with_triangle(n):
    """n -> n-1 with one triangle, on the left."""
    m = n - 1
    low = [(n * k / m, 3) for k in range(m + 1)]
    faces = column_rows(range(n + 1), 0, TOP)
    faces.append([(0, TOP), (1, TOP), low[0]])
    faces += [[(k, TOP), (k + 1, TOP), low[k], low[k - 1]] for k in range(1, n)]
    faces += column_rows([x for x, _ in low], 3, 4)
    return faces


def pole_pair():
    """3 -> 2 with no triangle: one column leaves by the right side."""
    a, b, m, p, q, s = (0, 3), (3, 3), (1.5, 3), (1, P), (2, P), (3, P)
    faces = column_rows(range(4), 0, TOP)
    faces += [[(0, 1), (1, 1), p, a], [(1, 1), (2, 1), q, p], [(2, 1), (3, 1), s, q], [q, s, b, m], [p, q, m, a]]
    faces += column_rows([0, 1.5, 3], 3, 4)
    return faces


def diamond():
    """1 -> 3 -> 1: the two columns born at the top join again, a closed loop round the middle one."""
    faces = [[(0, 0), (3, 0), (3, 1), (0, 1)]]
    faces += [[(0, 1), (3, 1), (2, 2), (1, 2)], [(0, 1), (1, 2), (1, 3), (0, 3)], [(1, 2), (2, 2), (2, 3), (1, 3)], [(2, 2), (3, 1), (3, 3), (2, 3)]]
    faces += [[(0, 3), (1, 3), (1, 4), (0, 5)], [(1, 3), (2, 3), (2, 4), (1, 4)], [(2, 3), (3, 3), (3, 5), (2, 4)], [(1, 4), (2, 4), (3, 5), (0, 5)]]
    faces += [[(0, 5), (3, 5), (3, 6), (0, 6)]]
    return faces


# title, faces, then what the checks must find: loops in, loops out, triangles, edges of the left and right sides,
# poles by number of edges, and where the columns that start at the top and bottom borders end.
PATTERNS = [
    ("2 to 1: one triangle (cheap, games)", with_triangle(2), 2, 1, 1, (1, 1), {5: 1}, {"through": 1, "triangle": 1}),
    ("3 to 1", reduction(3), 3, 1, 0, (1, 1), {3: 2, 5: 2}, {"through": 1, "back": 1}),
    ("4 to 2", reduction(4), 4, 2, 0, (1, 1), {3: 2, 5: 2}, {"through": 2, "back": 1}),
    ("5 to 3", reduction(5), 5, 3, 0, (1, 1), {3: 2, 5: 2}, {"through": 3, "back": 1}),
    ("3 to 2: odd change, one triangle", with_triangle(3), 3, 2, 1, (1, 1), {5: 1}, {"through": 2, "triangle": 1}),
    ("3 to 2: 3-pole + 5-pole, no triangle", pole_pair(), 3, 2, 0, (1, 2), {3: 1, 5: 1}, {"through": 2, "side": 1}),
    ("1 to 3 to 1: turns back (diamond)", diamond(), 1, 1, 0, (2, 2), {3: 4, 5: 4}, {"through": 1, "closed": 1}),
]
COLOURS = {"through": "#3a7bd5", "back": "#2e9e5b", "side": "#8e55c9", "triangle": "#e07b00", "closed": "#2e9e5b"}


def edge(a, b):
    return tuple(sorted((a, b)))


def sides(face):
    return [edge(face[i], face[i - 1]) for i in range(len(face))]


def with_context(faces):
    """One straight column on each side, so that the vertices on the border of a pattern have all their edges."""
    points = {p for f in faces for p in f}
    width, height = max(x for x, _ in points), max(y for _, y in points)
    extra = []
    for x, out in ((0, -1), (width, width + 1)):
        ys = sorted(y for px, y in points if px == x)
        for a, b in zip(ys, ys[1:]):
            quad = [(out, a), (x, a), (x, b), (out, b)]
            extra.append(quad if out < x else [quad[1], quad[0], quad[3], quad[2]])
    return faces + extra, width, height


def turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])


def walk(faces, owners, start):
    """Follows one column of faces from a border edge: the edges crossed, and whether it ran into a triangle."""
    crossed, face, here = [start], owners[start][0], start
    while True:
        f = faces[face]
        if len(f) == 3:
            return crossed, face
        ring = sides(f)
        here = ring[(ring.index(here) + 2) % 4]
        crossed.append(here)
        rest = [k for k in owners[here] if k != face]
        if not rest or here == start:
            return crossed, None
        face = rest[0]


def check(title, faces, n_in, n_out, tris, lr, poles, ends):
    full, width, height = with_context(faces)
    assert all(len(f) in (3, 4) for f in full), f"{title}: a face that is not a triangle or a quad"
    assert sum(len(f) == 3 for f in full) == tris, f"{title}: triangles"
    for f in full:  # convex, all turning the same way: no folded or flat corner
        assert all(turn(f[i - 2], f[i - 1], f[i]) > 1e-9 for i in range(len(f))), f"{title}: bad face {f}"
    area = sum(a[0] * b[1] - b[0] * a[1] for f in full for a, b in zip(f, f[1:] + f[:1])) / 2
    assert abs(area - (width + 2) * height) < 1e-9, f"{title}: gaps or overlaps"
    owners = {}
    for k, f in enumerate(full):
        for e in sides(f):
            owners.setdefault(e, []).append(k)
    assert all(len(v) <= 2 for v in owners.values()), f"{title}: an edge with three faces"
    valence = Counter(p for e in owners for p in e)
    inside = {p: v for p, v in valence.items() if -1 < p[0] < width + 1 and 0 < p[1] < height}
    found = Counter(v for v in inside.values() if v != 4)
    assert dict(found) == poles, f"{title}: poles {dict(found)}"
    assert sum(4 - v for v in inside.values()) + sum(4 - len(f) for f in full) == 0, f"{title}: the patch is not flat"
    pattern = Counter(e for f in faces for e in sides(f))
    border = [e for e, n in pattern.items() if n == 1]
    on = lambda axis, value: [e for e in border if e[0][axis] == value and e[1][axis] == value]
    top, bottom, left, right = on(1, 0), on(1, height), on(0, 0), on(0, width)
    # the straight rows of the sides are not part of the change: count the transition only
    inner = lambda es: [e for e in es if min(e[0][1], e[1][1]) >= TOP and max(e[0][1], e[1][1]) <= height - 1]
    assert (len(top), len(bottom)) == (n_in, n_out), f"{title}: {len(top)} in, {len(bottom)} out"
    assert (len(inner(left)), len(inner(right))) == lr, f"{title}: sides {len(inner(left))}, {len(inner(right))}"
    total = n_in + n_out + sum(lr)
    assert (total + tris) % 2 == 0, f"{title}: parity"  # 4*quads + 3*tris = 2*inner edges + border edges
    loops, seen, got = [], set(), Counter()
    for start in sorted(top) + sorted(bottom):
        if start in seen:
            continue
        crossed, triangle = walk(full, owners, start)
        seen.update(crossed)
        end = crossed[-1]
        kind = ("triangle" if triangle is not None else "through" if (start in top) != (end in top) and (end in top or end in bottom)
                else "back" if end in top or end in bottom else "side")
        got[kind] += 1
        loops.append((kind, crossed, triangle))
    # loops that never touch a border: they close on themselves
    horizontal = [e for e in owners if len(owners[e]) == 2 and e not in seen and e[0][1] == e[1][1] and 0 <= min(e[0][0], e[1][0]) and max(e[0][0], e[1][0]) <= width]
    for start in sorted(horizontal):
        if start in seen:
            continue
        crossed, triangle = walk(full, owners, start)
        if triangle is None and crossed[-1] == start:
            seen.update(crossed)
            got["closed"] += 1
            loops.append(("closed", crossed, None))
    assert dict(got) == ends, f"{title}: loops end as {dict(got)}"
    return full, width, height, inside, loops, total


def draw(panel, left, top_y, unit=46):
    title, faces, n_in, n_out, tris, lr, poles, ends = panel
    full, width, height, inside, loops, total = check(*panel)
    x0 = left + (400 - (width + 2) * unit) / 2 + unit
    y0 = top_y + 92
    at = lambda p: (x0 + p[0] * unit, y0 + p[1] * unit)
    xy = lambda ps: " ".join(f"{x:.1f},{y:.1f}" for x, y in map(at, ps))
    pole_text = ", ".join(f"{n} of {v} edges" for v, n in sorted(poles.items()))
    parity = "even" if total % 2 == 0 else "odd"
    out = [f'<text x="{left + 200}" y="{top_y + 24}" class="title">{title}</text>',
           f'<text x="{left + 200}" y="{top_y + 46}">loops in {n_in} · out {n_out} · triangles {tris}</text>',
           f'<text x="{left + 200}" y="{top_y + 63}">poles: {pole_text}</text>',
           f'<text x="{left + 200}" y="{top_y + 80}">border of the change: {n_in}+{n_out}+{lr[0]}+{lr[1]} = {total} edges, {parity}</text>']
    for k, f in enumerate(full):
        fill = "#ffc87a" if len(f) == 3 else "#f7f7f7" if k < len(faces) else "#e2e2e2"
        out.append(f'<polygon points="{xy(f)}" fill="{fill}" stroke="#333" stroke-width="1.3" stroke-linejoin="round"/>')
    for kind, crossed, triangle in loops:
        mids = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in crossed]
        if triangle is not None:
            mids.append(tuple(sum(c) / 3 for c in zip(*full[triangle])))
        out.append(f'<polyline points="{xy(mids)}" fill="none" stroke="{COLOURS[kind]}" stroke-width="5" opacity="0.55" stroke-linejoin="round" stroke-linecap="round"/>')
    for p, v in sorted(inside.items()):
        if v != 4:
            x, y = at(p)
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{"#1f5fbf" if v < 4 else "#c62828"}"/><text x="{x:.1f}" y="{y + 4:.1f}" class="pole">{v}</text>')
    return "\n".join(out)


def main():
    w, h = 400, 400
    body = [draw(panel, (i % 4) * w, (i // 4) * h) for i, panel in enumerate(PATTERNS)]
    lx, ly = 3 * w + 50, h + 40
    legend = [("#1f5fbf", "3-edge pole (N)"), ("#c62828", "5-edge pole (E)"), (COLOURS["through"], "loop that goes through"),
              (COLOURS["back"], "loop that turns back or closes"), (COLOURS["side"], "loop that leaves by a side"), (COLOURS["triangle"], "loop that ends in a triangle")]
    for i, (colour, text) in enumerate(legend):
        body.append(f'<rect x="{lx}" y="{ly + 30 * i}" width="22" height="14" rx="3" fill="{colour}"/><text x="{lx + 32}" y="{ly + 30 * i + 12}" class="key">{text}</text>')
    notes = ["Grey columns: the grid around the pattern.", "All quads need an even border.", "So 2 to 1 and 3 to 2 cannot be",
             "all quads inside their own two sides:", "a triangle, or one loop more out of a side.", "Round a tube there are no sides:",
             "rings of n and m points join with quads", "only when n + m is even."]
    body += [f'<text x="{lx}" y="{ly + 210 + 19 * i}" class="key">{t}</text>' for i, t in enumerate(notes)]
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{4 * w}" height="{2 * h}" viewBox="0 0 {4 * w} {2 * h}">',
           '<style>text{font:13px sans-serif;fill:#222;text-anchor:middle}.title{font-size:16px;font-weight:bold}'
           '.pole{font-size:11px;font-weight:bold;fill:#fff}.key{text-anchor:start}</style>',
           '<rect width="100%" height="100%" fill="#fff"/>', *body, "</svg>"]
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reductions.svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg) + "\n")
    print(f"{len(PATTERNS)} patterns checked, {path} written")


if __name__ == "__main__":
    main()
