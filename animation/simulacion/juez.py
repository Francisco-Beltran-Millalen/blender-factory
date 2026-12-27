"""El juez: un muñeco con músculos de fuerza limitada intenta hacer una animación en un motor de física, y se ve si se cae.

Nada lo sostiene desde afuera. En cada instante elige las fuerzas de los pies (sólo empujan y no pasan el roce) y de las
articulaciones que mejor siguen la animación; lo que los pies no pueden sostener, no ocurre. Sólo es una herramienta del
taller: lo que se entrega sigue siendo la animación.

    simulacion/.venv/bin/python simulacion/juez.py simulacion/fichas/combo.toml simulacion/work/combo.npy [salida.npy]

La salida es lo que hizo el muñeco, para verlo al lado: `mover.py ficha salida.json --ya salida.npy`.
"""
import os
import sys
from pedir import leer

import mujoco as mj
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import nnls

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import mover  # noqa: E402
from mover import ADELANTE, G, GLB, LADOS, MITADES, PESO_ARMA, Humano, Glb, Movimiento, pose_del_clip  # noqa: E402

PASO, PARTES = 0.002, 4            # segundos entre decisiones, y en cuántas partes se integra cada una
ROCE = 0.8
DURO, BLANDO = 4e4, 300.0        # el suelo: N/m y N·s/m por punto
TIRA, FRENA = 400.0, 40.0        # cuánto corrige cada articulación lo que se aparta (1/s² y 1/s)
CENTRO_PESO = 10.0               # seguir al centro de masa va antes que copiar cada ángulo
APURO = 150.0                    # lo más que acelera para corregir, en 1/s²
CAIDA, VENCIDO = 0.15, 45.0      # se cae si la cadera baja esto (m) o el tronco se aparta esto (grados)
# lo que puede cada articulación en N·m: un adulto fuerte de 80 kg, llevado al peso y el largo del goblin
ESCALA = 0.5 * 0.72
FUERZA = {"columna": 300, "cuello": 60, "rumbo": 120, "elevacion": 120, "rotacion": 80, "codo": 90, "antebrazo": 25,
          "muneca": 25, "cadera": 300, "rodilla": 300, "tobillo": 200, "pie": 60, "dedos": 40}
PESOS = {"raiz": 1.0, "columna": 2.0, "cadera": 1.0, "rodilla": 1.0, "tobillo": 1.0, "pie": 1.0}     # el resto, 0,5


def armar(h, arma):
    """El mismo esqueleto con la espada pesando en la mano derecha, que es la que la lleva: la izquierda sólo la acompaña."""
    s = h.spec
    for j in s.joints:
        if not j.name.startswith("raiz"):
            j.armature = 0.003
    if arma:
        for a in MITADES:
            b = s.body("RightHand").add_body(pos=h.puntos["Right"]["mano"][1] + ADELANTE * a)
            b.explicitinertial, b.mass, b.ipos, b.inertia = True, PESO_ARMA / 2, np.zeros(3), np.full(3, 1e-5)
    return s.compile()


class Suelo:
    """Empuja cada punto del pie que se hunde y lo agarra hasta donde da el roce."""

    def __init__(self, m, d, h):
        self.m, self.d, self.T = m, d, h.T
        self.puntos = {l + " " + n: h.puntos[l][n] for l in LADOS for n in ("talon", "bola a", "bola b", "punta")}
        self.agarre = {}

    def lugar(self, nombre):
        hueso, corrido = self.puntos[nombre]
        i = self.m.body(hueso).id
        p = self.d.xpos[i] + self.d.xmat[i].reshape(3, 3) @ corrido
        J = np.empty((3, self.m.nv))
        mj.mj_jac(self.m, self.d, J, None, p, i)
        return p, J @ self.T, i

    def fuerza(self, v):
        total = np.zeros(self.T.shape[1])
        for nombre in self.puntos:
            p, J, _ = self.lugar(nombre)
            if p[2] >= 0:
                self.agarre.pop(nombre, None)
                continue
            u = J @ v
            n = max(0.0, -DURO * p[2] - BLANDO * u[2])
            ancla = self.agarre.setdefault(nombre, p[:2].copy())
            t = -DURO * (p[:2] - ancla) - BLANDO * u[:2]
            if np.linalg.norm(t) > ROCE * n:     # resbala
                t *= ROCE * n / max(np.linalg.norm(t), 1e-9)
                self.agarre[nombre] = p[:2].copy()
            total += J.T @ np.append(t, n)
        return total


def centro(h, x, arma):
    h.poner(x)
    P, kilos = [], []
    for i in range(1, h.m.nbody):
        P.append(h.d.xipos[i] * h.m.body_mass[i])
        kilos.append(h.m.body_mass[i])
    for a in MITADES if arma else ():
        P.append(h.punto("RightHand", h.puntos["Right"]["mano"][1] + ADELANTE * a)[0] * PESO_ARMA / 2)
        kilos.append(PESO_ARMA / 2)
    return np.sum(P, 0) / np.sum(kilos)


def juzgar(h, mov, q):
    m = armar(h, any(mov.arma))
    d, T = mj.MjData(m), h.T
    suelo = Suelo(m, d, h)
    # el juez y `mover.py` tienen que pesar lo mismo en el mismo lugar, o la sentencia no significa nada
    d.qpos[:] = T @ q[len(q) // 2]
    mj.mj_kinematics(m, d)
    mj.mj_comPos(m, d)
    h.poner(q[len(q) // 2])
    P, _, kilos = mov.masas(any(mov.arma))
    if np.linalg.norm(d.subtree_com[0] - kilos @ P / kilos.sum()) > 1e-6:
        raise SystemExit("juez: el muñeco no pesa lo mismo que el modelo de mover.py")
    n = len(h.nombres)
    curva = CubicSpline(np.arange(len(q)) / mover.FPS, q, bc_type="clamped")
    dv, da = curva.derivative(1), curva.derivative(2)
    tope = np.array([np.inf] * 6 + [FUERZA[x.split()[0]] * ESCALA for x in h.nombres[6:]])
    # los brazos no tienen límite, sólo se informa lo que piden: con dos manos la espada se gira haciendo palanca entre
    # ellas, y esa palanca no está en el muñeco. Lo que se juzga es si las piernas y el tronco sostienen el movimiento
    limite = np.where([x.split()[0] in ("rumbo", "elevacion", "rotacion", "codo", "antebrazo", "muneca", "cuello")
                       for x in h.nombres], np.inf, tope)
    peso = np.array([PESOS.get(x.split()[0], 0.5) for x in h.nombres])
    x, v = q[0].copy(), dv(0)
    M, Jv = np.empty((m.nv, m.nv)), np.empty((3, m.nv))
    centros = CubicSpline(np.arange(len(q)) / mover.FPS, [centro(h, x, any(mov.arma)) for x in q], bc_type="clamped")

    def estado():
        d.qpos[:], d.qvel[:] = T @ x, T @ v
        mj.mj_fwdPosition(m, d)
        mj.mj_fwdVelocity(m, d)
        mj.mj_fullM(m, d, M)
        return T.T @ M @ T, T.T @ d.qfrc_bias
    hecho, usado, cadera, cayo = [], np.zeros(n), [], None
    total = int(round((len(q) - 1) / mover.FPS / PASO))
    peso_total = m.body_mass.sum() * G
    for paso in range(total + 1):
        t = paso * PASO
        Mr, hr = estado()
        hecho.append(x.copy())
        baja = curva(t)[2] - x[2]
        cadera.append(np.linalg.norm(curva(t)[:3] - x[:3]))
        tronco = d.xmat[m.body("Chest").id].reshape(3, 3)[:, 2].copy()
        h.poner(curva(t))
        vence = np.degrees(np.arccos(np.clip(tronco @ h.d.xmat[h.id["Chest"]].reshape(3, 3)[:, 2], -1, 1)))
        if baja > CAIDA or vence > VENCIDO:
            cayo = t
            break
        quiere = da(t) + np.clip(TIRA * (curva(t) - x) + FRENA * (dv(t) - v), -APURO, APURO)
        f = min(len(q) - 1, int(round(t * mover.FPS)))
        plan = mov.pisa[f]
        filas, lados, gen = [], [], []
        # el centro de masa manda: es lo que decide si se cae
        Jc = np.empty((3, m.nv))
        mj.mj_jacSubtreeCom(m, d, Jc, 0)
        antes = d.subtree_com[0].copy()
        Jcr = Jc @ T
        va = Jcr @ v
        d.qpos[:] = T @ (x + 1e-5 * v)     # lo que se acelera sólo por ir girando
        mj.mj_kinematics(m, d)
        mj.mj_comPos(m, d)
        mj.mj_jacSubtreeCom(m, d, Jc, 0)
        gira = (Jc @ T @ v - va) / 1e-5
        estado()
        quiere_c = centros(t, 2) + 100.0 * (centros(t) - antes) + 20.0 * (centros(t, 1) - va) - gira
        for nombre in suelo.puntos:
            p, Jr, i = suelo.lugar(nombre)
            if nombre not in plan:
                continue
            mj.mj_jacDot(m, d, Jv, None, p, i)
            filas.append(Jr)
            lados.append(-Jv @ d.qvel - 40.0 * Jr @ v - np.array([0, 0, np.clip(400.0 * (p[2] + 0.001), -100, 100)]))     # que baje y apriete
            if p[2] > 0.01:     # todavía no llega: no puede empujar
                continue
            for a in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                gen.append(Jr.T @ np.array([a[0] * ROCE * 0.9, a[1] * ROCE * 0.9, 1.0]) * peso_total)
        k = len(gen)
        B = np.array(gen).T if k else np.zeros((n, 0))
        # la cadera no tiene motor: su ecuación se cumple sólo con los pies, y por eso pesa mucho más que lo demás
        W = 100.0 / np.diag(Mr)[:6, None]
        Aq = [np.diag(peso), CENTRO_PESO * Jcr, W * Mr[:6]] + [2.0 * x for x in filas]
        Af = [np.zeros((n, k)), np.zeros((3, k)), -W * B[:6]] + [np.zeros((3, k)) for _ in filas]
        b = np.concatenate([peso * quiere, CENTRO_PESO * quiere_c, -W[:, 0] * hr[:6]] + [2.0 * x for x in lados])
        Aq, Af = np.vstack(Aq), np.vstack(Af)
        # si una articulación llega a su máximo se queda ahí, y las demás se reacomodan
        lleno = {}
        for _ in range(4):
            if lleno:
                i = np.array(sorted(lleno))
                w = 30.0 / np.diag(Mr)[i, None]
                Lq, Lf, lb = w * Mr[i], -w * B[i], w[:, 0] * (np.array([lleno[a] for a in i]) - hr[i])
                Cq, Cf, cb = np.vstack([Aq, Lq]), np.vstack([Af, Lf]), np.concatenate([b, lb])
                Cq[i], cb[i] = Cq[i] * 0.05, cb[i] * 0.05
            else:
                Cq, Cf, cb = Aq, Af, b
            Q, R = np.linalg.qr(Cq)
            if k:
                sobra = np.vstack([Cf - Q @ (Q.T @ Cf), 0.05 * np.eye(k)])
                fz = nnls(sobra, np.concatenate([cb - Q @ (Q.T @ cb), np.zeros(k)]), maxiter=400)[0]
            else:
                fz = np.zeros(0)
            acel = np.linalg.solve(R, Q.T @ (cb - Cf @ fz))
            torque = Mr @ acel + hr - B @ fz
            torque[:6] = 0.0
            if not lleno:
                usado = np.maximum(usado, np.abs(torque) / tope)
            nuevos = {a: np.sign(torque[a]) * limite[a] for a in np.flatnonzero(np.abs(torque) > 1.02 * limite) if a not in lleno}
            if not nuevos:
                break
            lleno.update(nuevos)
        torque = np.clip(torque, -limite, limite)
        for parte in range(PARTES):
            if parte:
                Mr, hr = estado()
            v = v + PASO / PARTES * np.linalg.solve(Mr, torque - hr + suelo.fuerza(v))
            x = x + PASO / PARTES * v
        if not np.isfinite(x).all() or np.abs(v).max() > 500:
            raise SystemExit("juez: la simulación reventó a los %.2f s; el resultado no vale" % t)
    hecho = np.array(hecho)
    cuadros = np.minimum(np.round(np.arange(len(q)) / mover.FPS / PASO).astype(int), len(hecho) - 1)
    return hecho[cuadros], cayo, np.array(cadera), usado


def cansancio(h, mov, q):
    """Cuánto de su fuerza máxima usa cada articulación para hacer la animación tal cual, con los pies repartiéndose el
    peso de la forma que menos cansa. Sentarse en el aire no tira a nadie: cansa, y es esto lo que lo muestra."""
    m = armar(h, any(mov.arma))
    d, T = mj.MjData(m), h.T
    suelo = Suelo(m, d, h)
    curva = CubicSpline(np.arange(len(q)) / mover.FPS, q, bc_type="clamped")
    tope = np.array([FUERZA[x.split()[0]] * ESCALA for x in h.nombres[6:]])
    abajo = [i for i, x in enumerate(h.nombres[6:]) if x.split()[0] in ("columna", "cadera", "rodilla", "tobillo")]
    M, salida = np.empty((m.nv, m.nv)), []
    for f in range(0, len(q), 2):
        t = f / mover.FPS
        d.qpos[:], d.qvel[:] = T @ curva(t), T @ curva(t, 1)
        mj.mj_fwdPosition(m, d)
        mj.mj_fwdVelocity(m, d)
        mj.mj_fullM(m, d, M)
        b = T.T @ (M @ (T @ curva(t, 2)) + d.qfrc_bias)
        B = [suelo.lugar(n)[1].T @ [x * ROCE, y * ROCE, 1.0] for n in mov.pisa[f]
             for x, y in ((1, 0), (-1, 0), (0, 1), (0, -1))]
        B = np.array(B).T if B else np.zeros((len(b), 1))
        filas = np.vstack([B[:6], 0.05 * (B[6:] / tope[:, None])[abajo]])
        y, _ = nnls(filas, np.concatenate([b[:6], 0.05 * (b[6:] / tope)[abajo]]), maxiter=800)
        salida.append(np.abs(b[6:] - B[6:] @ y) / tope)
    return np.array(salida)


def main():
    ficha = leer(sys.argv[1])
    glb = Glb(GLB)
    h = Humano(glb)
    q = np.load(sys.argv[2])
    mover.ritmo(mover.ritmo_de(q, ficha))
    mov = Movimiento(h, ficha)
    reposo = pose_del_clip(h, glb, ficha.get("empieza", "idle-loop"))
    mov.preparar(mov.plantar(reposo) if "postura" in ficha else reposo)
    hecho, cayo, cadera, usado = juzgar(h, mov, q)
    print("juez: %s" % ("SE CAE a los %.2f s" % cayo if cayo is not None else "queda en pie"))
    print("   la cadera se aparta de la animación %.0f mm de media y %.0f en el peor momento" % (
        1000 * cadera.mean(), 1000 * cadera.max()))
    usa = cansancio(h, mov, q)
    for parte in ("rodilla", "cadera flexion", "tobillo", "columna flexion"):
        x = usa[:, [i for i, n in enumerate(h.nombres[6:]) if n.startswith(parte)]].max(1)
        print("   cansancio, %s: %.0f %% de su fuerza de media, %.0f %% en el peor 5 %%" % (
            parte, 100 * x.mean(), 100 * np.percentile(x, 95)))
    justos = [(u, n) for u, n in zip(usado, h.nombres) if u > 1]
    if justos:
        print("   pide más fuerza de la que hay en: " + ", ".join("%s (×%.1f)" % (n, u) for u, n in sorted(justos, reverse=True)[:6]))
    if len(sys.argv) > 3:
        np.save(sys.argv[3], hecho)


if __name__ == "__main__":
    main()
