"""El cuerpo humano de MyoSim (`MyoFullBody`, paquete `musclemimic-models`, Apache 2.0) a la medida de un personaje.

De él salen los límites de cada articulación y cuánto acompañan la clavícula y el omóplato al subir el brazo: aquí no se
escribe ningún rango. Se le pide lo que tiene que lograr (un arma en un lugar, apuntando hacia un lado) y él decide cómo
se ponen los brazos.

Ejes: los del modelo y Blender, X a la izquierda del personaje, -Y al frente, Z arriba. Todo en el marco del pecho.
"""
from multiprocessing import get_context

import mujoco as mj
import musclemimic_models
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import least_squares

LADOS = {"Right": "r", "Left": "l"}
LIBRES = ("elv_angle", "shoulder_elv", "shoulder_rot", "elbow_flex", "pro_sup", "deviation", "flexion")
PESO_LUGAR, PESO_AGARRE, PESO_HOJA = 5.0, 60.0, 8.0
PESO_COMODO, PESO_TORSO = 0.15, 6.0
TORSO = (0.19, 0.175)
ARRANQUES = 12
HACIA_MENIQUE, MANGO_INCLINADO = 30.0, 20.0   # grados
# al resolver un clip entero
PESO_LUGAR_CLIP, PESO_FILO, PESO_ACELERA, PESO_SALTO = 12.0, 0.5, 5.0, 0.3
PESO_DELANTE, DELANTE = 20.0, -0.08   # las muñecas, por delante del pecho
PESO_LIMITE = 20.0
VUELTAS, PROCESOS = 25, 12


def unidad(v):
    return v / np.linalg.norm(v)


class CuerpoMyo:
    """`medidas`: por lado, los lugares en reposo de clavícula, hombro, codo y muñeca respecto del pecho."""

    def __init__(self, medidas):
        spec = mj.MjSpec.from_file(str(musclemimic_models.get_xml_path("myofullbody")))
        for lista in (spec.actuators, spec.tendons, spec.sensors, spec.keys):
            for x in list(lista):
                spec.delete(x)
        suelto = spec.compile()
        datos = mj.MjData(suelto)
        mj.mj_kinematics(suelto, datos)
        lugar = {suelto.body(i).name: datos.xpos[i].copy() for i in range(suelto.nbody)}
        for lado, l in LADOS.items():
            clavicula, hombro, codo, muneca = (np.asarray(p) for p in medidas[lado])
            largo = np.linalg.norm
            brazo = largo(codo - hombro) / largo(lugar["ulna_" + l] - lugar["humerus_" + l])
            antebrazo = largo(muneca - codo) / largo(lugar["lunate_" + l] - lugar["ulna_" + l])
            cintura = largo(hombro - clavicula) / largo(lugar["humerus_" + l] - lugar["clavicle_" + l])
            for hueso, escala in (("clavphant_", cintura), ("scapphant_", cintura), ("ulna_", brazo),
                                  ("radius_", antebrazo), ("lunate_", antebrazo)):
                b = spec.body(hueso + l)
                b.pos = b.pos * escala
        self.m = spec.compile()
        self.d = mj.MjData(self.m)
        self.q = self.m.qpos0.copy()
        self.libres = {lado: [self.m.joint(j + "_" + l).qposadr[0] for j in LIBRES] for lado, l in LADOS.items()}
        rangos = np.array([self.m.joint(j + "_" + l).range for l in LADOS.values() for j in LIBRES])
        self.minimo, self.maximo = rangos[:, 0], rangos[:, 1]
        # Medido en el modelo: `deviation` negativa inclina la mano hacia el meñique, y ahí sólo deja 10°, cuando una
        # muñeca llega a unos 30. Además el puño de la malla es rígido, con el mango a 90°, y una mano real lo inclina
        # dentro de la palma. Sin las dos cosas no se puede cortar con los brazos estirados.
        self.minimo[[LIBRES.index("deviation") + 7 * i for i in range(len(LADOS))]] = -np.radians(
            HACIA_MENIQUE + MANGO_INCLINADO)
        self.ligas = []
        for i in range(self.m.neq):
            if self.m.eq_type[i] == mj.mjtEq.mjEQ_JOINT and self.m.eq_obj2id[i] >= 0:
                self.ligas.append((self.m.jnt_qposadr[self.m.eq_obj1id[i]], self.m.jnt_qposadr[self.m.eq_obj2id[i]],
                                   self.m.eq_data[i, :5].copy()))
        self.hijas = np.array([h for h, _, _ in self.ligas])
        self.madres = np.array([m for _, m, _ in self.ligas])
        self.curvas = np.array([c for _, _, c in self.ligas])
        assert not set(self.hijas) & set(self.madres), "una liga cuelga de otra"
        self.poner(np.zeros(14))
        self.corrido = {lado: np.asarray(medidas[lado][0]) - self.hueso("clavicle", lado) for lado in LADOS}

    def hueso(self, nombre, lado):
        return self.d.body(nombre + "_" + LADOS[lado]).xpos.copy()

    def poner(self, x):
        """Las 14 articulaciones que se eligen; las otras (clavícula, omóplato) las decide el modelo con sus ligas."""
        for i, lado in enumerate(LADOS):
            self.q[self.libres[lado]] = x[7 * i:7 * i + 7]
        v = (self.q[self.madres] - self.m.qpos0[self.madres])[:, None] ** np.arange(5)
        self.q[self.hijas] = self.m.qpos0[self.hijas] + np.sum(self.curvas * v, axis=1)
        self.d.qpos[:] = self.q
        mj.mj_kinematics(self.m, self.d)

    def brazo(self, lado):
        """Hombro, codo y muñeca, y los ejes de la mano: dedos, pulgar y palma (columnas)."""
        c = self.corrido[lado]
        muneca, nudillo = self.hueso("lunate", lado), self.hueso("thirdmc", lado)
        dedos = unidad(self.hueso("3proxph", lado) - muneca)
        pulgar = self.hueso("secondmc", lado) - self.hueso("fifthmc", lado)
        pulgar = unidad(pulgar - dedos * (pulgar @ dedos))
        return (self.hueso("humerus", lado) + c, self.hueso("ulna", lado) + c, muneca + c,
                np.stack([dedos, pulgar, np.cross(dedos, pulgar)], axis=1), nudillo)

    def sostener(self, puno, hoja, separacion, agarre, semilla=0, partida=None):
        """Los dos brazos con un arma de mango `separacion` entre manos: la derecha en `puno`, el arma hacia `hoja`.
        `agarre[lado]` = (centro del puño y eje del arma, en los ejes de la mano). El arma puede girar sobre su largo y
        correrse un poco si así el cuerpo queda cómodo. Devuelve los ángulos y el error (metros, grados)."""
        hoja = unidad(np.asarray(hoja, float))
        medio, ancho = (self.minimo + self.maximo) / 2.0, (self.maximo - self.minimo) / 2.0

        def residuos(x):
            self.poner(x)
            r, centro = [], {}
            for lado in LADOS:
                hombro, codo, muneca, mano, _ = self.brazo(lado)
                centro[lado] = muneca + mano @ agarre[lado][0]
                r.append(PESO_HOJA * (mano @ agarre[lado][1] - hoja))
                for p in (codo, (codo + muneca) / 2.0):
                    dentro = 1.0 - np.hypot(p[0] / TORSO[0], p[1] / TORSO[1])
                    r.append([PESO_TORSO * max(0.0, dentro)])
            r.append(PESO_LUGAR * (centro["Right"] - puno))
            r.append(PESO_AGARRE * (centro["Left"] - centro["Right"] + hoja * separacion))
            r.append(PESO_COMODO * ((x - medio) / ancho) ** 3)
            return np.concatenate(r)

        azar = np.random.default_rng(semilla)
        partidas = [partida] if partida is not None else [
            medio + ancho * azar.uniform(-0.7, 0.7, len(medio)) for _ in range(ARRANQUES)]
        mejor = min((least_squares(residuos, p, bounds=(self.minimo, self.maximo), max_nfev=80) for p in partidas),
                    key=lambda s: s.cost)
        self.poner(mejor.x)
        manos = {lado: self.brazo(lado) for lado in LADOS}
        centros = {lado: manos[lado][2] + manos[lado][3] @ agarre[lado][0] for lado in LADOS}
        error = dict(lugar_m=float(np.linalg.norm(centros["Right"] - puno)),
                     agarre_m=float(np.linalg.norm(centros["Left"] - centros["Right"] + hoja * separacion)),
                     hoja_grados=max(float(np.degrees(np.arccos(np.clip(manos[lado][3] @ agarre[lado][1] @ hoja, -1,
                                                                        1)))) for lado in LADOS))
        return mejor.x, error

    def _residuos(self, x, meta, separacion, agarre):
        """Lo que le falta a un cuadro de un clip. `meta` = (puño, hoja, corte): hacia dónde corta la punta, 0 a 1."""
        puno, hoja, corte = meta
        medio, ancho = (self.minimo + self.maximo) / 2.0, (self.maximo - self.minimo) / 2.0
        self.poner(x)
        r, centro = [], {}
        for lado in LADOS:
            _, codo, muneca, mano, _ = self.brazo(lado)
            centro[lado] = muneca + mano @ agarre[lado][0]
            r.append(PESO_HOJA * (mano @ agarre[lado][1] - hoja))
            r.append([PESO_TORSO * max(0.0, 1.0 - np.hypot(p[0] / TORSO[0], p[1] / TORSO[1]))
                      for p in (codo, (codo + muneca) / 2.0)])
            r.append([PESO_DELANTE * max(0.0, muneca[1] - DELANTE)])
        fuerza = float(np.linalg.norm(corte))
        dedos = self.brazo("Right")[3][:, 0]
        r.append([PESO_FILO * (dedos @ corte - fuerza)])
        r.append(PESO_LUGAR_CLIP * (centro["Right"] - puno))
        r.append(PESO_AGARRE * (centro["Left"] - centro["Right"] + hoja * separacion))
        r.append(PESO_COMODO * ((x - medio) / ancho) ** 3)
        r.append(PESO_LIMITE * (np.maximum(0, x - self.maximo) + np.minimum(0, x - self.minimo)))
        return np.concatenate(r)

    def _candidatas(self, meta, separacion, agarre, semilla):
        medio, ancho = (self.minimo + self.maximo) / 2.0, (self.maximo - self.minimo) / 2.0
        azar = np.random.default_rng(semilla)
        salen = []
        for _ in range(ARRANQUES):
            s = least_squares(self._residuos, medio + ancho * azar.uniform(-0.7, 0.7, len(medio)), max_nfev=40,
                              bounds=(self.minimo, self.maximo), args=(meta, separacion, agarre), ftol=1e-4)
            salen.append((s.cost, s.x))
        return salen

    def recorrer(self, metas, separacion, agarre, claves):
        """Los brazos de un clip entero: `metas` = [(puño, hoja, corte)] por cuadro. En cada cuadro de `claves` busca
        varias formas de poner los brazos, elige la cadena que menos salta de una a otra, y desde ahí mejora todos los
        cuadros a la vez pagando por la aceleración de cada articulación."""
        claves = sorted(claves)
        with get_context("fork").Pool(min(len(claves), PROCESOS)) as grupo:
            candidatas = grupo.starmap(self._candidatas, [(metas[k], separacion, agarre, k) for k in claves])
        costo, vino = [np.array([c for c, _ in candidatas[0]])], []
        for antes, ahora in zip(candidatas, candidatas[1:]):
            salto = np.array([[PESO_SALTO * np.sum((x1 - x0) ** 2) for _, x0 in antes] for _, x1 in ahora])
            total = salto + costo[-1]
            vino.append(total.argmin(axis=1))
            costo.append(total.min(axis=1) + [c for c, _ in ahora])
        i = int(costo[-1].argmin())
        camino = [i]
        for v in reversed(vino):
            i = int(v[i])
            camino.append(i)
        elegidas = np.array([candidatas[k][i][1] for k, i in enumerate(reversed(camino))])
        n, m = len(metas), elegidas.shape[1]
        x = PchipInterpolator(claves, elegidas, axis=0)(np.arange(n))

        suave = PESO_ACELERA * np.diff(np.eye(n), 2, axis=0)
        suave = np.kron(suave.T @ suave, np.eye(m))

        def cuadros(x):
            return [self._residuos(x[f], metas[f], separacion, agarre) for f in range(n)]

        def total(r, x):
            return sum(float(v @ v) for v in r) + float(x.ravel() @ suave @ x.ravel())
        freno, r = 1e-2, cuadros(x)
        mejor = total(r, x)
        for _ in range(VUELTAS):
            H, g = suave.copy(), suave @ x.ravel()
            for f in range(n):
                J = np.empty((len(r[f]), m))
                for k in range(m):
                    y = x[f].copy()
                    y[k] += 1e-5
                    J[:, k] = (self._residuos(y, metas[f], separacion, agarre) - r[f]) / 1e-5
                t = slice(f * m, f * m + m)
                H[t, t] += J.T @ J
                g[t] += J.T @ r[f]
            bajo = False
            while freno < 1e6:
                paso = np.linalg.solve(H + freno * np.eye(n * m), -g).reshape(n, m)
                y = np.clip(x + paso, self.minimo, self.maximo)
                ry = cuadros(y)
                nuevo = total(ry, y)
                if nuevo < mejor:
                    bajo = mejor - nuevo > 1e-4 * mejor
                    x, r, mejor, freno = y, ry, nuevo, freno / 5
                    break
                freno *= 6
            if not bajo:
                break
        errores = []
        for i, (puno, hoja, _) in enumerate(metas):
            self.poner(x[i])
            manos = {lado: self.brazo(lado) for lado in LADOS}
            centros = {lado: manos[lado][2] + manos[lado][3] @ agarre[lado][0] for lado in LADOS}
            errores.append((np.linalg.norm(centros["Right"] - puno),
                            np.linalg.norm(centros["Left"] - centros["Right"] + hoja * separacion),
                            np.degrees(np.arccos(np.clip(manos["Right"][3] @ agarre["Right"][1] @ hoja, -1, 1)))))
        return x, np.array(errores)

    def angulos(self, x):
        return {lado: dict(zip(LIBRES, np.degrees(x[7 * i:7 * i + 7]).round())) for i, lado in enumerate(LADOS)}
