"""Fewer quads with the flow of a professional mesh (rule P30): whole strips of quads are closed, the least needed first."""
import sys

import numpy as np

from mesh import around, borders, edges_of, key, quality


def strips(faces):
    """The edges of every strip of quads."""
    of, seen, out = edges_of(faces), set(), []

    def go(e, k, first):
        way = []
        while len(faces[k]) == 4:
            e2 = key(*[i for i in faces[k] if i not in e])
            if e2 == first:
                return way, True
            way.append(e2)
            on = [n for n in of[e2] if n != k]
            if not on:
                break
            e, k = e2, on[0]
        return way, False
    for e in of:
        if e not in seen:
            way, ring = go(e, of[e][0], e)
            if not ring and len(of[e]) == 2:
                way = go(e, of[e][1], e)[0][::-1] + [e] + way
            else:
                way = [e] + way
            way = list(dict.fromkeys(way))
            seen |= set(way)
            out.append(way)
    return out


def closed_ring(strip, faces):
    """Whether a strip goes round and comes back: as many quads on it as edges."""
    on = set(strip)
    return sum(sum(key(f[i - 1], f[i]) in on for i in range(len(f))) == 2 for f in faces) == len(strip)


def reduced(p, faces, quads, wanted, least, middle=lambda i: False, kept=(), guard=(), first=(), tube=0):
    """The faces with about `quads` left, and for every new point the old ones that became one.

    wanted: the length an edge should have at a place. least: the fewest edges an opening may keep, by its middle and count now.
    kept, guard: edges whose strips stay. first: edges of which only those in `kept` may be left; their strips go before all.
    tube: the fewest quads a closed ring may keep, for fingers."""
    whole = lambda fs: len({i for f in fs for i in f}) - len(edges_of(fs)) + len(fs)
    kind = whole(faces)
    kept, guard, base = set(kept), set(guard), set(first)
    at = {i: p[i].copy() for f in faces for i in f}
    groups = {i: [i] for i in at}

    def close(strip):
        parent = {}

        def root(i):
            while parent.get(i, i) != i:
                i = parent[i]
            return i
        for a, b in strip:
            a, b = root(a), root(b)
            if a != b:
                a, b = (b, a) if middle(b) and not middle(a) else (a, b)
                parent[b] = a
        new = []
        for f in faces:
            q = [root(i) for i in f]
            q = [i for n, i in enumerate(q) if i != q[n - 1]]
            if len(q) > 2:
                if len(set(q)) < len(q):
                    return None
                new.append(q)
        near, of = around(new), edges_of(new)
        rim = {i for e, k in of.items() if len(k) == 1 for i in e}
        one = {}
        for i in at:
            one.setdefault(root(i), []).append(i)
        if (max(map(len, of.values())) > 2 or whole(new) != kind or len({tuple(sorted(f)) for f in new}) < len(new)
                or any(len(n) < 3 for i, n in near.items() if i not in rim) or max(map(len, near.values())) > 6
                or any(middle(i) and np.ptp([at[j][0] for j in g]) > .02 for i, g in one.items())):
            return None
        if any(len(loop) < least(np.mean([at[i] for i in loop], 0)) for loop in borders(new)):
            return None
        if tube and any(len(s) < tube for s in strips(new) if closed_ring(s, new)):
            return None
        return new, one, root

    while len(faces) > quads or base - kept:
        cost = []
        for s in strips(faces):
            if not (kept | guard) & set(s):
                far = np.array([np.linalg.norm(at[a] - at[b]) / wanted((at[a] + at[b]) / 2) for a, b in s])
                cost.append((np.sqrt((far ** 2).mean()) + .175 * far.max() - 99 * bool(base & set(s)), s))
        for _, s in sorted(cost, key=lambda c: c[0]):
            done = close(s)
            if done:
                break
        else:
            sys.exit(f"no strip can be closed any more: {len(faces)} quads")
        faces, one, root = done
        kept, base, guard = ({key(root(a), root(b)) for a, b in e if root(a) != root(b)} for e in (kept, base, guard))
        for r, g in one.items():
            groups[r] = [j for i in g for j in groups[i]]
            line = [j for j in groups[r] if middle(j)]
            at[r] = p[line].mean(0) if line else p[groups[r]].mean(0)
            for i in g:
                if i != r:
                    del at[i], groups[i]
    ids = {i: n for n, i in enumerate(sorted(at))}
    return [[ids[i] for i in f] for f in faces], [groups[i] for i in sorted(at)]


def relieved(at, faces, but=(), most=5):
    """The faces with no point of more than `most` edges, `but` for some: an edge between two quads is turned, which takes one from its two ends and
    gives one to two others. Of the turns that serve, the one that leaves the two quads flattest and squarest."""
    faces = [list(f) for f in faces]
    for _ in range(4 * len(faces)):
        near, of = around(faces), edges_of(faces)
        rim = {i for e, k in of.items() if len(k) == 1 for i in e}
        count = {i: len(n) + (i in rim) for i, n in near.items()}         # on the border, one more of the piece that is joined there
        over = [i for i in near if count[i] > most and i not in but]
        if not over:
            return faces
        turns = []
        for v in over:
            for u in near[v]:
                on = of[key(u, v)]
                if len(on) != 2 or len(near[u]) < (4 if u not in rim else 3) or any(len(faces[k]) != 4 for k in on):
                    continue
                # the two quads as one hexagon: v ... u ...
                a, b = (faces[k] for k in on)
                a, b = (a, b) if a[(a.index(v) + 1) % 4] == u else (b, a)
                a, b = (q[q.index(s):] + q[:q.index(s)] for q, s in ((a, u), (b, v)))
                six = [u, a[1], a[2], v, b[1], b[2]]
                if len(set(six)) < 6:
                    continue
                for x in (1, 2):
                    new = [[six[(x + n) % 6] for n in range(4)], [six[(x + 3 + n) % 6] for n in range(4)]]
                    ends = six[x], six[x + 3]
                    if key(*ends) in of or any(count[e] >= most for e in ends):
                        continue
                    twist, long = quality(at, new)
                    turns.append((max(twist) / 35 + max(long) / 4, on, new))
        if not turns:
            sys.exit(f"{len(over)} points of more than {most} edges cannot be relieved")
        _, on, new = min(turns, key=lambda t: t[0])
        for k, q in zip(on, new):
            faces[k] = q
    sys.exit("the turns of edges do not end")
