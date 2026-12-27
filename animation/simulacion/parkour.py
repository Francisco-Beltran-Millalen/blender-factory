"""Movimientos que corren, trepan y dan vueltas, con las reglas de `mover.py` y algunas más:

- tramos: partes de un clip que ya existe (el ciclo de carrera, el rodar de la Universal Animation Library) que el
  movimiento repite tal cual; entre un tramo y otro mandan los apoyos, las poses de paso y la física;
- apoyos en cualquier superficie: el borde de un muro, una pared, o la espalda al rodar. Una mano que agarra también tira;
- las reglas de esfuerzo de `cuerpo.toml` ([velocidad], [fuerza] y [empuje]): ningún hueso va más rápido que en un clip de
  animador, ninguna articulación carga más que en la carrera, un pie nunca tira de lo que pisa, para empujar hay que
  estirarse, la caída se absorbe según su altura, y el brazo libre equilibra a la pierna contraria o cuelga;
- en el aire nada empuja: ni el centro de masa ni el giro del cuerpo cambian solos. Una vuelta sale del despegue y de
  encogerse, no de girar la raíz.

    simulacion/.venv/bin/python simulacion/parkour.py simulacion/parkour/vuelta-adelante.toml simulacion/work/parkour/

Una tercera carpeta es de dónde partir (`simulacion/aprobados/parkour`): el movimiento guardado se corrige con las reglas de
ahora. Sin ella empieza de cero, y puede salir otro.

La ficha:
    entra / sale     el ciclo con que empieza y termina, y la fase (0 a 1): { clip = "run-loop", fase = 0.0, dura = 0.2 }
    tramo            un pedazo de clip en medio: { clip = "UAL1:Roll", desde, hasta, de, ritmo, y, z }
    pie              { lado, desde, hasta, en = [x, y, z], normal, punta, talon }: `en` es la base de los dedos
    mano             { lado, desde, hasta, en, normal, dedos, agarra }
                     `apoyo = "canto"`: el borde interno del pie; `en` es la base del dedo gordo, y `plana` los segundos
                     en que la planta termina de apoyarse
    fase             { intencion, lado, desde, hasta }: para qué se mueve esa pierna (`[intencion]` de `cuerpo.toml`)
    cuerpo           { desde, hasta }: el cuerpo entero puede apoyarse en lo que toque
    fino = false     se resuelve sólo a 30 por segundo: lo que resbala con medio cuerpo en el suelo se atasca a 60
    pose             { en, como, peso, ... grados }: una pose de paso, de `POSTURAS` o "clip@segundo"
                     `sigue = true`: se sostiene hasta la pose siguiente en vez de valer sólo en su instante
                     `mano_Left = { en, palma, dedos }`: dónde va la palma, desde el medio de los hombros y en los ejes del
                     mundo, hacia dónde mira y hacia dónde apuntan los dedos. Los ángulos del brazo salen de ahí
    porte = "firme"  cómo se para (`[porte]` de `cuerpo.toml`): hasta dónde ceden muñecas y muslos, y qué ancho pide el examen.
                     `apoya_manos = true`: las muñecas quedan libres, porque cargan contra el suelo
    quieto = true    termina donde empieza: `Root` no sigue a la cadera
    marca            { nombre = segundo }: momentos que el juego necesita y no se deducen (`cast`, `release`)
    cadera           { en, lugar }: por dónde pasa, sólo como punto de partida
    caja             { de, a }: los obstáculos

Ejes de Blender: X a la izquierda, -Y al frente, Z arriba, metros y segundos.
"""
import glob
import json
import os
import sys
import tomllib

import mujoco as mj
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import least_squares, nnls

import mover
from humano import A_BLENDER, ABAJO, ADELANTE, AQUI, LADOS, Humano, unidad
from mover import APOYO, CHOQUE, G, GLB, MANO_FUERZA, MANO_GIRO, Movimiento, espejo
from revisar_cuerpo import SEGMENTOS, UAL, C, Cuerpo, Glb, faltas

REPERTORIO = os.environ.get("REPERTORIO", "parkour")     # la carpeta de fichas: `parkour`, `magia`
TRABAJO = os.path.join(AQUI, "work", REPERTORIO)
REFERENCIAS = glob.escape(os.path.join(AQUI, "..", "referencias")) + "/Universal*/Unreal-Godot/%s_Standard_RM.glb"
ROCE = 1.0                      # zapatilla o mano sobre un muro
EXTREMO, TRAMO, PASO = 60.0, 3.0, 1.6    # pesos: los cuadros que empalman con el ciclo, un tramo, una pose de paso
EMPALME = 3                     # cuadros de cada extremo que son el ciclo, con su velocidad y su aceleración
GUIA, GUIA_TORSO, GUIA_CUELLO = 0.35, 3.0, 2.0     # pesos de seguir la línea entre poses
DERECHO, TORSO = 40.0, 12.0      # grados que se inclina el pecho mientras pisa un pie, y su peso: más allá se va de boca
AGACHA, CADERA_ALTA = 0.10, 25.0 # metros que baja la cadera para impulsarse o recibir, y su peso
AIRE = 0.03                     # lo que se aparta de un obstáculo todo lo que no se apoya en él: la malla es más ancha que las bolas
TOCA, ORILLA = 60.0, 0.25        # rodar o deslizarse es tocar el suelo con el tronco, salvo en ese primer y último trozo
MUSLO_ABRE, MUSLO_CIERRA, MUSLO = 48.0, -32.0, 25.0     # con el muslo arriba, abrirlo y girarlo gastan el mismo recorrido
PIEL, PALMA, AGARRE_EJE = 0.004, 6.0, 2.0
CARO = 0.0007                   # lo que cuesta empujar con una parte del cuerpo que no es mano ni pie
CERCA = 0.03                    # metros a los que una parte del cuerpo ya se apoya
LADO_PIE = 0.055                # del medio del cuerpo a cada pie, al correr
SUAVE = 0.006, 0.002            # el tirón y la aceleración cuestan menos que en un gesto quieto
RAPIDEZ_MAX, FUERZA, INTENCION, CADERA_DA = (C.CUERPO[k] for k in ("velocidad", "fuerza", "intencion", "cadera_por_direccion"))
SOSTIENE = 0.5      # cuánto pesa cada cuadro de una pose sostenida, frente a una de paso
LIVIANA = 0.15                  # inercia mínima de la muñeca y los dedos del pie
CERCA_MURO, CUELGA_QUIETO, PASA_PESO = 70.0, 12.0, 30.0     # pesos de [intencion]: cadera pegada al muro, colgar sin balancearse, peso sobre el pie de arriba
APUNTA = 0.8                    # parte de cada tope a la que apunta el solucionador, para no quedar justo en él
VELOZ, TIRON = 0.8, 0.014       # pesos de pasarse de velocidad (rad/s) y de aceleración (rad/s²)
AGUANTA, CARGA_SUELO = 45.0, 6.0# pesos de pedirle a una articulación, o a un apoyo, más de lo que da
RODILLA_EMPUJA = 24.0           # peso de que la rodilla se doble y se estire al empujar y al recibir
PIERNA_LIBRE = 24.0             # peso de que la pierna que no pisa pase recogida
GUIA_BRAZO, CUELGA, CONTRARIA, RETRASO = 0.12, 0.25, 0.6, 0.0012     # el brazo libre: seguir la línea entre poses, colgar, equilibrar a la pierna, ir detrás del tronco
VUELA = 0.1                     # segundos sin apoyo que ya son un salto y no un paso
ARTICULACIONES = {"Foot": "tobillo", "LowerLeg": "rodilla", "UpperLeg": "cadera", "UpperArm": "hombro", "LowerArm": "codo"}
CUERPO = [("Hips", (0, 0.01, 0.03), 0.095), ("Spine", (0, 0.01, 0.07), 0.10), ("Chest", (0, 0.01, 0.0), 0.11),
          ("Chest", (0, 0.01, 0.10), 0.11), ("Head", (0, -0.03, 0.10), 0.105), ("Head", (0, -0.02, 0.20), 0.105)]


def lados(**grados):
    """Las dos piernas o los dos brazos iguales."""
    return {n.replace("_", " ") + " " + l: v for n, v in grados.items() for l in LADOS}


BRAZOS_ATRAS = lados(rumbo=-55, elevacion=45, rotacion=0, codo=25)
BRAZOS_ARRIBA = lados(rumbo=75, elevacion=150, rotacion=0, codo=25)
BRAZOS_ADELANTE = lados(rumbo=80, elevacion=80, rotacion=0, codo=30)
POSTURAS = {
    "agrupado": {**lados(cadera_flexion=118, cadera_apertura=8, rodilla=128, tobillo=-10, rumbo=60, elevacion=52, rotacion=0, codo=75),
                 "columna flexion": 55, "cuello flexion": 25},
    "carga": {**lados(cadera_flexion=75, cadera_apertura=6, rodilla=85, tobillo=28), **BRAZOS_ATRAS, "columna flexion": 35,
              "cuello flexion": -25, "raiz inclina": 30},
    "estirado": {**lados(cadera_flexion=-5, cadera_apertura=4, rodilla=8, tobillo=-40), **BRAZOS_ARRIBA, "columna flexion": 5,
                 "cuello flexion": -5, "raiz inclina": 0},
    "abierto": {**lados(cadera_flexion=55, cadera_apertura=12, rodilla=60, tobillo=-10, rumbo=30, elevacion=80, codo=35),
                "columna flexion": 25, "cuello flexion": -10},
    "recibe": {**lados(cadera_flexion=45, cadera_apertura=7, rodilla=40, tobillo=5, rumbo=40, elevacion=50, codo=35),
               "columna flexion": 25, "cuello flexion": -10, "raiz inclina": 10},
    "hondo": {**lados(cadera_flexion=105, cadera_apertura=14, rodilla=115, tobillo=35, rumbo=60, elevacion=45, codo=30),
              "columna flexion": 45, "cuello flexion": -25, "raiz inclina": 25},
    "arqueado": {**lados(cadera_flexion=-18, cadera_apertura=5, rodilla=25, tobillo=-40), **BRAZOS_ARRIBA, "columna flexion": -18,
                 "cuello flexion": -45},
    "colgado": {**lados(cadera_flexion=12, cadera_apertura=5, rodilla=25, tobillo=-20, rumbo=80, elevacion=165, codo=12),
                "columna flexion": 5, "cuello flexion": -25, "raiz inclina": 0},
}
POSTURAS["zancada izquierda"] = {"cadera flexion Left": 85, "rodilla Left": 55, "tobillo Left": 5, "cadera flexion Right": -22,
                                 "rodilla Right": 45, "tobillo Right": -40, "rumbo Right": 80, "elevacion Right": 75, "codo Right": 50,
                                 "rumbo Left": -50, "elevacion Left": 55, "codo Left": 35, "columna flexion": 22, "cuello flexion": -18}


def reflejar(d):
    cambio = {"Left": "Right", "Right": "Left"}
    return {" ".join(cambio.get(p, p) for p in n.split()): -v if n in ("raiz giro", "raiz ladea", "columna giro", "columna lado", "cuello giro",
                                                                    "cuello lado") else v for n, v in d.items()}


POSTURAS["zancada derecha"] = reflejar(POSTURAS["zancada izquierda"])


class Clips:
    """Los clips de los que salen los tramos, pasados al cuerpo de `humano.py`, a 60 por segundo y con su avance."""

    def __init__(self, humano, orden):
        self.h, self.orden, self.glb, self.hechos = humano, orden, {}, {}

    def abrir(self, archivo):
        if archivo not in self.glb:
            self.glb[archivo] = Glb(GLB) if archivo == "goblin" else Glb(glob.glob(REFERENCIAS % archivo)[0], UAL)
        return self.glb[archivo]

    def __getitem__(self, nombre):
        if nombre not in self.hechos:
            os.makedirs(TRABAJO, exist_ok=True)
            guardado = os.path.join(TRABAJO, "clip_%s_%s.npy" % (nombre.replace(":", "_"), self.orden[1]))
            if not os.path.exists(guardado):
                np.save(guardado, self.pasar(nombre))
            self.hechos[nombre] = np.load(guardado)
        return self.hechos[nombre]

    def pasar(self, nombre):
        archivo, clip = nombre.split(":") if ":" in nombre else ("goblin", nombre)
        glb, h = self.abrir(archivo), self.h
        pose, cuerpo = glb.pose(clip), Cuerpo(glb)
        n = len(pose["Hips"][1])
        q = h.imitar(pose, cuerpo, np.arange(n))[:, :-1]
        escala = h.cuerpo.lugar["LeftUpperLeg"][1] / cuerpo.lugar["LeftUpperLeg"][1]
        q[:, :3] = 0
        for f in range(n):
            h.poner(q[f])
            q[f, :3] = A_BLENDER @ pose["Hips"][1][f] * escala - h.d.xpos[h.id["Hips"]]
        if archivo == "goblin":     # `imitar` no mira los dedos, y al despegar corriendo se doblan casi 70°
            for l in LADOS:
                m = np.swapaxes(pose[l + "Foot"][0], 1, 2) @ pose[l + "Toes"][0]
                reposo = cuerpo.giro[l + "Foot"].T @ cuerpo.giro[l + "Toes"]
                doblan = np.arctan2(m[:, 2, 1], m[:, 1, 1]) - np.arctan2(reposo[2, 1], reposo[1, 1])
                i = h.indice["dedos " + l]
                q[:, i] = np.clip(doblan, h.minimo[i], h.maximo[i])
        return q


class Parkour(Movimiento):
    def __init__(self, humano, ficha, clips):
        self.clips, self.apoyados, self.fuerzas = clips, None, {}
        super().__init__(humano, ficha)
        humano.poner(np.zeros(self.n))
        self.alto_total = humano.d.xpos[humano.id["Head"]][2] + 0.20
        raiz = [i for i, n in enumerate(humano.nombres) if n.startswith("raiz")]
        self.partes = [np.setdiff1d(p, raiz) for p in self.partes]
        # el hombro hacia atrás y el muslo que gira llegan antes al tope que cada ángulo por separado
        for i, n in enumerate(humano.nombres):
            if n.startswith("rumbo"):
                self.bajo[i] = np.radians(-44)
            if n in ("columna giro", "columna lado", "cuello giro", "cuello lado"):     # doblado hacia adelante, el tronco llega antes al tope
                self.bajo[i], self.sobre[i] = 0.7 * self.bajo[i], 0.7 * self.sobre[i]
            if n.startswith("cadera rotacion"):
                self.bajo[i], self.sobre[i] = np.radians(-22), np.radians(32)
        self.porte = C.CUERPO["porte"][ficha["porte"]] if "porte" in ficha else None
        if self.porte:
            for l in LADOS:
                for parte in ("muneca flexion", "muneca menique", "cadera rotacion"):
                    if parte.startswith("muneca") and ficha.get("apoya_manos"):
                        continue
                    i = humano.indice["%s %s" % (parte, l)]
                    self.bajo[i], self.sobre[i] = np.radians(self.porte[parte.replace(" ", "_")])
        inercia = humano.inercia.copy()     # la muñeca y los dedos del pie pesan tan poco que sacudirlos salía gratis
        for i, n in enumerate(humano.nombres):
            if n.startswith(("muneca", "dedos")):
                inercia[i] = max(inercia[i], LIVIANA)
        self.liso = SUAVE[0] * inercia, SUAVE[1] * inercia
        self.cajas = [(np.array(c["de"], float), np.array(c["a"], float)) for c in ficha.get("caja", [])]
        # el pie visto desde la base de sus dedos: cuánto hacia la punta y cuánto hacia la izquierda
        humano.poner(np.zeros(self.n))
        self.planta = {}
        for l in LADOS:
            p = {k: humano.punto(*humano.puntos[l][k])[0] for k in ("talon", "bola a", "bola b", "punta")}
            centro = (p["bola a"] + p["bola b"]) / 2
            largo = unidad((p["punta"] - p["talon"]) * [1, 1, 0])
            al_lado = np.array([-largo[1], largo[0], 0])
            self.planta[l] = {k: ((v - centro) @ largo, (v - centro) @ al_lado) for k, v in p.items()}
            humano.puntos[l].setdefault("bola", (l + "Foot", (humano.puntos[l]["bola a"][1] + humano.puntos[l]["bola b"][1]) / 2))
            adentro = max((humano.puntos[l][k][1] for k in ("bola a", "bola b")), key=lambda v: v[0] * LADOS[l])
            talon = humano.puntos[l]["talon"][1]
            humano.puntos[l].setdefault("canto", (l + "Foot", adentro))
            humano.puntos[l].setdefault("canto b", (l + "Foot", 0.45 * adentro + 0.55 * (talon + (adentro - humano.puntos[l]["bola"][1]) * 0.7)))
            humano.puntos[l].setdefault("palma", (l + "Hand", np.array([LADOS[l] * 0.03, 0.0, -0.06])))

    # --- la ficha ---

    def muestra(self, clip, s, vuelta=False):
        """La pose de un clip en el segundo `s`; los ciclos siguen avanzando."""
        q = self.clips[clip]
        x = np.atleast_1d(s) * 60.0
        ciclo = len(q) - 1
        vueltas = np.floor(x / ciclo + 1e-9) if clip.endswith("-loop") else np.zeros(len(x))
        x = np.clip(x - vueltas * ciclo, 0, ciclo)
        a = np.minimum(x.astype(int), ciclo - 1)
        u = (x - a)[:, None]
        r = q[a] * (1 - u) + q[a + 1] * u
        r[:, :3] += vueltas[:, None] * (q[-1, :3] - q[0, :3]) * [1, 1, 0]
        return r

    def tramos(self):
        """Todos los tramos en orden, con sus poses en cada cuadro y puestos en su lugar del camino."""
        d, lista = self.ficha["duracion"], []
        if "entra" in self.ficha:
            e = self.ficha["entra"]
            lista.append(dict(e, desde=0.0, hasta=e.get("dura", 0.1), de=self.segundo(e), extremo="entra"))
        lista += [dict(t) for t in self.ficha.get("tramo", [])]
        if "sale" in self.ficha:
            e = self.ficha["sale"]
            dura = e.get("dura", 0.1)
            lista.append(dict(e, desde=d - dura, hasta=d, de=self.segundo(e) - dura, extremo="sale"))
        for t in lista:
            a, b = int(round(t["desde"] * mover.FPS)), int(round(t["hasta"] * mover.FPS))
            t["cuadros"] = np.arange(a, b + 1)
            s = t.get("de", 0.0) + (self.t[a:b + 1] - self.t[a]) * t.get("ritmo", 1.0)
            if t["clip"].endswith("-loop"):
                largo = (len(self.clips[t["clip"]]) - 1) / 60.0
                s = s + (largo * np.ceil(-s[0] / largo) if s[0] < 0 else 0.0)
            t["q"] = self.muestra(t["clip"], s)
            t["vel"] = lambda k, t=t: (t["q"][k + 1] - t["q"][k])[:3] * mover.FPS if len(t["q"]) > 1 else np.zeros(3)
            if t.get("espejo"):
                orden, signo = espejo(self.h.nombres)
                t["q"] = t["q"][:, orden] * signo
        # cada tramo empieza donde dice su `y`, o hasta donde alcanza a llegar con la velocidad que trae
        lugar = np.array([0.0, lista[0].get("y", 0.0), 0.0])
        for i, t in enumerate(lista):
            q0 = t["q"][0].copy()
            if i:
                v = (lista[i - 1]["vel"](-2) + t["vel"](0)) / 2
                falta = (t["cuadros"][0] - lista[i - 1]["cuadros"][-1]) / mover.FPS
                lugar = lista[i - 1]["q"][-1, :3] + v * falta * self.ficha.get("avance", 1.0)
                lugar[0] = t.get("x", 0.0)
                if "y" in t:
                    lugar[1] = t["y"]
            g = np.radians(t.get("gira", 0.0))
            p = t["q"][:, :2] - q0[:2]
            t["q"][:, 0] = lugar[0] + np.cos(g) * p[:, 0] - np.sin(g) * p[:, 1] + (q0[0] if t.get("extremo") == "entra" else 0)
            t["q"][:, 1] = lugar[1] + np.sin(g) * p[:, 0] + np.cos(g) * p[:, 1]
            t["q"][:, 2] += t.get("z", 0.0)
            t["q"][:, 3] += g
            for eje in ("inclina", "ladea", "giro"):
                t["q"][:, self.h.indice["raiz " + eje]] += np.radians(t.get(eje, 0.0))
        return lista

    def segundo(self, e):
        return e.get("fase", 0.0) * (len(self.clips[e["clip"]]) - 1) / 60.0

    def preparar(self, reposo=None):
        h, F = self.h, self.F
        self.reposo = np.zeros(self.n)
        self.metas, self.ejes, self.pisa, self.alturas, self.junto = ([[] for _ in range(F)] for _ in range(5))
        self.pisa = [dict() for _ in range(F)]
        self.superficie = [dict() for _ in range(F)]
        self.golpes, self.reparto, self.arma = [], {}, [False] * F
        self.empuje, self.contornos = np.zeros((F, 3)), [None] * F
        self.libre, self.rueda = np.zeros(F, bool), np.zeros(F, bool)
        for c in self.ficha.get("cuerpo", []):
            a, b = self.cuadros(c)
            self.libre[a:b + 1] = True
            orilla = int(round(ORILLA * (b - a)))
            self.rueda[a + orilla:b - orilla + 1] = True
        self.lista = self.tramos()
        brazos = np.array([x.startswith(("rumbo", "elevacion", "rotacion", "codo", "antebrazo", "muneca")) for x in h.nombres])
        sabidos = {}     # cuadro: pose entera
        for t in self.lista:
            peso = np.full(self.n, t.get("peso", TRAMO))
            peso[:3] = 6.0 if ":" not in t["clip"] else 0.5     # los de otro cuerpo no dicen a qué altura va este
            n = len(t["q"])
            for k, f in enumerate(t["cuadros"]):
                sabidos[f] = t["q"][k]
                p = peso * 1.0
                lejos = k if t.get("extremo") == "entra" else n - 1 - k if t.get("extremo") == "sale" else None
                if lejos is not None and lejos < EMPALME * mover.FPS / 30:
                    p[:] = EXTREMO
                    p[:2] = 15 * EXTREMO     # en metros un error chico ya es otra velocidad: entraba a 4,8 m/s de una carrera a 6,1
                else:      # se suelta de a poco hacia lo que no es del clip; los brazos, a lo largo de todo el extremo
                    if lejos is not None:
                        u = 1 - lejos / max(1, n - 1)
                        p[brazos] *= u * u * (3 - 2 * u)
                    borde = [n - 1 - k] if t.get("extremo") == "entra" else [k] if t.get("extremo") == "sale" else [k, n - 1 - k]
                    p = p * min(1.0, (min(borde) + 1) / ((0.3 if t.get("extremo") == "sale" else 0.1) * mover.FPS))
                self.metas[f].append(("reposo", None, t["q"][k], p))
            if t.get("apoyos", True):
                self.apoyar(t)
        self.sabidos = sabidos
        self.pasos(sabidos)
        self.partida = self.camino(sabidos)
        guia = np.full(self.n, GUIA)     # lo que nadie pidió sigue la línea entre una pose y la siguiente, sobre todo el torso
        guia[:3], guia[3:6] = 0.0, GUIA_TORSO     # ni el cuerpo ni la cabeza se tuercen si nadie lo pidió
        for i, nombre in enumerate(self.h.nombres):
            if nombre.startswith(("columna", "cuello")):
                guia[i] = GUIA_TORSO if nombre.startswith("columna") else GUIA_CUELLO
        guia[brazos] = GUIA_BRAZO
        for f in range(F):
            if f not in sabidos:
                self.metas[f].append(("reposo", None, self.partida[f], guia))
        for a in self.ficha.get("pie", []):
            self.pisar(a)
        for m in self.ficha.get("mano", []):
            self.plantar_mano(m)
        for f in range(F):     # lo que ya no es del clip deja de tirar: un pie manda sobre la pose
            for nombre, p in self.pisa[f].items():
                lado, punto = nombre.split(" ", 1)
                self.metas[f].append((*h.puntos[lado][punto], p, APOYO))
        self.volar()
        # las reglas de estar de pie valen si nadie pidió otra cosa: rodar, colgarse o apoyar las manos
        self.erguido = np.array([(np.degrees(self.partida[f][4]) + 180) % 360 - 180 + np.degrees(self.partida[f][6]) * 0.6 for f in range(F)])
        self.pasa_por = [None] * F
        self.esforzar(sabidos)
        for c in self.ficha.get("cadera", []):
            if "peso" in c:
                h.poner(np.zeros(self.n))
                self.metas[int(round(c["en"] * mover.FPS))].append(("Hips", np.zeros(3), np.array(c["lugar"], float), c["peso"]))
        self.alto = [{l: 0.0 for l in LADOS} for _ in range(F)]
        for l in LADOS:
            aire = [f for f in range(F) if not any(k.startswith(l) and "palma" not in k and "dedos" not in k for k in self.pisa[f])]
            for g in np.split(aire, np.flatnonzero(np.diff(aire) > 1) + 1) if aire else []:
                for k, f in enumerate(g):
                    self.alto[f][l] = 0.0 if self.libre[f] else 0.025 * np.sin(np.pi * (k + 1) / (len(g) + 1))
        for m in self.ficha.get("mira", []):
            a, b = self.cuadros(m)
            for f in range(a, b + 1):
                self.ejes[f].append(("Head", None, np.array(m["lugar"], float), m.get("peso", mover.VISTA)))

    def cuadros(self, x):
        return int(round(x.get("desde", 0.0) * mover.FPS)), min(self.F - 1, int(round(x.get("hasta", 1e9) * mover.FPS)))

    def apoyar(self, t):
        """Los pies que el clip apoya: lo que está en el suelo y quieto."""
        z = t.get("z", 0.0)
        p = {}
        for q in t["q"]:
            self.h.poner(q)
            for l in LADOS:
                for k in ("talon", "bola a", "bola b", "punta"):
                    p.setdefault((l, k), []).append(self.h.punto(*self.h.puntos[l][k])[0])
        alto = 0.016 if ":" not in t["clip"] else 0.04
        for (l, k), v in p.items():
            v = np.array(v)
            rapidez = np.linalg.norm(np.gradient(v[:, :2], axis=0), axis=1) * mover.FPS if len(v) > 1 else np.zeros(len(v))
            toca = np.flatnonzero((v[:, 2] - z < alto) & (rapidez < 0.9))
            for g in np.split(toca, np.flatnonzero(np.diff(toca) > 1) + 1) if len(toca) else []:
                lugar = np.append(np.median(v[g, :2], axis=0), z)
                for i in g:
                    f = t["cuadros"][i]
                    self.pisa[f][l + " " + k] = lugar
                    self.superficie[f][l + " " + k] = (np.array([0, 0, 1.0]), False)

    def pasos(self, sabidos):
        self.claves_pose = {}
        h, siguen = self.h, {}
        for p in self.ficha.get("pose", []):
            f = int(round(p["en"] * mover.FPS))
            como, grados = p.get("como"), {k: v for k, v in p.items() if k not in ("en", "como", "peso", "espejo", "sigue")}
            if como and "@" in como:
                clip, s = como.split("@")
                q = np.degrees(self.muestra(clip, float(s))[0])
                base = {n: q[i] for i, n in enumerate(h.nombres) if i > 2 and n not in ("raiz giro",)}
            else:
                base = dict(POSTURAS[como]) if como else {}
            if p.get("espejo"):
                base = reflejar(base)
            gestos = {l: grados.pop("mano_" + l) for l in LADOS if "mano_" + l in grados}
            for k, v in grados.items():     # "rodilla" sola vale para las dos
                k = k.replace("_", " ")
                for n in (k,) if k in h.indice else [k + " " + l for l in LADOS] if k + " Left" in h.indice else ["raiz " + k]:
                    base[n] = v
            for l, gesto in gestos.items():
                base.update(self.brazo_a(l, gesto, base))
            self.claves_pose[f] = base
            if p.get("sigue"):
                siguen[f] = p.get("peso", 1.0) * PASO * SOSTIENE
            for n, v in base.items():
                peso = p.get("peso", 1.0) * PASO * (0.4 if n.startswith(("rumbo", "rotacion", "antebrazo")) and not any(n.endswith(l) for l in gestos) else 1.0)
                for g in (f - 1, f, f + 1) if mover.FPS > 30 else (f,):     # a 60 una pose dura lo mismo que a 30
                    if 0 <= g < self.F:
                        self.metas[g].append(("angulos", None, {n: v}, peso * (1 if mover.FPS == 30 else 0.6)))
        orden = sorted(self.claves_pose)
        for f, peso in siguen.items():     # sin esto la muñeca se cae entre dos poses iguales
            otra = orden[orden.index(f) + 1]
            de, a = self.claves_pose[f], self.claves_pose[otra]
            for g in range(f + 1, otra):
                u = (g - f) / (otra - f)
                self.metas[g].append(("angulos", None, {n: (1 - u) * de[n] + u * a[n] for n in de if n in a}, peso * (1 if mover.FPS == 30 else 0.6)))

    def brazo_a(self, l, gesto, base):
        """Los ángulos del brazo que llevan la palma adonde dice el gesto, lo más cerca posible de los de la pose anterior."""
        h, partes = self.h, ("rumbo", "elevacion", "rotacion", "codo", "antebrazo", "muneca flexion", "muneca menique")
        cuales = [h.indice["%s %s" % (p, l)] for p in partes]
        q = np.zeros(self.n)
        for n, v in base.items():
            q[h.indice[n]] = np.radians(v)
        h.poner(q)
        medio = np.mean([h.d.xpos[h.id[k + "UpperArm"]] for k in LADOS], axis=0)
        meta = medio + np.array(gesto["en"], float)
        previo = next((np.radians([v["%s %s" % (p, l)] for p in partes]) for _, v in sorted(self.claves_pose.items(), reverse=True)
                       if all("%s %s" % (p, l) in v for p in partes)), np.radians([20, 40, 0, 60, 0, 0, 0]))
        abajo, arriba = self.bajo[cuales] * 0.9, self.sobre[cuales] * 0.9

        def falta(x):
            q[cuales] = x
            h.poner(q)
            r = [12 * (h.punto(*h.puntos[l]["mano"])[0] - meta), 0.12 * (x - previo)]
            for cual, eje, peso in (("palma", np.array([LADOS[l], 0, 0]), 1.0), ("dedos", ABAJO, 0.7)):
                if cual in gesto:
                    r.append(peso * (h.eje(l + "Hand", eje)[0] - unidad(np.array(gesto[cual], float))))
            return np.concatenate(r)
        azar = np.random.default_rng(0)
        salidas = [previo] + [azar.uniform(np.maximum(abajo, -1.0), np.minimum(arriba, 2.2)) for _ in range(7)]
        mejor = min((least_squares(falta, np.clip(x, abajo + 1e-4, arriba - 1e-4), bounds=(abajo, arriba)) for x in salidas), key=lambda r: r.cost)
        falta(mejor.x)
        lejos = np.linalg.norm(h.punto(*h.puntos[l]["mano"])[0] - meta)
        if lejos > 0.06 and mover.FPS == 30:
            print("   gesto: la mano %s queda a %.0f cm de %s" % (l, 100 * lejos, gesto["en"]))
        return {"%s %s" % (p, l): float(np.degrees(v)) for p, v in zip(partes, mejor.x)}

    def camino(self, sabidos):
        """De dónde partir: los tramos tal cual, y entre ellos las poses de paso unidas por la curva más suave."""
        h = self.h
        q = np.empty((self.F, self.n))
        lugares = {int(round(c["en"] * mover.FPS)): c["lugar"] for c in self.ficha.get("cadera", [])}
        orilla = [f for f in sabidos if not (f - 1 in sabidos and f + 1 in sabidos)] + [f for f in sabidos]
        orilla = sorted(set(orilla))
        h.poner(np.zeros(self.n))
        base = h.d.xpos[h.id["Hips"]].copy()
        for i, n in enumerate(h.nombres):
            clave = {f: sabidos[f][i] for f in orilla}
            for f, p in self.claves_pose.items():
                if f not in clave and n in p:
                    clave[f] = np.radians(p[n])
            for f, p in lugares.items():
                if f not in clave and i < 3 and p[i] != "":
                    clave[f] = p[i] - base[i]
            fs = sorted(clave)
            q[:, i] = PchipInterpolator(fs, [clave[f] for f in fs])(np.arange(self.F)) if len(fs) > 1 else clave[fs[0]]
        return q

    def volar(self):
        """Sin apoyos la cadera parte de una parábola."""
        aire = [f for f in range(self.F) if not self.pisa[f] and not self.libre[f]]
        for g in np.split(aire, np.flatnonzero(np.diff(aire) > 1) + 1) if aire else []:
            a, b = g[0] - 1, g[-1] + 1
            if a < 0 or b >= self.F:
                continue
            T = (b - a) / mover.FPS
            for f in g:
                u = (f - a) / mover.FPS
                self.partida[f, 2] = self.partida[a, 2] + (self.partida[b, 2] - self.partida[a, 2]) * u / T + G / 2 * u * (T - u)

    def intenciones(self):
        """{(cuadro, lado): (intención, parte de la fase)} de lo que dice la ficha."""
        fases = {}
        for x in self.ficha.get("fase", []):
            if x["intencion"] == "conjurar":     # es de los brazos, no de una pierna
                continue
            if x["intencion"] not in INTENCION:
                raise ValueError("%s: no hay intención %s en cuerpo.toml" % (self.ficha["nombre"], x["intencion"]))
            a, b = self.cuadros(x)
            for f in range(a, b + 1):
                for l in [x["lado"]] if "lado" in x else LADOS:
                    fases[f, l] = (dict(INTENCION[x["intencion"]], nombre=x["intencion"]), (f - a) / max(1, b - a))
        return fases

    def pie_de(self, f, l):
        """Los puntos en que se apoya ese pie."""
        return [k for k in self.pisa[f] if k.startswith(l) and not k.endswith(("palma", "dedos"))]

    def lleva_apoyado(self, f, l):
        """Segundos desde que ese pie se apoyó."""
        a = f
        while a > 0 and self.pie_de(a - 1, l):
            a -= 1
        return (f - a) / mover.FPS

    def muro(self, p):
        """Distancia por el suelo a la pared más cercana, y hacia dónde se sale."""
        cerca = []
        for a, b in self.cajas:
            q = np.clip(p[:2], a[:2], b[:2])
            v = p[:2] - q
            d = np.linalg.norm(v)
            if d > 1e-6:
                cerca.append((d, np.append(v / d, 0.0)))
        return min(cerca, key=lambda x: x[0], default=(0.0, np.zeros(3)))

    def con_intencion(self, suma):
        """Las reglas que dependen de para qué se mueve cada pierna."""
        h, f = self.h, self.f
        for l in LADOS:
            if (f, l) not in self.fases:
                continue
            fase, u = self.fases[f, l]
            if "cerca" in fase and self.pie_de(f, l):
                p, D = h.punto("Hips", np.zeros(3))
                d, n = self.muro(p)
                if d > fase["cerca"]:
                    suma(d - fase["cerca"], n @ D, CERCA_MURO * np.sin(np.pi * u))     # entra y sale de a poco
            if "quieto" in fase and l == "Left":
                p = self.q[:2] - self.partida[f][:2]
                sobra = p - np.clip(p, -fase["quieto"], fase["quieto"])
                suma(sobra, np.eye(self.n)[:2], CUELGA_QUIETO * np.sin(np.pi * u))
            if "carga" in fase and self.pie_de(f, l):     # desde que el pie toca arriba, el peso va hacia él
                c, D = h.centro()
                pie = np.mean([self.pisa[f][k] for k in self.pie_de(f, l)], axis=0)
                v = (c - pie)[:2]
                largo = np.linalg.norm(v)
                if largo > 0.08:
                    suma(largo - 0.08, v / largo @ D[:2], PASA_PESO * min(1.0, (1 - u) / 0.1, self.lleva_apoyado(f, l) / 0.15))

    def esforzar(self, sabidos):
        """Entre qué ángulos va cada rodilla mientras empuja o recibe, y qué brazos están libres."""
        F, s = self.F, mover.FPS
        self.rodillas, self.hunde = [[] for _ in range(F)], np.zeros(F)
        e = {k: np.array(v, float) for x in ("volar", "impulsar", "recibir") for k, v in INTENCION[x].items() if k != "reglas"}
        self.fases = self.intenciones()
        self.libres = [[l for l in LADOS if not any(k in (l + " palma", l + " dedos") for k in self.pisa[f])] for f in range(F)]
        for x in self.ficha.get("fase", []):     # al conjurar un brazo no cuelga ni equilibra: hace el gesto
            if x["intencion"] == "conjurar":
                a, b = self.cuadros(x)
                for f in range(a, b + 1):
                    self.libres[f] = []
        # la pierna que no pisa se mueve cerca de lo que pide la pose: `partida` es la línea entre las poses
        self.piernas_libres, i = [[] for _ in range(F)], self.h.indice
        for f in range(F):
            for l in LADOS if f not in sabidos and not self.libre[f] else ():
                pared = l + " bola" in self.pisa[f]
                if pared:
                    self.piernas_libres[f].append((i["tobillo " + l], -9.0, np.radians(e["tobillo"])))
                pide = self.partida[f]
                if (f, l) in self.fases and "apertura" in self.fases[f, l][0]:
                    fase, u = self.fases[f, l]
                    u = min(1.0, u / fase["abre_en"])     # entra a la banda de a poco: primero se abre, después empuja
                    for cual in ("apertura", "rotacion"):
                        k, (bajo, alto) = i["cadera %s %s" % (cual, l)], np.radians(fase[cual])
                        self.piernas_libres[f].append((k, min(pide[k], bajo) * (1 - u) + bajo * u if u < 1 else bajo, alto))
                    continue
                for cual, margen in (("cadera apertura ", "libre_abre"), ("cadera rotacion ", "libre_gira")):
                    k, m = i[cual + l], np.radians(e[margen])
                    self.piernas_libres[f].append((k, min(pide[k], 0.0) - m, max(pide[k], 0.0) + m))
                if not any(k.startswith(l) and not k.endswith(("palma", "dedos")) for k in self.pisa[f]):
                    k = i["rodilla " + l]
                    self.piernas_libres[f].append((k, min(pide[k], np.radians(e["libre_rodilla"])), 9.0))
        ocupado = np.array([bool(p) for p in self.pisa]) | self.libre

        def entre(l, a, b, puntos):
            """La banda de la rodilla de `a` a `b`; `puntos`: (parte del tramo, [mínimo, máximo])."""
            us = [u for u, _ in puntos]
            for f in range(max(a, 0), min(b, F - 1) + 1):
                if f not in sabidos:
                    u = (f - a) / max(1, b - a)
                    self.rodillas[f].append((l, *(np.radians(np.interp(u, us, [p[i] for _, p in puntos])) for i in (0, 1))))
        for l in LADOS:
            pisa = [f for f in range(F) if not self.libre[f] and any(k.startswith(l) and not k.endswith(("palma", "dedos")) for k in self.pisa[f])]
            for g in np.split(pisa, np.flatnonzero(np.diff(pisa) > 1) + 1) if pisa else []:
                a, b = int(g[0]), int(g[-1])
                if any((f, l) in self.fases for f in (a, b)):     # trepar no es saltar: la rodilla la decide la cadera
                    continue
                pared = any(self.superficie[a + (b - a) // 2][k][0][2] < 0.7 for k in self.pisa[a + (b - a) // 2] if k.startswith(l + " bola"))
                antes, luego = (next((k for k in range(1, F) if not 0 <= f + d * k < F or ocupado[f + d * k]), F) - 1 for f, d in ((a, -1), (b, 1)))
                cayo, salta = antes >= VUELA * s and a > antes + 1, luego >= VUELA * s and b + luego + 1 < F
                largo = (b - a) / s
                if pared:
                    entre(l, a, b, ((0, e["pared_toca"]), (0.45, e["pared_cede"]), (1, e["pared_suelta"])))
                    continue
                if cayo:
                    alto = max(0.0, self.partida[a - antes - 1:a, 2].max() - self.partida[a, 2])
                    dobla = min(float(e["recibe_tope"]), float(e["recibe_cede"] + e["recibe_metro"] * alto))
                    fin = min(b, a + int(round(0.35 * s)))
                    entre(l, a, a + (fin - a) // 2, ((0, e["recibe_toca"] if alto > 0.25 else np.array([0.0, 140.0])), (1, np.array([dobla, 140.0]))))     # subirse a algo es llegar doblado
                    self.hunde[a:fin + 1] = 0.12 * min(1.5, alto)
                if salta:
                    if largo > 0.4:      # desde quieto
                        entre(l, b - int(round(0.2 * s)), b, ((0, e["parado_cede"]), (1, e["despega_suelta"])))
                    elif cayo:
                        entre(l, a + (b - a) // 2 + 1, b, ((0, np.array([0.0, 140.0])), (1, e["despega_suelta"])))
                    else:
                        entre(l, a + (b - a) // 3, b, ((0, e["despega_cede"]), (0.3, e["despega_cede"]), (1, e["despega_suelta"])))

    def pisar(self, a):
        """Un pie en su lugar. Sin `en`, cae debajo de donde va a estar la cadera a mitad del apoyo."""
        l = a["lado"]
        if a.get("agarra"):
            raise ValueError("%s: un pie no agarra, sólo empuja" % self.ficha["nombre"])
        desde, hasta = self.cuadros(a)
        n = unidad(np.array(a.get("normal", (0.0, 0.0, 1.0)), float))
        medio = self.partida[(desde + hasta) // 2, :2]
        en = np.array(a.get("en", (medio[0] - LADOS[l] * LADO_PIE, medio[1] + a.get("adelanta", 0.0), a.get("z", 0.0))), float)
        punta = np.array(a.get("punta", (0.0, -1.0, 0.0)), float)
        punta = unidad(punta - n * (punta @ n))
        al_lado = np.cross(n, punta)
        if a.get("apoyo") == "canto":     # contra una pared la punta puede ir en diagonal hacia ella
            self.pisar_de_canto(l, desde, hasta, n, en, unidad(np.array(a["punta"], float)) if n[2] < 0.7 else punta, a.get("plana"))
            return
        talon = a.get("talon", False)
        for f in range(desde, hasta + 1):
            if n[2] < 0.7:     # en una pared se pisa con la base de los dedos, y el tobillo da hasta donde puede
                self.pisa[f][l + " bola"], self.superficie[f][l + " bola"] = en, (n, False)
                self.ejes[f] += [(l + "Foot", ABAJO, -n, 3.0), (l + "Foot", ADELANTE, punta, 3.0)]
                continue
            for k, (x, y) in self.planta[l].items():
                if k == "talon":
                    if not talon or (isinstance(talon, list) and not talon[0] <= f / mover.FPS <= talon[1]):
                        continue
                nombre = l + " " + k
                self.pisa[f][nombre] = en + punta * x + al_lado * y
                self.superficie[f][nombre] = (n, False)

    def pisar_de_canto(self, l, desde, hasta, n, en, punta, plana):
        """El borde interno del pie. Contra una pared la planta mira abajo y un poco al muro; encima de algo, el pie llega
        con el borde de afuera levantado y termina plano en `plana` segundos."""
        largo = np.linalg.norm(self.h.puntos[l]["canto"][1] - self.h.puntos[l]["canto b"][1])
        afuera = -LADOS[l] * np.cross(n, punta)
        for f in range(desde, hasta + 1):
            for k, p in (("canto", en), ("canto b", en - punta * largo))[:1 if n[2] < 0.7 else 2]:     # en la pared, sólo el dedo gordo
                self.pisa[f][l + " " + k], self.superficie[f][l + " " + k] = p, (n, False)
            if n[2] < 0.7:
                planta = unidad(ABAJO - 0.6 * n)
            else:
                u = 1.0 if plana is None else np.clip((f - desde) / (plana * mover.FPS), 0, 1)
                planta = unidad(-n + 0.6 * (1 - u) * afuera)
            self.ejes[f] += [(l + "Foot", ABAJO, planta, 2.0), (l + "Foot", ADELANTE, punta, 2.0)]

    def plantar_mano(self, m):
        l = m["lado"]
        desde, hasta = self.cuadros(m)
        n = unidad(np.array(m.get("normal", (0.0, 0.0, 1.0)), float))
        que = "dedos" if m.get("agarra") else "palma"
        for f in range(desde, hasta + 1):
            nombre = l + " " + que
            self.pisa[f][nombre] = np.array(m["en"], float)
            self.superficie[f][nombre] = (n, bool(m.get("agarra")))
            self.ejes[f].append((l + "Hand", np.array([LADOS[l], 0, 0]), unidad(np.array(m.get("palma", -n), float)),
                                 AGARRE_EJE if m.get("agarra") else PALMA))
            if "dedos" in m:
                self.ejes[f].append((l + "Hand", ABAJO, unidad(np.array(m["dedos"], float)), 2.0))
        for k in range(1, int(0.12 * mover.FPS)):     # la mano ya viene mirando a lo que va a tocar
            if desde - k >= 0:
                self.ejes[desde - k].append((l + "Hand", np.array([LADOS[l], 0, 0]), -n, 1.0))

    # --- las reglas ---

    def bolas(self):
        """El cuerpo como bolas, para los obstáculos y para apoyarse al rodar: (nombre, hueso, corrido, radio)."""
        if not hasattr(self, "_bolas"):
            b = [("tronco%d" % i, h, np.array(c, float), r) for i, (h, c, r) in enumerate(CUERPO)]
            for l in LADOS:
                muslo, pierna, brazo, ante = (self.largo(l, x) for x in ("UpperLeg", "LowerLeg", "UpperArm", "LowerArm"))
                b += [(l + " muslo", l + "UpperLeg", 0.5 * muslo, 0.07), (l + " rodilla", l + "LowerLeg", 0.0 * pierna, 0.058),
                      (l + " pierna", l + "LowerLeg", 0.5 * pierna, 0.052), (l + " tobillo", l + "LowerLeg", pierna, 0.045),
                      (l + " hombro", l + "UpperArm", 0.15 * brazo, 0.06), (l + " codo", l + "LowerArm", 0.0 * ante, 0.045),
                      (l + " muneca", l + "LowerArm", ante, 0.035), (l + " dedos", *self.h.puntos[l]["dedos"], 0.02)]
                b += [(l + " " + k, *self.h.puntos[l][k], 0.0) for k in ("talon", "bola a", "bola b", "punta")]
            self._bolas = b
        return self._bolas

    def lejos(self, p):
        """Distancia de un punto a cada superficie y hacia dónde se sale: el suelo y las cajas."""
        yield p[2], np.array([0, 0, 1.0])
        for a, b in self.cajas:
            c, m = (a + b) / 2, (b - a) / 2
            d = np.abs(p - c) - m
            s = np.where(p >= c, 1.0, -1.0)
            if (d <= 0).all():
                i = int(np.argmax(d))
                n = np.zeros(3)
                n[i] = s[i]
                yield d[i], n
            else:
                v = np.maximum(d, 0)
                largo = np.linalg.norm(v)
                yield largo, s * v / largo

    def choques(self, suma, arma=False):
        super().choques(suma, arma)
        h = self.h
        pisa = self.pisa[self.f]
        for nombre, hueso, corrido, radio in self.bolas():
            p = h.d.xpos[h.id[hueso]] + h.d.xmat[h.id[hueso]].reshape(3, 3) @ corrido
            quieto = nombre in pisa or (nombre.split()[0] + " bola" in pisa and "bola" in nombre) or (nombre.split()[0] + " canto" in pisa and nombre.endswith(("talon", "bola a", "bola b", "punta", "tobillo"))) or (nombre.endswith(("dedos", "muneca")) and any(k in pisa for k in (
                nombre.split()[0] + " palma", nombre.split()[0] + " dedos")))
            planta = nombre.endswith(" dedos") and nombre.split()[0] + " palma" in pisa
            if quieto and not planta:
                continue
            for i, (d, n) in enumerate(self.lejos(p)):
                aire = radio + (AIRE if i else PIEL if radio else 0)
                if planta:     # la mano que se apoya no hunde los dedos
                    aire = 0.018
                if d < aire:
                    _, D = h.punto(hueso, corrido)
                    suma(d - aire, n @ D, CHOQUE)
        if self.rueda[self.f]:
            d, hueso, corrido, n = self.tronco()
            if d > 0:
                suma(d, n @ h.punto(hueso, corrido)[1], TOCA)
        for l in LADOS:
            i, j, k = (h.indice["cadera %s %s" % (x, l)] for x in ("rotacion", "apertura", "flexion"))
            arriba = max(np.sin(np.clip(self.q[k], 0, np.pi / 2)), 0) * 1.3 + max(self.q[k] - np.pi / 2, 0)     # con la rodilla sobre la cadera, gasta más
            gasta = self.q[i] + arriba * self.q[j]
            sobra = gasta - np.clip(gasta, np.radians(MUSLO_CIERRA), np.radians(MUSLO_ABRE))
            if sobra:
                suma(sobra, np.eye(self.n)[i] + arriba * np.eye(self.n)[j], MUSLO)
        # una pierna tampoco atraviesa a la otra
        for a, b in (("Left", "Right"), ("Right", "Left")):
            for hueso, corrido, r in ((a + "LowerLeg", np.zeros(3), 0.055), (a + "LowerLeg", 0.5 * self.largo(a, "LowerLeg"), 0.05),
                                      (a + "Foot", np.zeros(3), 0.045)):
                p, D = h.punto(hueso, corrido)
                for otro, r2 in (("UpperLeg", 0.07), ("LowerLeg", 0.05)):
                    largo = self.largo(b, otro)
                    i = h.id[b + otro]
                    R, o = h.d.xmat[i].reshape(3, 3), h.d.xpos[i]
                    c = np.clip((R.T @ (p - o)) @ largo / (largo @ largo), 0.1, 1.0) * largo
                    v = p - o - R @ c
                    d = np.linalg.norm(v)
                    if d < r + r2:
                        suma(d - r - r2, v / max(d, 1e-6) @ (D - h.punto(b + otro, c)[1]), CHOQUE)

    def tronco(self):
        """La parte del tronco que está más cerca de algo donde apoyarse: (distancia, hueso, corrido, hacia dónde se sale)."""
        h, cerca = self.h, []
        for nombre, hueso, corrido, radio in self.bolas():
            if nombre.startswith("tronco") or nombre.endswith("hombro"):
                d, n = next(self.lejos(h.d.xpos[h.id[hueso]] + h.d.xmat[h.id[hueso]].reshape(3, 3) @ corrido))
                cerca.append((d - radio, hueso, corrido, n))
        return min(cerca, key=lambda x: x[0])

    def cuadro(self, f, q):
        self.f, self.q = f, q
        salida = super().cuadro(f, q)
        articulaciones = {}
        for l in {k.split()[0] for k in self.pisa[f]}:
            for hueso in ARTICULACIONES:
                da = 1.0
                if hueso == "LowerLeg":     # muy doblada o casi recta da menos
                    da = float(np.interp(np.degrees(q[self.h.indice["rodilla " + l]]), (0, 60, 130), (0.6, 1.0, 0.6)))
                articulaciones[l + hueso] = (*self.h.punto(l + hueso, np.zeros(3)), da)
        if self.libre[f]:     # las partes que tocan algo también empujan
            c = []
            self.h.poner(q)
            for nombre, hueso, corrido, radio in self.bolas():
                p = self.h.d.xpos[self.h.id[hueso]] + self.h.d.xmat[self.h.id[hueso]].reshape(3, 3) @ corrido
                if nombre not in self.pisa[f]:
                    c += [(p - n * radio, n, False, float(np.clip(1 - (d - radio - PIEL) / CERCA, 0, 1))) for d, n in self.lejos(p)]
            return (*salida, c, self.huesos_del_cuadro, articulaciones)
        return (*salida, [], self.huesos_del_cuadro, articulaciones)

    def plantado(self, suma, f, q):
        """De la postura quedan la rodilla sobre el pie que pisa y el cuello, que lleva la cabeza."""
        h = self.h
        i = h.indice["cuello lado"]
        suma(q[i], np.eye(self.n)[i], 1.0)
        pies = [k for k in self.pisa[f] if k.endswith("bola a") and self.superficie[f][k][0][2] > 0.9]
        manos = any(k.endswith(("palma", "dedos")) for k in self.pisa[f])
        if pies and not (manos and self.erguido[f] > 35) and not self.libre[f]:
            v, D = h.eje("Chest", np.array([0, 0, 1.0]))
            falta = np.cos(np.radians(max(DERECHO, min(self.erguido[f], 90)))) - v[2]
            if falta > 0 and abs(self.erguido[f]) < 90:
                suma(falta, -D[2], TORSO)
            falta = self.partida[f][2] - AGACHA - self.hunde[f] - q[2]
            if falta > 0:
                suma(falta, -np.eye(self.n)[2], CADERA_ALTA)
        for lado in LADOS:
            if lado + " bola a" in self.pisa[f] and self.superficie[f][lado + " bola a"][0][2] > 0.9:
                (t, T), (b, B), (k, K) = h.punto(*h.puntos[lado]["talon"]), h.punto(*h.puntos[lado]["punta"]), h.punto(
                    lado + "LowerLeg", np.zeros(3))
                largo = unidad((b - t)[:2])
                al_lado = np.array([-largo[1], largo[0]])
                suma((k - t)[:2] @ al_lado, al_lado @ (K - T)[:2], mover.RODILLA_PIE / 2)

    def sostener(self, suma, apoyado):
        """El brazo que no se apoya equilibra a la pierna contraria y, si no, cuelga."""
        h, f = self.h, self.f
        for l, bajo, alto in self.rodillas[f]:
            i = h.indice["rodilla " + l]
            sobra = self.q[i] - np.clip(self.q[i], bajo, alto)
            if sobra:
                suma(sobra, np.eye(self.n)[i], RODILLA_EMPUJA)
        for i, bajo, alto in self.piernas_libres[f]:
            sobra = self.q[i] - np.clip(self.q[i], bajo, alto)
            if sobra:
                suma(sobra, np.eye(self.n)[i], PIERNA_LIBRE)
        self.con_intencion(suma)
        self.huesos_del_cuadro = x = self.segmentos()
        if self.libre[f] or abs(self.erguido[f]) > 60:
            return
        for l in self.libres[f]:
            v, D = x["brazo", l][0]
            suma(v - ABAJO, D, CUELGA)
        if len(self.libres[f]) == 2:
            (a, A), (b, B) = x["brazo", "Left"][0], x["brazo", "Right"][0]
            i, j = (h.indice["cadera flexion " + l] for l in ("Left", "Right"))
            D = -(A - B)[1]
            D[i] += 0.5 * np.cos(self.q[i])
            D[j] -= 0.5 * np.cos(self.q[j])
            suma(-(a - b)[1] + 0.5 * (np.sin(self.q[i]) - np.sin(self.q[j])), D, CONTRARIA)

    def segmentos(self):
        """Hacia dónde apunta cada brazo y cada pierna, desde su tronco y en el mundo, y cómo cambia."""
        h, salida = self.h, {}
        ejes = {t: [h.eje(t, v) for v in np.eye(3)] for t in ("Chest", "Hips")}
        for nombre, (desde, hasta, tronco) in SEGMENTOS.items():
            for l in LADOS:
                v, D = h.eje(l + desde, unidad(self.largo(l, desde)))
                salida[nombre, l] = ((np.array([c @ v for c, _ in ejes[tronco]]), np.stack([c @ D + v @ E for c, E in ejes[tronco]])), (v, D))
        return salida

    def rapidez(self, cuadros):
        """Lo que se pasa de velocidad o de aceleración, y el brazo que va detrás del tronco."""
        s, salida = mover.FPS, []
        orilla = int(EMPALME * s / 30)
        for (nombre, l) in cuadros[0][8]:
            v_max, a_max = np.radians(RAPIDEZ_MAX[nombre][0]) * APUNTA, np.radians(RAPIDEZ_MAX[nombre][1] * 1000) * APUNTA
            x = [c[8][nombre, l] for c in cuadros]
            for f in range(orilla, self.F - orilla):
                (a, A), (b, B), (c, D) = x[f - 1][0], x[f][0], x[f + 1][0]
                v = (b - a) * s
                largo = np.linalg.norm(v)
                if largo > v_max:
                    u = VELOZ * s * v[None] / largo
                    salida.append((np.array([VELOZ * (largo - v_max)]), (f - 1, f), [-u @ A, u @ B]))
                v = (c - 2 * b + a) * s * s
                largo = np.linalg.norm(v)
                if largo > a_max:
                    u = TIRON * s * s * v[None] / largo
                    salida.append((np.array([TIRON * (largo - a_max)]), (f - 1, f, f + 1), [u @ A, -2 * u @ B, u @ D]))
                if nombre == "antebrazo" and l in self.libres[f] and not self.libre[f]:
                    (a, A), (b, B), (c, D) = x[f - 1][1], x[f][1], x[f + 1][1]
                    k = RETRASO * s * s
                    salida.append((k * (c - 2 * b + a), (f - 1, f, f + 1), [k * A, -2 * k * B, k * D]))
        return salida

    def momentos(self, f, x):
        """Lo que carga cada articulación de los miembros que se apoyan: (articulación, lado, parte de lo que aguanta, derivada)."""
        peso = self.h.masa * G
        for l in LADOS:
            for miembro, partes in ((("palma", "dedos"), ("UpperArm", "LowerArm")), (("talon", "bola a", "bola b", "punta", "bola", "canto", "canto b"), ("Foot", "LowerLeg", "UpperLeg"))):
                F = [(p, v) for k, p, v in self.fuerzas.get(f, ()) if k.split(" ", 1)[0] == l and k.split(" ", 1)[1] in miembro]
                if not F:
                    continue
                total = np.sum([v for _, v in F], axis=0)
                cruz = np.array([[0, -total[2], total[1]], [total[2], 0, -total[0]], [-total[1], total[0], 0]])
                for hueso in partes:
                    k, D, rodilla = x[l + hueso]
                    M = np.sum([np.cross(p - k, v) for p, v in F], axis=0)
                    aguanta = FUERZA[ARTICULACIONES[hueso]] * peso * self.alto_total * rodilla
                    largo = np.linalg.norm(M)
                    yield ARTICULACIONES[hueso], l, largo / aguanta, M[None] / max(largo, 1e-6) @ cruz @ D / aguanta

    def esfuerzo(self, cuadros, c):
        """Ni una articulación ni un apoyo cargan más de lo que aguantan."""
        salida, k = [], mover.FPS ** 2 / G
        orilla = int(EMPALME * mover.FPS / 30)
        for f in range(orilla, self.F - orilla):
            if self.libre[f]:
                continue
            for _, _, parte, D in self.momentos(f, cuadros[f][9]):
                if parte > APUNTA:
                    salida.append((np.array([AGUANTA * (parte - APUNTA)]), (f,), [AGUANTA * D]))
            v = (c[f + 1] - 2 * c[f] + c[f - 1]) * k + [0, 0, 1.0]
            largo = np.linalg.norm(v)
            if self.pisa[f] and largo > FUERZA["suelo"] * APUNTA:
                u = CARGA_SUELO * k * v[None] / largo
                salida.append((np.array([CARGA_SUELO * (largo - FUERZA["suelo"] * APUNTA)]), (f - 1, f, f + 1), [u, -2 * u, u]))
        return salida

    def fisica(self, c, cuadros):
        salida = [(falta, (f - 1, f, f + 1), D, lleno) for f in range(1, self.F - 1)
                  for falta, D, lleno in [self.mano_invisible(cuadros, f, centro=c[f])]]
        return salida + self.rapidez(cuadros) + self.esfuerzo(cuadros, c)

    def generar(self, cuenta=False, desde=None):
        self.apoyados = None
        q = super().generar(cuenta, desde)
        if not self.libre.any() or self.sin_sosten(q)[0].mean() < 0.08:
            return q
        # atascado: las partes que se apoyan cambiaban a mitad de cada paso y ninguno mejoraba. Ahora esperan al paso siguiente
        self.apoyados = [self.cuadro(f, desde[f])[7] for f in range(self.F)]
        self.mejor = np.inf, desde
        super().generar(cuenta, desde)
        self.apoyados = None     # y termina de afinar lo mejor que encontró
        otro = super().generar(cuenta, self.mejor[1])
        return min((q, otro), key=lambda x: self.sin_sosten(x)[1][:, 1].sum())

    def sin_sosten(self, q):
        x = [self.cuadro(f, q[f]) for f in range(self.F)]
        m = np.array([self.mano_invisible(x, f, crudo=True) for f in range(1, self.F - 1)])
        return (m[:, :2] > [40, 10]).any(1), m

    def asentar(self, q, hecho):
        if self.apoyados is None:
            return hecho
        # y cambian de a la mitad: si no, el cuerpo cae sobre lo que se soltó y rebota sin terminar
        self.apoyados = [[(p, n, a, (toca + antes[3]) / 2) for (p, n, a, toca), antes in zip(x[7], viejo)]
                         for x, viejo in zip(hecho[1], self.apoyados)]
        hecho = self.todo(q)
        if hecho[0] < self.mejor[0]:
            self.mejor = hecho[0], q
        return hecho

    def empujan(self, f, sueltos):
        return [(p, *self.superficie[f][k], 1.0) for k, p in self.pisa[f].items()] + [x for x in sueltos if x[3] > 0.02]

    def mano_invisible(self, cuadros, f, crudo=False, centro=None):
        """Como en `mover.py`, con apoyos en cualquier superficie. Sin ninguno, todo lo que no sea caer es una falta."""
        (P0, D0, m0), (P, D, m), (P2, D2, m2) = (cuadros[k][6] for k in (f - 1, f, f + 1))
        k = mover.FPS ** 2
        A = (P2 - 2 * P + P0) * k + [0, 0, G]
        apoyos = self.empujan(f, cuadros[f][7] if self.apoyados is None or crudo else self.apoyados[f])
        medio = np.mean([p for p, *_ in apoyos], axis=0) if apoyos else m @ P / m.sum()
        x = P - medio
        peso = m.sum() * G
        b = np.concatenate([m @ A, m @ np.cross(x, A)])
        W = np.array([MANO_FUERZA] * 3 + [MANO_GIRO] * 3) / peso
        gen, de = [], []
        nombres = list(self.pisa[f]) + [""] * (len(apoyos) - len(self.pisa[f]))
        manda = max((self.fases[f, l][0].get("manos", 1.0) for l in LADOS if (f, l) in self.fases), default=1.0)     # en esta fase los pies levantan y las manos ayudan
        cuesta = []
        for cual, (p, n, agarra, toca) in zip(nombres, apoyos):
            t = unidad(np.cross(n, [0, 1.0, 0]) if abs(n[1]) < 0.9 else np.cross(n, [1.0, 0, 0]))
            s = np.cross(n, t)
            mano = cual.endswith(("palma", "dedos"))
            for e in ((t, -t, s, -s, n, -n) if agarra else (n + ROCE * t, n - ROCE * t, n + ROCE * s, n - ROCE * s)):
                if manda > 1 and not mano and e[2] < -0.5:     # trepando, un pie no empuja el cuerpo hacia abajo
                    continue
                cuesta.append(manda if mano else 1.0)
                gen.append(np.concatenate([e, np.cross(p - medio, e)]) * toca)
                de.append((cual, p, e * toca))
        if gen:
            B = W[:, None] * np.array(gen).T
            varios = len({(k.split()[0], k.endswith(("palma", "dedos"))) for k in self.pisa[f]}) > 1     # entre dos apoyos la carga se reparte
            caro = CARO * (self.libre[f] or varios)     # al rodar, una parte que recién se acerca empuja poco: los apoyos entran y salen de a poco
            if caro:
                B = np.concatenate([B, caro * np.diag(cuesta)])
                W2 = np.concatenate([W * b / peso, np.zeros(B.shape[1])])
                y, _ = nnls(B, W2, maxiter=900)
                falta = (W2 - B @ y) * peso
            else:
                y, _ = nnls(B, W * b / peso, maxiter=900)
                falta = W * b - B @ y * peso
            sumas = {}
            for (cual, p, e), cuanto in zip(de, y * peso):
                if cual:
                    sumas.setdefault(cual, [p, np.zeros(3)])[1] += e * cuanto
            self.fuerzas[f] = [(k, p, v) for k, (p, v) in sumas.items()]
        else:
            falta = W * b
        if crudo:
            falta = falta[:6]
            return np.linalg.norm(falta[:3] / W[:3]), np.linalg.norm(falta[3:] / W[3:]), np.linalg.norm(b[:3]) / peso
        lleno = []
        for s, (d, w) in enumerate(((D0, k), (D, -2 * k), (D2, k))):
            q = np.empty((6, self.n))
            q[:3] = np.tensordot(m, d, 1) * w
            for a, (u, v) in enumerate(((1, 2), (2, 0), (0, 1))):
                q[3 + a] = (m * x[:, u] * w) @ d[:, v] - (m * x[:, v] * w) @ d[:, u]
                if s == 1:
                    q[3 + a] += (m * A[:, v]) @ d[:, u] - (m * A[:, u]) @ d[:, v]
            lleno.append(W[:, None] * q)
        lleno = [np.concatenate([q, np.zeros((len(falta) - 6, self.n))]) for q in lleno]
        if not gen or not (y > 1e-9).any():
            return falta, lleno, lleno
        U, s, _ = np.linalg.svd(B[:, y > 1e-9], full_matrices=False)
        U = U[:, s > 1e-6 * s.max()]
        return falta, [q - U @ (U.T @ q) for q in lleno], lleno

    def torcido(self, q):
        """Lo más que el cuerpo, la espalda o el cuello se apartan de la línea entre las poses pedidas: (grados, cuál, cuadro)."""
        peor = (0.0, "", 0)
        for t in ("raiz giro", "raiz ladea", "columna giro", "columna lado", "cuello flexion", "cuello giro"):
            i = self.h.indice[t]
            for f in range(self.F):
                if not self.libre[f] and f not in self.sabidos:
                    peor = max(peor, (abs(float(np.degrees(q[f, i] - self.partida[f, i]))), t, f))
        return peor

    def pierna_suelta(self, q):
        """Lo más que una pierna se sale de lo que le deja la regla de la pierna libre: (grados, cuál, cuadro)."""
        return max(((float(np.degrees(max(a - q[f, i], q[f, i] - b, 0.0))), self.h.nombres[i], f)
                    for f in range(self.F) for i, a, b in self.piernas_libres[f]), default=(0.0, "", 0))

    def conjuro(self, q, x):
        """¿Se lee el hechizo sin efectos? La mano se carga lejos de donde suelta, llega rápido, y se queda ahí."""
        h, regla, mal = self.h, INTENCION["conjurar"], []
        suelta, (a, b) = int(round(x["suelta"] * mover.FPS)), self.cuadros(x)
        manos = [x["lado"]] if "lado" in x else list(LADOS)
        P, giro = [], []
        for y in q:
            h.poner(y)
            medio = np.mean([h.d.xpos[h.id[k + "UpperArm"]] for k in LADOS], axis=0)
            P.append([h.punto(*h.puntos[l]["mano"])[0] - [0, 0, 0] for l in manos] + [medio])
        P = np.array(P)
        v = np.linalg.norm(np.gradient(P[:, :-1], axis=0), axis=2).max(1) * mover.FPS
        pico = a + int(np.argmax(v[a:suelta + 4]))
        quieta = int(round(regla["sostiene"] * mover.FPS))
        d = {"recorrido hasta soltar (m)": round(float(max(np.linalg.norm(P[a:suelta + 1, i] - P[suelta, i], axis=1).max() for i in range(len(manos)))), 2),
             "rapidez máxima (m/s)": round(float(v[pico]), 1), "pico antes de soltar (s)": round((suelta - pico) / mover.FPS, 2),
             "se mueve al sostener (cm)": round(100 * float(np.linalg.norm(np.ptp(P[suelta:suelta + quieta, :-1], axis=0), axis=1).max()), 1)}
        if self.porte:
            h.poner(q[suelta])
            pies = [np.mean([h.punto(*h.puntos[l][k])[0] for k in ("bola a", "bola b")], axis=0) for l in LADOS]
            d["ancho de pies (cm)"] = round(100 * float(abs(pies[0][0] - pies[1][0])))
            mal += ["pies juntos"] if d["ancho de pies (cm)"] < 100 * self.porte["pies"] else []
            if not self.ficha.get("apoya_manos"):
                codo = min(np.degrees(q[suelta - 2:suelta + 7, h.indice["codo " + l]]).min() for l in manos)
                d["codo al soltar (°)"] = round(float(codo))
                mal += ["suelta con el brazo doblado"] if codo > x.get("codo", self.porte["codo"]) else []
        mira = next((v["lugar"] for v in self.ficha.get("mira", []) if v.get("desde", 0) <= x["suelta"] <= v.get("hasta", 1e9)), None)
        if mira:
            h.poner(q[suelta])
            cara, hacia = h.eje("Head", ADELANTE)[0], np.array(mira, float) - h.d.xpos[h.id["Head"]]
            fuera = np.degrees(np.arctan2(cara[0], -cara[1]) - np.arctan2(hacia[0], -hacia[1]))
            d["mirada al soltar (°)"] = round(abs(float((fuera + 180) % 360 - 180)), 1)
            mal += ["no mira al blanco"] if d["mirada al soltar (°)"] > regla["mirada"] else []
        mal += ["la mano recorre poco"] if d["recorrido hasta soltar (m)"] < regla["recorre"] else []
        mal += ["no acelera hacia el final"] if not -0.05 <= d["pico antes de soltar (s)"] <= regla["pico"] else []
        mal += ["no se queda donde suelta"] if d["se mueve al sostener (cm)"] > 100 * regla["quieta"] else []
        return "conjurar", x.get("lado", "ambas"), d, mal

    def cumple(self, q):
        """Qué dice el movimiento de cada fase de la ficha: [(intención, lado, medidas, faltas)]."""
        h, salida = self.h, []
        cuadros = [self.cuadro(f, q[f]) for f in range(self.F)]
        self.fuerzas = {}
        for f in range(1, self.F - 1):
            self.mano_invisible(cuadros, f, crudo=True)
        peso = h.masa * G
        for x in self.ficha.get("fase", []):
            if x["intencion"] == "conjurar":
                salida.append(self.conjuro(q, x))
                continue
            a, b = self.cuadros(x)
            regla, l = INTENCION[x["intencion"]], x.get("lado", "Left")
            pisa = [f for f in range(a, b + 1) if self.pie_de(f, l)]
            d, mal = {}, []
            cadera = []
            for f in range(a, b + 1):
                h.poner(q[f])
                cadera.append(h.d.xpos[h.id["Hips"]].copy())
            cadera = np.array(cadera)
            if "quieto" in regla:
                d["se balancea (m)"] = float(np.linalg.norm(np.ptp(cadera[:, :2], axis=0)))
                mal += ["se balancea"] if d["se balancea (m)"] > 3 * regla["quieto"] else []
            if "apertura" in regla:
                desde = a + int(np.ceil(regla["abre_en"] * (b - a)))
                for cual in ("apertura", "rotacion"):
                    v = np.degrees(q[desde:b + 1, h.indice["cadera %s %s" % (cual, l)]])
                    d[cual + " (°)"] = [round(float(v.min())), round(float(v.max()))]
                    if v.min() < regla[cual][0] - 8 or v.max() > regla[cual][1] + 8:
                        mal.append(cual + " fuera de %s" % regla[cual])
            if "costado" in regla and pisa:
                hacia = []
                for f in pisa:
                    h.poner(q[f])
                    v, n = h.eje(l + "UpperLeg", ABAJO)[0], self.muro(cadera[f - a])[1]
                    if v[2] > -0.7:     # con el muslo casi vertical la rodilla no apunta a ningún lado
                        hacia.append(np.degrees(np.arctan2(np.linalg.norm(np.cross(n, [v[0], v[1], 0])), -(n @ v))))
                d["rodilla hacia el costado (°)"] = [round(min(hacia or [0])), round(max(hacia or [0]))]
                mal += ["la rodilla no va al costado"] if np.mean(hacia or [0]) < regla["costado"] else []
            if "cerca" in regla and pisa:
                d["cadera al muro (m)"] = round(float(np.mean([self.muro(cadera[f - a])[0] for f in pisa])), 2)
                d["sube (m)"] = round(float(cadera[pisa[-1] - a][2] - cadera[pisa[0] - a][2]), 2)
                mal += ["lejos del muro"] if d["cadera al muro (m)"] > round(regla["cerca"] + 0.04, 2) else []
                mal += ["no sube"] if d["sube (m)"] < regla["sube"] else []
            if pisa:      # quién hace la fuerza: lo que tiene que dar la cadera contra lo que le llega del apoyo
                da = {k: [] for k in CADERA_DA}
                for f in pisa:
                    h.poner(q[f])
                    k, pelvis = h.d.xpos[h.id[l + "UpperLeg"]], h.d.xmat[h.id["Hips"]].reshape(3, 3)
                    M = -np.sum([np.cross(p - k, v) for n, p, v in self.fuerzas.get(f, ()) if n in self.pie_de(f, l)] or [np.zeros(3)], axis=0)
                    muslo = h.eje(l + "UpperLeg", ABAJO)[0]
                    for cual, eje in (("extender", pelvis[:, 0]), ("abrir", LADOS[l] * pelvis[:, 1]), ("rotar", LADOS[l] * muslo)):
                        da[cual].append(float(M @ eje) / (CADERA_DA[cual] * peso * self.alto_total))
                for cual, v in da.items():
                    d[cual + " (% de lo que da)"] = [round(100 * min(v)), round(100 * max(v))]
                    mal += ["pide demasiado al " + cual] if max(map(abs, v)) > 1.1 else []
                manos = [sum(v[2] for n, _, v in self.fuerzas.get(f, ()) if n.endswith(("palma", "dedos"))) / peso for f in pisa]
                d["peso en las manos"] = [round(float(np.mean(manos)), 2), round(float(max(manos)), 2)]
                lleva = [sum(v[2] for n, _, v in self.fuerzas.get(f, ()) if n in self.pie_de(f, l)) / peso for f in pisa]
                d["peso que lleva"] = [round(min(lleva), 2), round(max(lleva), 2)]
            if "carga" in regla and pisa:
                otro = "Right" if l == "Left" else "Left"
                suelta = [f for f in pisa if self.pie_de(f, otro) and not self.pie_de(f + 1, otro)]
                if suelta:
                    f = suelta[0]
                    d["peso al soltar el otro pie"] = round(float(np.mean([w for g, w in zip(pisa, lleva) if f < g <= f + 0.1 * mover.FPS])), 2)
                    mal += ["suelta la pared antes de cargar"] if d["peso al soltar el otro pie"] < regla["carga"] else []
            salida.append((x["intencion"], l, d, mal))
        return salida

    def exigencia(self, q):
        """Lo que pide el movimiento, para el examen: la articulación más cargada (parte de lo que aguanta) y la rodilla que
        más se aparta de lo que necesita para empujar o recibir (grados), con su cuadro."""
        cuadros = [self.cuadro(f, q[f]) for f in range(self.F)]
        self.fuerzas = {}
        carga, rodilla = (0.0, "", 0), (0.0, "", 0)
        orilla = int(EMPALME * mover.FPS / 30)
        for f in range(orilla, self.F - orilla):
            self.mano_invisible(cuadros, f, crudo=True)
            if self.libre[f]:
                continue
            for que, l, parte, _ in self.momentos(f, cuadros[f][9]):
                carga = max(carga, (parte, que + " " + l, f))
            for l, bajo, alto in self.rodillas[f]:
                v = q[f][self.h.indice["rodilla " + l]]
                rodilla = max(rodilla, (float(np.degrees(max(bajo - v, v - alto, 0.0))), l, f))
        return carga, rodilla

    def informe(self, q):
        masas, errores = [], {}
        orillas = int(EMPALME * mover.FPS / 30)
        for f in range(self.F):
            x = self.cuadro(f, q[f])
            masas.append(x)
            for k, p in self.pisa[f].items() if orillas <= f < self.F - orillas else ():
                l, punto = k.split(" ", 1)
                self.h.poner(q[f])
                errores[k] = max(errores.get(k, 0), 1000 * np.linalg.norm(self.h.punto(*self.h.puntos[l][punto])[0] - p))
        m = np.array([self.mano_invisible(masas, f, crudo=True) for f in range(1, self.F - 1)])
        mal = (m[:, :2] > [40, 10]).any(1)
        print("   apoyos: " + ", ".join("%s %.0f mm" % x for x in errores.items() if x[1] > 8))
        print("   mano invisible: peor %.0f N y %.0f N·m, media %.0f y %.0f; %d de %d cuadros sin sostén: %s" % (
            *m[:, :2].max(0), *m[:, :2].mean(0), mal.sum(), len(m), np.flatnonzero(mal) + 1))
        print("   el suelo empuja hasta %.1f veces el peso" % m[:, 2].max())
        return dict(sin_sosten=float(mal.mean()), errores=errores, empuje=float(m[:, 2].max()))


def resolver(ruta, carpeta, anterior=None):
    ficha = tomllib.load(open(ruta, "rb"))
    orden = ("giro", "inclina", "ladea") if ficha.get("eje") == "lado" else ("giro", "ladea", "inclina")
    ficha["duracion"] = round(ficha["duracion"] * 30) / 30
    mover.CENTRO = 0.0
    humano = Humano(Glb(GLB), orden=orden)
    clips = Clips(humano, orden)
    q, vueltas = None, None
    guardado = os.path.join(anterior, ficha["nombre"] + ".npy") if anterior else ""
    if os.path.exists(guardado) and len(np.load(guardado)) == round(ficha["duracion"] * 60) + 1:
        q = np.load(guardado)      # una regla nueva corrige lo que ya gustó en vez de inventar otro movimiento
        vueltas = (60,) if ficha.get("fino", True) else (30,)
        q = q if vueltas == (60,) else q[::2]
    for fps in vueltas or ((30,) if "RAPIDO" in os.environ or not ficha.get("fino", True) else (30, 60)):     # para probar una ficha basta la primera vuelta
        mover.ritmo(fps)
        m = Parkour(humano, ficha, clips)
        m.preparar()
        q = m.generar(cuenta=True, desde=m.partida if q is None else q if vueltas else mover.a_60(q, 30))
    print("%s: %.2f s" % (ficha["nombre"], ficha["duracion"]))
    datos = m.informe(q)
    q = q if mover.FPS == 60 else mover.a_60(q, 30)
    guardar(humano, ficha, q, carpeta, datos)


def guardar(humano, ficha, q, carpeta, datos):
    os.makedirs(carpeta, exist_ok=True)
    for x in faltas(humano.cuerpo.medir(humano.pose_glb(q))):
        print("   falta: %s %s %.0f° %s en el cuadro %d (%d)" % (x["que"], x["lado"], x["valor"], x["sentido"], x["cuadro"], x["cuadros"]))
    cuadros = []
    for x in q:
        D, P = humano.huesos(x)
        cuadros.append(dict(giros={h: m.round(6).tolist() for h, m in D.items()}, cadera=P["Hips"].round(6).tolist(),
                            centro=humano.centro()[0].round(5).tolist()))
    with open(os.path.join(carpeta, ficha["nombre"] + ".json"), "w", encoding="utf-8") as fh:
        json.dump(dict(clip=ficha["nombre"], cuadros=cuadros, cajas=ficha.get("caja", []), datos=datos), fh)
    np.save(os.path.join(carpeta, ficha["nombre"] + ".npy"), q)


if __name__ == "__main__":
    resolver(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else TRABAJO, sys.argv[3] if len(sys.argv) > 3 else None)
