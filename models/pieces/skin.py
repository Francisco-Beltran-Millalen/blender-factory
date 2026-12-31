"""Smooth weights and turns, for the poses in which a piece is tested."""
import numpy as np
from mathutils import Matrix


def harmonic(at, faces, fixed, ridge=0.):
    """A value for every point, smooth over the mesh between the points that are fixed, near ones counting more.

    ridge: added to the diagonal, so that a point in no face does not make the system singular."""
    n = len(at)
    pull = np.zeros((n, n))
    for f in faces:
        for i, j in zip(f, f[1:] + f[:1]):
            pull[i, j] = pull[j, i] = 1 / max(np.linalg.norm(at[i] - at[j]), 1e-6)
    system, known = np.diag(pull.sum(1) + ridge) - pull, np.zeros(n)
    for i, v in fixed.items():
        system[i], system[i, i], known[i] = 0, 1, v
    return np.linalg.solve(system, known)


def blended(at, share, pivot, degrees, axis):
    """Every point goes its share of the way to where the turn takes it, as with linear weights on two bones."""
    m = np.array(Matrix.Rotation(np.radians(degrees), 3, axis))
    return at + share[:, None] * ((at - pivot) @ m.T + pivot - at)


def bent(at, share, degrees, axis, pivot):
    """Every point turned by its share of the angle, as with several bones in the spine."""
    out = []
    for p, s in zip(at, share):
        m = np.array(Matrix.Rotation(np.radians(degrees * s), 3, axis))
        out.append(m @ (p - pivot) + pivot)
    return np.array(out)
