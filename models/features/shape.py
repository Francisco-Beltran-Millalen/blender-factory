"""What the features that move the head share (`attach = "shape"`): handles on points of the head, and a smooth move of the rest.

A handle is a point of the mesh and its move [out, back, up] in head heights. The points between follow over the edges of the mesh,
not through space: so a feature lands the same on a head that another one has already changed, and does not drag what only is near."""
import numpy as np

from feature import reshaped

TENSION = .35               # 0: the smoothest surface through the handles, which may swing past them; more: closer to a stretched skin


class Skin:
    def __init__(self, host):
        self.host, self.p = host, host.points
        mark = host.landmarks
        self.unit = mark["crown"][2] - mark["chin"][2]
        self.near = [set() for _ in self.p]
        for f in host.faces:
            for i in range(len(f)):
                self.near[f[i - 1]].add(f[i])
                self.near[f[i]].add(f[i - 1])
        self.middle = np.abs(self.p[:, 0]) < 1e-9

    def at(self, name):
        """The point of the mesh that carries a landmark."""
        return int(np.argmin(np.linalg.norm(self.p - self.host.landmarks[name], axis=1)))

    def ring(self, points, rings=1):
        """The points that many edges round some, without them."""
        got = set(points)
        for _ in range(rings):
            got |= {j for i in got for j in self.near[i]}
        return got - set(points)

    def under_throat(self):
        return set(np.where(self.p[:, 2] <= self.host.landmarks["throat"][2])[0].tolist()) | set(self.host.ports["neck"])

    def move(self, handles, reach, hold=()):
        """The head with the handles moved. Free: the points within `reach` edges of a handle, not in `hold`, not from the throat down."""
        hold = (set(hold) - set(handles)) | self.under_throat()
        free = (set(handles) | self.ring(handles, reach)) - set(handles) - hold

        # the whole head, both halves: a point on the middle line is its own twin
        n = len(self.p)
        twin = np.arange(n) + n
        twin[self.middle] = np.arange(n)[self.middle]
        used = np.unique(np.r_[np.arange(n), twin])
        number = np.full(2 * n, -1)
        number[used] = np.arange(len(used))
        full = lambda i: number[i]
        lap = np.zeros((len(used), len(used)))
        for i in range(n):
            for j in self.near[i]:
                for a, b in ((full(i), full(j)), (full(twin[i]), full(twin[j]))):
                    lap[a, b] = -1
        np.fill_diagonal(lap, 0)
        np.fill_diagonal(lap, -lap.sum(1))

        step = np.zeros((len(used), 3))
        for i, v in handles.items():
            if self.host.points[i][2] <= self.host.landmarks["throat"][2]:
                continue
            step[full(i)] = v
            step[full(twin[i])] = np.multiply(v, [-1, 1, 1])
        loose = sorted({full(k) for i in free for k in (i, twin[i])})
        if loose:
            fixed = np.ones(len(used), bool)
            fixed[loose] = False
            energy = lap.T @ lap + TENSION * lap
            step[loose] = np.linalg.solve(energy[np.ix_(loose, loose)], -energy[np.ix_(loose, fixed)] @ step[fixed])
        move = step[:n] * self.unit
        move[np.abs(move) < 1e-7] = 0
        move[self.middle, 0] = 0
        move[list(self.under_throat())] = 0
        p = self.p + move
        side = ~self.middle
        p[side, 0] = np.maximum(p[side, 0], np.minimum(self.p[side, 0], .004 * self.unit))
        return reshaped(self.host, p)

    def marked(self, moves, more=None):
        """Handles from a table: landmark, or a name of `more` (name -> point) -> [out, back, up]."""
        more = more or {}
        return {more[name] if name in more else self.at(name): np.array(v, float) for name, v in moves.items()}
