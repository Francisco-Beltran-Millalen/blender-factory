"""Un movimiento de cuerpo entero a partir de lo que tiene que lograr. La ficha (`fichas/*.toml`) dice qué toca el suelo,
adónde van las manos y cuándo; de ahí en adelante mandan reglas que valen para cualquier movimiento:

- límites: ninguna articulación pasa su tope, y los músculos de atrás del muslo no dejan doblar la cadera con la rodilla
  recta;
- apoyos: lo que pisa no se mueve, y nada baja del suelo;
- equilibrio (ZMP): el punto donde empuja el suelo, `x - z·ax / (az + g)` del centro de masa, cae dentro de los pies;
- vuelo: sin apoyos, el centro de masa cae con la gravedad;
- esfuerzo: cambios de aceleración mínimos, más caros en lo que pesa más, y sin pasear el centro de masa;
- coordinación: cada parte del cuerpo se parece a poses de animadores (`aprender_poses.py`), como en Grochow et al. 2004;
- sostener cuesta: el peso de los brazos sobre los hombros, el del tronco sobre la cadera y el del cuerpo sobre las
  rodillas; por eso un brazo libre cuelga;
- acercarse a un tope incomoda, y la cabeza se mantiene nivelada;
- un golpe es un lugar que cruza el filo, hacia dónde y a qué velocidad. De la dirección del corte salen la carga (al
  lado contrario, detrás del hombro, con el cuerpo torcido) y el final (al otro lado, con el cuerpo ya girado);
- la fuerza sale del suelo: los pies abiertos, cada rodilla hacia donde apunta su pie y la espalda con su curva; el peso carga el pie de atrás y pasa al de adelante, y giran en orden la cadera, el pecho y las manos;
- y empieza en el pie: el que queda atrás gira sobre los dedos hacia donde va el cuerpo y termina antes de que llegue la
  hoja; lo siguen la cadera, el pecho y las manos. Después del golpe las piernas ya no giran, sólo sigue de largo el torso;
- los pies viven: antes de despegar el pie rueda y sube el talón, hacia atrás se pisa con los dedos, y el pie de atrás empuja
  con el talón arriba y gira con la cadera sobre la base de los dedos;
- avanzar es caer sobre el pie que pisa: el peso va al que acaba de llegar;
- la base del cuello vuelve sobre el ombligo, el cuello lleva la cabeza y los ojos ponen el resto; una rodilla se guarda algo de flexión porque una pierna recta no puede empujar;
- la vista llega antes que la mano, y los ojos ponen los últimos grados;
- el cuerpo no se atraviesa.

    simulacion/.venv/bin/python simulacion/mover.py simulacion/fichas/recoger.toml simulacion/work/recoger.json

`pedir.py` completa los pedidos cortos y `examen.py` corre todas las fichas y dice cuáles no están para mostrar.

Con `--ya simulacion/aprobados/recoger.npy` escribe uno guardado: los que ya gustaron se guardan ahí, porque mejorar una
regla los cambia a todos.

Se resuelven todos los cuadros a la vez (Gauss-Newton). Ejes de Blender: X a la izquierda, -Y al frente, Z arriba, metros.
"""
import json
import os
import sys
import tomllib
from multiprocessing import get_context

import mujoco as mj
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.linalg import cho_solve_banded, cholesky_banded
from scipy.optimize import nnls

from humano import ABAJO, ADELANTE, AQUI, ISQUIO_POR_RODILLA, ISQUIO_RECTA, LADOS, Humano, unidad
from pedir import EMPIEZA, GIRO_CADERA, leer, lado_del_giro
from revisar_cuerpo import Glb, faltas

FPS, FPS_JUEGO = 30, 60
G = 9.81
GLB = os.path.join(AQUI, "..", "personajes", "goblin", "export", "goblin.glb")
POSES = os.path.join(AQUI, "work", "poses.npz")
# lo que se paga por faltar a cada regla. Metros y radianes: 100 es que 1 cm cuesta 1
APOYO, SUELO, META, SOSTENER = 200.0, 150.0, 80.0, 6.0
EQUILIBRIO, MARGEN, MANO_FUERZA, MANO_GIRO = 40.0, 0.012, 45.0, 90.0
VUELO = 2500.0
TOPE, ISQUIO = 60.0, 6.0
HOLGURA = np.radians(11)     # lo que se guarda antes del tope en los giros de brazo y muslo
COMODO = 0.8                # acercarse a un tope incomoda, cada vez más
NIVELADA = 0.4              # la cabeza se mantiene derecha aunque el cuerpo se incline
JERK, ACELERACION, CENTRO = 0.02, 0.006, 0.03
COORDINACION, VECINAS, MEDIDA = 0.35, 24, 0.17
VISTA, VISTA_ANTES, OJOS = 2.0, 0.30, 30.0
CUELLO, CUELLO_FLEXION, CUELLO_GIRO = -8.0, 3.0, 1.5      # el cuello lleva la cabeza: grados en reposo y lo que cuesta doblarlo y girarlo
# sostener contra la gravedad: lo que aguanta cada articulación, en partes de (peso del cuerpo x largo de pierna)
ESFUERZO, HOMBRO, CADERA, RODILLA = 2.5, 0.09, 0.60, 0.30
AGARRE, HOJA = 150.0, 8.0
HOJA_PUNTOS, GUARDA = np.append((-0.15, -0.08), np.arange(0.12, 0.80, 0.08)), (-0.09, 0.09)     # desde el pomo
FILO, BLANCO, RAPIDEZ, CORTE = 0.55, 40.0, 4.0, 3.0   # metros desde el puño hasta lo que golpea, y sus pesos
# un golpe con arma, medido en clips de animador CC0 (Sword_*, TreeChopping): la hoja barre más de 200°, el puño recorre más
# de un metro y la cadera gira 30-130°. Sin esto el cuerpo elige lo más barato: agitar la espada delante del pecho
CARGA, ESPERA, REMATE = 0.27, 0.10, 0.13      # segundos: de la carga al golpe, lo que se sostiene, y del golpe al final
GIRO_PECHO = 80.0                             # grados, hacia el lado de la carga; al final, hacia el otro. La cadera, en `pedir.py`
PUNO, HOJA_GOLPE, TORSION = 25.0, 5.0, 10.0   # pesos
# un tajo: segundos respecto del golpe, grados de la hoja respecto del blanco dentro del plano del corte, y peso
TAJO = ((-0.133, -166.0, 6.0), (-0.100, -150.0, 8.0), (-0.067, -120.0, 9.0), (-0.033, -68.0, 8.0), (0.0, 0.0, 8.0), (0.033, 54.0, 8.0), (0.067, 84.0, 8.0),
        (0.100, 97.0, 8.0), (0.133, 102.0, 9.0), (0.167, 103.0, 10.0), (0.200, 103.0, 10.0))     # se detiene frente al pecho: más allá la muñeca no da
# pegar plantado: el cuerpo llega a su altura antes que la hoja y no la suelta; la cadera se traba al pegar y el final se sostiene
BAJA, ALTURA, ERGUIDO, INCLINA = 0.0, 60.0, 26.0, 10.0      # metros bajo la guardia, pesos, y grados del tronco hacia adelante
FIRME, REPARTO_FIRME, CADERA_FIRME, PECHO_FIRME = 0.68, 0.70, 45.0, 90.0     # segundos, peso en el pie de adelante, y grados al terminar
# la pierna de atrás empuja y queda de puntal: segundos antes de que pise la otra, lo que tarda en estirarse, grados que le quedan, y peso
PUNTAL, ESTIRA, RECTA, SOSTEN = 0.05, 0.13, 20.0, 16.0
# si la mano de arriba cruza el cuerpo, la muñeca no acompaña a la hoja: el pecho se abre antes (grados al pegar) y la hoja frena antes
# (con las dos manos en el mango, el filo no puede ir delante hasta el final con las manos bajas: la de abajo no alcanza a cruzar. Con
# el pecho a 72°, el puño a la altura del hombro y la hoja cerrando a 50° el filo va bien, pero termina con las manos sobre la cabeza)
CRUZADO, CRUZADO_FIN, CIERRA, CODO_VIVO = 58.0, 98.0, 76.0, 16.0     # y los codos nunca se traban
NIVEL = 12.0              # la cadera pareja al pegar
PALANCA, MANO_LLEVA = 6.0, 0.08     # las manos llegan primero y frenan: eso lanza la punta. Peso, y qué parte de la rapidez conservan
CANTO = 20.0              # la hoja tiene un solo filo, el de los nudillos, y va delante hasta que se detiene
ANTES = 0.27              # segundos alrededor de un golpe en que también se mira entre cuadro y cuadro
RODILLA_PIE, ESPALDA, PESO = 20.0, 3.0, 20.0  # pesos: rodilla sobre la punta del pie, curva de la espalda, a qué pie va el peso
CURVA = 20.0                                  # grados: la curva de la espalda de los animadores en reposo
PIERNA = 5.0                                  # lo que cansa una rodilla apartada de la línea entre el pie y el centro de masa
ATRAS, RECIBIDO = 0.68, 0.92                  # parte del peso en el pie de atrás al cargar, y en el que acaba de pisar
CAE, QUEDA = 0.12, 0.45                       # segundos después de pisar en que el peso ya llegó, y hasta que puede seguir
ANTICIPA = 0.067                              # segundos que la cadera le gana al pecho, y el pecho a las manos
# la espada pesa: dos mitades que dan su centro (a 13 cm del puño) y lo que cuesta girarla
TETRAEDRO = np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]]) / np.sqrt(3)
PESO_ARMA, MITADES = 1.0, (-0.15, 0.41)
ESCALA_KILOS, ESCALA_LARGO = 0.5, 0.72      # de una persona de 80 kg al goblin, como en `juez.py`
PAR = 60.0                 # lo que cuesta pedirle a las manos más fuerza de giro que la que tienen, en partes de su tope
ROCE, PIVOTE = 0.65, 0.2   # lo que agarra el suelo, y los segundos que puede durar un pie girando sobre los dedos
# medido en los mismos clips: en un golpe casi nunca hay un pie inmóvil, y el talón de atrás pasa hasta la mitad en el aire
RUEDA, RECIBE = 0.15, 0.10                    # segundos: con el talón arriba antes de despegar, y al pisar hacia atrás
TALON, EMPUJA, GIRA_PIE = 0.055, 25.0, 20.0   # metros que sube, y pesos del talón y de hacia dónde apunta un pie que pivotea
CABEZA, ADELANTADA = 9.0, 0.05                # peso, y metros que la base del cuello va delante del ombligo al estar de pie
LISTA, RESORTE = 38.0, 6.0                    # grados que una rodilla se guarda para empujar, y su peso
PASO_ALTO = 0.05          # lo que se levanta el pie a mitad de un paso
SEPARACION = 0.09         # entre las manos de un arma
CHOQUE = 150.0
CONFIA = 300.0            # el freno desde el que el paso ya no cuenta con que los pies ayuden
PACIENCIA = 4             # vueltas flojas seguidas antes de dar por terminado
PARTIDAS, SALTO = 16, 1.0    # poses de partida en cada momento clave, y lo que cuesta pasar de una a otra
PROCESOS = int(os.environ.get("PROCESOS", 12))
# partes que se comparan con las poses de animador por separado, para que mezclen lo que hacen piernas y brazos
PARTES = {
    "tronco": ("raiz inclina", "raiz ladea", "columna", "cuello", "cadera flexion", "rodilla"),
    "piernas": ("raiz inclina", "raiz ladea", "cadera", "rodilla", "tobillo"),
    "brazo Right": ("columna", "rumbo Right", "elevacion Right", "rotacion Right", "codo Right", "antebrazo Right",
                    "muneca flexion Right", "muneca menique Right"),
    "brazo Left": ("columna", "rumbo Left", "elevacion Left", "rotacion Left", "codo Left", "antebrazo Left",
                   "muneca flexion Left", "muneca menique Left"),
}
# el cuerpo como cápsulas (desde, hasta, radio en metros, medidos en la malla del goblin), y los puntos del brazo que no pueden entrar en ellas
CAPSULAS = [("Hips", (0, 0, 0.0), (0, 0, 0.10), 0.098), ("Spine", (0, 0, 0.0), (0, 0, 0.14), 0.109),
            ("Chest", (0, 0, 0.0), (0, 0, 0.12), 0.116), ("Head", (0, -0.03, 0.09), (0, -0.03, 0.21), 0.108),
            ("Head", (0.10, 0.02, 0.15), (0.305, 0.215, 0.26), 0.04), ("Head", (-0.10, 0.02, 0.15), (-0.305, 0.215, 0.26), 0.04),
            ("Head", (0, -0.13, 0.02), (0, -0.165, 0.10), 0.055), ("Head", (0, 0.05, 0.13), (0, 0.05, 0.19), 0.09)]
MUSLO, PANTORRILLA = 0.072, 0.055
ANTEBRAZO, MANO, DEDOS, PULGAR = 0.052, 0.045, 0.045, np.array([0.0, -0.08, -0.115])


def espejo(nombres):
    """Orden y signo que convierten una pose en su reflejo."""
    orden, signo = [], []
    for n in nombres:
        otro = n.replace("Right", "*").replace("Left", "Right").replace("*", "Left")
        orden.append(nombres.index(otro))
        signo.append(-1.0 if n in ("raiz x", "raiz giro", "raiz ladea", "columna giro", "columna lado", "cuello giro",
                                   "cuello lado") else 1.0)
    return np.array(orden), np.array(signo)


def reflejar(ficha):
    """El mismo pedido visto en un espejo: izquierda por derecha."""
    otro = {"Left": "Right", "Right": "Left"}
    sobra = [k for k in ("mano", "espada", "empuje", "pose") if k in ficha]
    if sobra:
        raise SystemExit("con `arriba` no sé reflejar: " + ", ".join(sobra))
    lado = lambda v: [-v[0], *v[1:]]
    ficha = dict(ficha)
    ficha["golpe"] = [{**g, **{k: lado(g[k]) for k in ("corte", "blanco", "puno_carga", "hoja_carga") if k in g}} for g in ficha["golpe"]]
    ficha["postura"] = {otro.get(k, k): lado(v) if k in otro else -v for k, v in ficha["postura"].items()}
    ficha["apoyo"] = [{**a, "pie": otro[a["pie"]], **({"mueve": lado(a["mueve"])} if "mueve" in a else {})} for a in ficha["apoyo"]]
    ficha["mira"] = [{**m, "lugar": lado(m["lugar"])} for m in ficha.get("mira", [])]
    if "vuelve_a" in ficha:
        ficha["vuelve_a"] = lado(ficha["vuelve_a"])
    return ficha


def hacer(nombre, *a):
    return getattr(TRABAJO, nombre)(*a)


class Grupo:
    """Reparte el trabajo entre procesos que ya tienen el modelo: sólo viajan las poses."""

    def __init__(self, grupo):
        self.grupo = grupo

    def map(self, f, lista, chunksize=1):
        return self.grupo.starmap(hacer, [(f.__name__, x) for x in lista], chunksize)

    def starmap(self, f, lista, chunksize=1):
        return self.grupo.starmap(hacer, [(f.__name__, *x) for x in lista], chunksize)


class Movimiento:
    def __init__(self, humano, ficha, poses=POSES, sin=()):
        """`sin`: clips que no se usan, para comprobar que las reglas no copian."""
        self.h, self.ficha = humano, ficha
        self.n = len(humano.nombres)
        self.F = int(round(ficha["duracion"] * FPS)) + 1
        self.t = np.arange(self.F) / FPS
        datos = np.load(poses)
        bien = (datos["error"] < 25) & ~np.isin(datos["clips"], list(sin))
        q = datos["q"][bien]
        orden, signo = espejo(humano.nombres)
        self.poses = np.concatenate([q, q[:, orden] * signo])
        self.partes = [np.array([i for i, n in enumerate(humano.nombres) if n.startswith(p)]) for p in PARTES.values()]
        raiz = np.isinf(humano.minimo)
        self.medio = np.where(raiz, 0.0, np.clip(0.0, humano.minimo, humano.maximo))
        self.ancho = np.where(raiz, 1e6, np.maximum(humano.maximo, -np.where(raiz, 0, humano.minimo)))
        lados = np.array([" lado" in n and "pie" not in n for n in humano.nombres])
        self.ancho[lados] *= 0.7
        # el giro de brazo y muslo se mide un poco distinto en el esqueleto que en el revisor: se deja un margen
        self.bajo, self.sobre = humano.minimo.copy(), humano.maximo.copy()
        for i, n in enumerate(humano.nombres):
            if n.startswith(("antebrazo", "rotacion", "cadera rotacion")):
                self.bajo[i] += HOLGURA
                self.sobre[i] -= HOLGURA
        self.liso = JERK * humano.inercia, ACELERACION * humano.inercia
        self.canto = ABAJO
        self.hunde = 8.0 * (ficha.get("exagera", 1.0) - 1.0)     # grados: la altura la pone `plantarse`
        self.kilos_arma, self.mitades, self.par = PESO_ARMA, MITADES, None
        if "con" in ficha:
            with open(os.path.join(AQUI, "armas.toml"), "rb") as fh:
                a = tomllib.load(fh)[ficha["con"]]
            self.kilos_arma = a["kilos"] * ESCALA_KILOS
            self.mitades = tuple((a["centro"] + s * a["giro"]) * ESCALA_LARGO for s in (-1, 1))
            self.par = a["par"] * ESCALA_KILOS * ESCALA_LARGO

    def armar_golpe(self, e, f, corte):
        """La carga y el final de un golpe, respecto del pecho: el arma va y viene de donde manda la dirección del corte."""
        lado, baja = corte[0], max(0.0, -corte[2])
        hombro = -lado_del_giro(corte)
        fuerza = e.get("cuerpo", 1.0)
        mas = e.get("exagera", 1.0) - 1.0     # 0 es el golpe de siempre
        carga = f - int(round(e.get("carga", CARGA) * FPS))
        espera = int(round((e.get("espera", ESPERA) + 0.10 * mas) * FPS))
        remate = f + int(round((e.get("remate", REMATE) + 0.18 * mas) * FPS))
        giro = fuerza * (1.0 if abs(lado) >= 0.3 else 0.6)
        plano = max(0.0, 1.0 - baja)
        puno_carga = [hombro * (0.20 + 0.08 * plano), -0.18, 0.07 + 0.15 * baja]
        hoja_carga = [hombro * 0.5, 0.60, 0.65]
        if hombro > 0:     # de revés la muñeca no deja inclinar la hoja hacia afuera: va más parada y por delante de la cara
            puno_carga, hoja_carga = [0.30, -0.26, 0.08 + 0.10 * baja], [0.1, 0.25, 0.95]
        puno_final = [-hombro * 0.24 * (0.4 + 0.6 * plano), -0.27, -0.12 - 0.04 * baja]
        hoja_final = [0.9 * lado, 0.35 * plano - 0.8 * baja, -0.15 - 0.3 * baja]
        if mas:     # más atrás al cargar, más allá al terminar: el arma sigue de largo y arrastra al cuerpo
            puno_carga = [puno_carga[0] * (1 + 0.35 * mas), puno_carga[1] + 0.10 * mas, puno_carga[2] + 0.10 * mas]
            hoja_carga = [hoja_carga[0], hoja_carga[1] + 0.7 * mas, hoja_carga[2] - 0.7 * mas]
            puno_final = [puno_final[0] * (1 + 0.5 * mas), puno_final[1] + 0.12 * mas, puno_final[2] + 0.16 * mas * plano]
            fin = np.radians(e.get("cierra", CIERRA) if hombro > 0 else TAJO[-1][1])     # termina en el mismo plano: si se sale, la hoja rueda y sigue de plano
            hoja_final = unidad(np.array([0.0, -1.0, 0.0]) + corte * corte[1]) * np.cos(fin) + corte * np.sin(fin)
        sigue = 0.067 + 0.15 * mas
        pecho, cadera = GIRO_PECHO + 50.0 * mas, GIRO_CADERA + 45.0 * mas
        pecho_final, cadera_final, cadera_pega = pecho * 0.8, cadera * 0.8, cadera * 0.75
        if "exagera" in e:
            pecho_final, cadera_final, cadera_pega = e.get("termina", CRUZADO_FIN if hombro > 0 else PECHO_FIRME), CADERA_FIRME, CADERA_FIRME
            if hombro > 0:     # el cuerpo gira primero y arrastra los brazos
                for t, parte in ((0.033, 0.55), (0.067, 0.0), (0.1, -0.5)):
                    self.torcer(f - int(round(t * FPS)), "Chest", -giro * CRUZADO * parte, TORSION)
            luego = min([int(round((g["en"] - g.get("carga", CARGA) - ESPERA) * FPS)) for g in self.ficha["golpe"] if g["en"] > e["en"]] + [self.F - 2])
            firme = min(luego, f + int(round(FIRME * FPS)))
            remate = f + int(round(0.133 * FPS))
            sigue = (firme - remate) / FPS
            puno_final = [-hombro * 0.38, -0.04, -0.19] if hombro > 0 else [-hombro * 0.30, -0.20, -0.19]     # los brazos extendidos y la espada baja, delante del pecho
            for k in range(f + 1, remate):     # el tronco frena con la hoja, no después
                abre = CRUZADO if hombro > 0 else 0.0
                self.torcer(k, "Chest", -hombro * giro * (abre + (pecho_final - abre) * np.sin(np.pi / 2 * (k - f) / (remate - f))), TORSION)
                self.torcer(k, "Hips", -hombro * giro * cadera_final, TORSION)
        poses = [
            # el puño junto al hombro (más alto mientras más de arriba viene el corte), la hoja atrás y al lado contrario
            (range(carga - espera, carga + 1), np.array(e.get("puno_carga", puno_carga)),
             np.array(e.get("hoja_carga", hoja_carga)), hombro * giro),
            # y termina abajo, pasado del otro lado
            (range(remate, remate + int(round(sigue * FPS))), np.array(puno_final), np.array(hoja_final), -hombro * giro)]
        suelo = "postura" in self.ficha
        antes = int(round(ANTICIPA * FPS))
        orden = {"Hips": -antes, "Chest": 0, "manos": antes} if suelo else {"Hips": 0, "Chest": 0, "manos": 0}
        for parte, (cuadros, puno, hoja, tuerce) in enumerate(poses):
            n = 1.0 if parte and "exagera" in e else np.sqrt(len(cuadros))     # lo que se sostiene, se sostiene entero
            for k in cuadros:
                a = k + (orden["manos"] if parte == 0 else 0)
                if 0 < a < self.F:
                    self.junto[a].append((*self.h.puntos["Right"]["mano"], "Chest", puno, PUNO / n))
                    self.ejes[a].append(("RightHand", ADELANTE, unidad(hoja), HOJA_GOLPE / n))
                self.torcer(k + orden["Chest"], "Chest", (pecho_final if parte else pecho) * tuerce, TORSION / n)
            suyos = [k + orden["Hips"] for k in cuadros]
            if parte == 0:     # la cadera espera cargada hasta que el pie empieza a girar
                suyos = range(suyos[0], max(suyos[-1], f - int(round(EMPIEZA * FPS))) + 1)
            for k in suyos:
                self.torcer(k, "Hips", (cadera_final if parte else cadera) * tuerce, TORSION / (n if parte else np.sqrt(len(suyos))))
        if suelo:     # al llegar la hoja, la cadera ya giró y el pecho va por la mitad
            self.torcer(f, "Hips", -hombro * giro * cadera_pega, TORSION)
            # en un tajo el pecho pasa por el frente junto con la hoja y sigue; si ya giró, los brazos empujan y parece estocada
            self.torcer(f, "Chest", (-giro * CRUZADO if hombro > 0 else 0.0) if "exagera" in e else -hombro * giro * pecho * 0.25, TORSION)
            for k in range(carga - espera, carga + 1):
                self.reparto[k] = 1.0 - ATRAS
            for k in range(f, remate + int(round(sigue * FPS))):
                self.reparto[k] = REPARTO_FIRME if "exagera" in e else RECIBIDO
        self.claves |= {max(1, carga), min(self.F - 2, remate)}
        if "exagera" in e:
            self.cortar(f, corte, firme, e.get("cierra", CIERRA) if hombro > 0 else TAJO[-1][1])
            self.plantarse(f, firme)

    def plantarse(self, f, firme):
        """El cuerpo no sube ni baja con el golpe: llega a su altura al cargar, y ahí pega, frena y se queda."""
        self.h.poner(self.reposo)
        guardia = self.h.punto("Hips", np.zeros(3))[0][2]
        a = np.radians(INCLINA)
        bola = lambda l, k: self.pisa[k].get(l + " bola a")
        llega = next((k for k in range(f, 0, -1) if any(bola(l, k) is None for l in LADOS)), f) + 1     # cuando pisa el que da el paso
        atras = max(LADOS, key=lambda l: bola(l, f)[1])
        listo = llega - PUNTAL * FPS
        for k in range(max(1, int(listo - ESTIRA * FPS)), firme + 1):
            x = np.clip((k - listo + ESTIRA * FPS) / (ESTIRA * FPS), 0, 1)
            self.estira[k] = (atras, LISTA + (RECTA - LISTA) * x, SOSTEN * max(x, 0.2))
        for k in range(llega, f):
            self.reparto[k] = REPARTO_FIRME
        for k in range(1, self.F):
            baja = np.clip(k / max(1, f - 0.3 * FPS), 0, 1) * np.clip((self.F - 1 - k) / max(1, self.F - 1 - firme), 0, 1)
            fuerte = 1.0 if f - 0.2 * FPS <= k <= firme else 0.5
            self.alturas[k].append(("Hips", np.zeros(3), guardia - BAJA * baja, ALTURA * fuerte))
            self.ejes[k].append(("Chest", np.array([0, 0, 1.0]), np.array([0, -np.sin(a), np.cos(a)]), ERGUIDO * fuerte))
            if k in self.estira:
                self.ejes[k].append(("Hips", np.array([0, 0, 1.0]), np.array([0, -np.sin(a), np.cos(a)]), NIVEL))

    def cortar(self, f, corte, firme, cierra):
        """Un tajo ocurre en un plano: la hoja llega atrasada, pasa por el blanco y sigue, siempre con el filo por delante."""
        hoja = unidad(np.array([0.0, -1.0, 0.0]) + corte * corte[1])
        eje = unidad(np.cross(hoja, corte))
        self.palancas += [(k, corte * np.linalg.norm(self.golpes[-1][1]) * MANO_LLEVA) for k in (f, f + 1, f + 2)]
        ultimo = TAJO[-1]
        faltan = sorted(set(range(f + int(round(0.2 * FPS)), firme + 1)) - {f + int(round(t * FPS)) for t, _, _ in TAJO})
        for t, grados, peso in (*TAJO, *(((k - f) / FPS, *ultimo[1:]) for k in faltan)):
            k = f + int(round(t * FPS))
            if t > 0:
                grados *= cierra / ultimo[1]
            a = np.radians(grados)
            if 0 < k < self.F:
                self.ejes[k].append(("RightHand", ADELANTE, hoja * np.cos(a) + corte * np.sin(a), peso))
                self.ejes[k].append(("RightHand", self.canto, corte * np.cos(a) - hoja * np.sin(a), CANTO))

    def recibir(self):
        """Avanzar es caer sobre el pie que pisa: el peso va al que acaba de llegar."""
        for lado in LADOS:
            otro = next(l for l in LADOS if l != lado)
            bola = [self.pisa[f].get(lado + " bola a") for f in range(self.F)]
            for f in range(1, self.F):
                if bola[f] is None or bola[f - 1] is not None:
                    continue
                antes = next((b for b in bola[f - 1::-1] if b is not None), None)
                if antes is None or np.linalg.norm(bola[f] - antes) < 0.08:
                    continue
                for k in range(f + int(round(CAE * FPS)), min(self.F, f + int(round(QUEDA * FPS)))):
                    suyo = self.pisa[k].get(otro + " bola a")
                    if suyo is not None and bola[k] is not None:
                        self.reparto[k] = RECIBIDO if bola[k][1] < suyo[1] else 1.0 - RECIBIDO

    def pivotar(self):
        """Entre dos apoyos del mismo pie en el mismo lugar, el pie gira sobre la base de los dedos y sigue sosteniendo."""
        for lado in LADOS:
            bolas = [lado + " bola a", lado + " bola b"]
            pisa = [f for f in range(self.F) if bolas[0] in self.pisa[f]]
            for a, b in zip(pisa, pisa[1:]):
                antes, luego = ([self.pisa[f][n] for n in bolas] for f in (a, b))
                if not 1 < b - a <= PIVOTE * FPS + 1 or np.linalg.norm(np.mean(antes, 0) - np.mean(luego, 0)) > 0.03:
                    continue
                for f in range(a + 1, b):
                    for nombre, p0, p1 in zip(bolas, antes, luego):
                        p = p0 + (p1 - p0) * (f - a) / (b - a)
                        self.pisa[f][nombre] = p
                        self.metas[f].append((*self.h.puntos[lado][nombre.split(" ", 1)[1]], p, APOYO))

    def rodar(self):
        """Qué parte de cada pie sostiene en cada cuadro: un pie no se clava, rueda."""
        rueda, recibe = int(round(RUEDA * FPS)), int(round(RECIBE * FPS))
        for lado in LADOS:
            n = {x: lado + " " + x for x in ("talon", "bola a", "bola b", "punta")}
            pisa = [f for f in range(self.F) if n["bola a"] in self.pisa[f]]
            tramos = np.split(pisa, np.flatnonzero(np.diff(pisa) > 1) + 1)
            for i, tramo in enumerate(tramos):
                centro = [np.mean([self.pisa[f][n["bola a"]], self.pisa[f][n["bola b"]]], axis=0) for f in (tramo[0], tramo[-1])]
                arriba = {}
                if tramo[-1] < self.F - 1:     # antes de despegar
                    for k in range(min(rueda, len(tramo))):
                        arriba[tramo[-1] - k] = 1.0 - k / rueda
                if i and centro[0][1] > np.mean([self.pisa[tramos[i - 1][-1]][n[b]][1] for b in ("bola a", "bola b")]) + 0.05:
                    for k in range(min(recibe, len(tramo))):     # pisa hacia atrás: primero los dedos
                        arriba[tramo[0] + k] = 1.0 - k / recibe
                suelto = [f for f in tramo if n["talon"] not in self.pisa[f]]
                for g in np.split(suelto, np.flatnonzero(np.diff(suelto) > 1) + 1) if suelto else []:
                    for k, f in enumerate(g):     # el pie de atrás mientras empuja
                        sube = min(1.0, (k + 1) / rueda, (len(g) - k) / rueda if g[-1] < tramo[-1] else 1.0)
                        arriba[f] = max(arriba.get(f, 0.0), sube)
                for f, cuanto in arriba.items():
                    self.pisa[f].pop(n["talon"], None)
                    hueso, corrido = self.h.puntos[lado]["talon"]
                    self.alturas[f].append((hueso, corrido, TALON * cuanto, EMPUJA))
                    # pivotea: el centro de la base de los dedos queda en su lugar, y el pie apunta adonde dice su apoyo
                    metas, bolas = [], []
                    for m in self.metas[f]:
                        cual = next((x for x, (h, c) in self.h.puntos[lado].items() if m[0] == h and m[1] is c), None)
                        if m[3] != APOYO or cual is None:
                            metas.append(m)
                        elif cual in ("bola a", "bola b"):
                            bolas.append(m)
                            pass
                            self.alturas[f].append((m[0], m[1], 0.0, APOYO))
                    al_lado = lambda k: unidad(bolas[0][k] - bolas[1][k])
                    self.ejes[f].append((bolas[0][0], al_lado(1), al_lado(2), GIRA_PIE))
                    metas.append((bolas[0][0], (bolas[0][1] + bolas[1][1]) / 2, (bolas[0][2] + bolas[1][2]) / 2, APOYO))
                    if n["punta"] in self.pisa[f]:
                        self.alturas[f].append((*self.h.puntos[lado]["punta"], 0.0, APOYO))
                    self.metas[f] = metas

    @staticmethod
    def rumbo(gira, t):
        """Los grados de un pie en el segundo `t`: arranca y frena suave."""
        if not isinstance(gira, list):
            return gira
        for (t0, g0), (t1, g1) in zip(gira, gira[1:]):
            if t < t1:
                x = np.clip((t - t0) / (t1 - t0), 0.0, 1.0)
                return g0 + (g1 - g0) * x * x * (3 - 2 * x)
        return gira[-1][1]

    def torcer(self, f, hueso, grados, peso):
        if 0 < f < self.F:
            a = np.radians(grados)
            self.ejes[f].append((hueso, np.array([1.0, 0, 0]), np.array([np.cos(a), np.sin(a), 0.0]), peso))

    def plantar(self, reposo):
        """La pose de partida, pero con los pies donde dice `postura`: es la guardia de la que salen los golpes."""
        self.preparar(reposo)
        h, postura = self.h, self.ficha["postura"]
        h.poner(reposo)
        manos = [(l + "Hand", h.puntos[l]["mano"][1]) for l in LADOS]
        pecho = h.punto("Chest", np.zeros(3))[0]
        self.metas[0], self.ejes[0], self.junto[0], self.pisa[0], self.alturas[0] = [], [], [], {}, []
        for hueso, corrido in manos:
            self.junto[0].append((hueso, corrido, "Chest", h.punto(hueso, corrido)[0] - pecho, META))
        self.ejes[0].append(("RightHand", ADELANTE, h.eje("RightHand", ADELANTE)[0], HOJA))
        for lado in LADOS:
            x, y, afuera = postura[lado]
            p = {n: h.punto(*h.puntos[lado][n])[0] for n in ("talon", "bola a", "bola b", "punta")}
            centro = (p["bola a"] + p["bola b"]) / 2
            largo = p["punta"] - p["talon"]     # se endereza antes de abrirlo
            b = np.radians(afuera) * -LADOS[lado] - np.arctan2(largo[0], -largo[1])
            for n, v in p.items():
                v = v - centro
                lugar = np.array([x + v[0] * np.cos(b) - v[1] * np.sin(b), y + v[0] * np.sin(b) + v[1] * np.cos(b), 0.0])
                self.metas[0].append((*h.puntos[lado][n], lugar, APOYO))
                self.pisa[0][lado + " " + n] = lugar
        self.torcer_guardia(postura.get("gira", 0.0))
        self.contornos[0] = self.contorno(0)
        q = reposo.copy()
        q[2] -= 0.08
        return self.quieta(0, q, vueltas=200)[1]

    def torcer_guardia(self, grados):
        a = np.radians(grados)
        self.ejes[0].append(("Hips", np.array([1.0, 0, 0]), np.array([np.cos(a), np.sin(a), 0.0]), TORSION))

    def filo(self):
        return "RightHand", self.h.puntos["Right"]["mano"][1] + ADELANTE * FILO

    # --- la ficha ---

    def cuadros(self, x):
        return int(round(x.get("desde", 0.0) * FPS)), min(self.F - 1, int(round(x.get("hasta", 1e9) * FPS)))

    def preparar(self, reposo):
        """Los apoyos y las metas de cada cuadro."""
        self.reposo = reposo
        self.avance = np.linspace(0, 1, self.F)[:, None] * self.ficha.get("vuelve_a", (0.0, 0.0))
        momentos = [t for m in self.ficha.get("mano", []) for t in (m["en"], m.get("hasta", m["en"]))]
        momentos += [e["en"] for e in self.ficha.get("espada", [])]
        momentos += [e["en"] for e in self.ficha.get("golpe", [])]
        self.claves = {int(round(t * FPS)) for t in momentos}
        self.metas = [[] for _ in range(self.F)]     # (hueso, corrido, lugar, peso)
        self.ejes = [[] for _ in range(self.F)]      # (hueso, eje, dirección, peso)
        self.pisa = [dict() for _ in range(self.F)]  # nombre: lugar en el suelo
        self.h.poner(reposo)
        for a in self.ficha.get("apoyo", []):
            lado = a["pie"]
            desde, hasta = self.cuadros(a)
            corrido = np.append(a.get("mueve", (0.0, 0.0)), 0.0)
            for nombre in a.get("con", ("talon", "bola a", "bola b", "punta")):
                p = sitio = self.h.punto(*self.h.puntos[lado][nombre])[0]
                if "gira" in a:     # grados hacia afuera, sobre la base de los dedos; o [[segundo, grados], ...] si va girando
                    centro = (self.h.punto(*self.h.puntos[lado]["bola a"])[0] + self.h.punto(*self.h.puntos[lado]["bola b"])[0]) / 2
                    v = p - centro
                for f in range(desde, hasta + 1):
                    if "gira" in a:
                        b = np.radians(self.rumbo(a["gira"], f / FPS)) * -LADOS[lado]
                        p = centro + np.array([v[0] * np.cos(b) - v[1] * np.sin(b), v[0] * np.sin(b) + v[1] * np.cos(b), v[2]])
                    p = (p if "gira" in a else sitio) + corrido
                    p[2] = 0.0
                    self.pisa[f][lado + " " + nombre] = p
                    self.metas[f].append((*self.h.puntos[lado][nombre], p, APOYO))
        self.pivotar()
        self.alturas = [[] for _ in range(self.F)]     # (hueso, corrido, alto, peso)
        self.rodar()
        for m in self.ficha.get("mano", []):
            lado, lugar = m["lado"], np.array(m["lugar"], float)
            t = m["en"]
            hasta = m.get("hasta", t)
            for f in range(int(round(t * FPS)), int(round(hasta * FPS)) + 1):
                self.metas[f].append((*self.h.puntos[lado]["mano"], lugar, META))
                if "palma" in m:
                    self.ejes[f].append((lado + "Hand", np.array([LADOS[lado], 0, 0]), unidad(np.array(m["palma"], float)),
                                         3.0))
            if m.get("mira", True):
                for f in range(int(round((t - VISTA_ANTES) * FPS)), int(round(hasta * FPS)) + 1):
                    self.ejes[f].append(("Head", None, lugar, VISTA))
        self.arma = [False] * self.F
        for a in self.ficha.get("arma", []):
            desde, hasta = self.cuadros(a)
            self.arma[desde:hasta + 1] = [True] * (hasta + 1 - desde)
        for e in self.ficha.get("espada", []):
            f = int(round(e["en"] * FPS))
            if "puno" in e:
                self.metas[f].append((*self.h.puntos["Right"]["mano"], np.array(e["puno"], float), e.get("peso", 45.0)))
            if "hoja" in e:
                self.ejes[f].append(("RightHand", ADELANTE, unidad(np.array(e["hoja"], float)), HOJA))
        self.contornos = [self.contorno(f) for f in range(self.F)]
        self.reparto = {}    # cuadro: parte del peso que va al pie de adelante
        self.recibir()
        self.junto = [[] for _ in range(self.F)]     # (hueso, corrido, respecto de, cuánto, peso)
        self.golpes = []     # (cuadro, velocidad en metros por segundo)
        self.estira = {}     # cuadro: (pierna, grados de la rodilla, peso)
        self.palancas = []   # (cuadro, velocidad que le queda a la mano)
        for e in self.ficha.get("golpe", []):
            f, corte = int(round(e["en"] * FPS)), unidad(np.array(e["corte"], float))
            self.golpes.append((f, corte * e["velocidad"]))
            self.metas[f].append((*self.filo(), np.array(e["blanco"], float), BLANCO))
            self.ejes[f].append(("RightHand", ABAJO, corte, CORTE))     # los nudillos miran hacia donde corta
            self.armar_golpe(e, f, corte)
        for m in self.ficha.get("mira", []):
            desde, hasta = self.cuadros(m)
            for f in range(desde, hasta + 1):
                self.ejes[f].append(("Head", None, np.array(m["lugar"], float), VISTA))
        self.empuje = np.zeros((self.F, 3))   # fuerza sobre el cuerpo (en pesos del cuerpo) y altura
        for e in self.ficha.get("empuje", []):
            desde, hasta = self.cuadros(e)
            for f in range(desde, hasta + 1):
                sube = min(1.0, (f - desde) / 6.0, (hasta - f) / 6.0)
                self.empuje[f] = np.array([*e["fuerza"], 0.0]) * sube + [0, 0, e["alto"]]
        # un pie entre dos apoyos pasa por el aire
        self.alto = [{l: 0.0 for l in LADOS} for _ in range(self.F)]
        for l in LADOS:
            toca = [any(k.startswith(l) for k in p) for p in self.pisa]
            f = 0
            while f < self.F:
                if toca[f]:
                    f += 1
                    continue
                g = f
                while g < self.F and not toca[g]:
                    g += 1
                if f > 0 and g < self.F:
                    for k in range(f, g):
                        self.alto[k][l] = PASO_ALTO * np.sin(np.pi * (k - f + 1) / (g - f + 1))
                f = g
        for f in range(self.F):
            quieta = self.ficha.get("reposo", {})
            if self.t[f] <= quieta.get("hasta", 0.0) or self.t[f] >= quieta.get("vuelve", self.t[-1]):
                # al volver puede estar en otro lugar: `vuelve_a`, lo que avanzó
                meta = reposo.copy()
                if self.t[f] > quieta.get("hasta", 0.0):
                    meta[:2] += self.ficha.get("vuelve_a", (0.0, 0.0))
                self.metas[f].append(("reposo", None, meta, SOSTENER))
        for pose in self.ficha.get("pose", []):
            self.metas[int(round(pose["en"] * FPS))].append(("angulos", None, pose["angulos"], pose.get("peso", 3.0)))

    # --- las reglas de un cuadro ---

    def cuadro(self, f, q):
        """Residuos y derivadas de un cuadro, y su centro de masa."""
        h, r, J = self.h, [], []
        h.poner(q)

        def suma(v, D, peso):
            r.append(peso * np.atleast_1d(v))
            J.append(peso * np.atleast_2d(D))
        for hueso, corrido, meta, peso in self.metas[f]:
            if hueso == "reposo":
                suma(q - meta, np.eye(self.n), peso)
            elif hueso == "angulos":
                for nombre, grados in meta.items():
                    i = h.indice[nombre]
                    suma(q[i] - np.radians(grados), np.eye(self.n)[i], peso)
            else:
                p, D = h.punto(hueso, corrido)
                suma(p - meta, D, peso)
        for hueso, corrido, alto, peso in self.alturas[f]:
            p, D = h.punto(hueso, corrido)
            suma(p[2] - alto, D[2], peso)
        for hueso, corrido, otro, cuanto, peso in self.junto[f]:
            (p, D), (o, E) = h.punto(hueso, corrido), h.punto(otro, np.zeros(3))
            suma(p - o - cuanto, D - E, peso)
        for hueso, eje, meta, peso in self.ejes[f]:
            if eje is None:     # mirar un lugar: la cabeza sólo hace lo que no alcanzan los ojos
                ojos = h.punto("Head", np.array([0.0, -0.09, 0.10]))[0]
                eje, meta = ADELANTE, unidad(meta - ojos)
                v = h.eje(hueso, eje)[0]
                angulo = np.arccos(np.clip(v @ meta, -1, 1))
                if angulo <= np.radians(OJOS):
                    continue
                parte = np.radians(OJOS) / angulo
                meta = unidad(meta * np.sin(angulo * (1 - parte)) + v * np.sin(angulo * parte))
            v, D = h.eje(hueso, eje)
            suma(v - meta, D, peso)
        # nada baja del suelo
        for lado in LADOS:
            for nombre, (hueso, corrido) in h.puntos[lado].items():
                if lado + " " + nombre in self.pisa[f]:
                    continue
                p, D = h.punto(hueso, corrido)
                alto = {"mano": 0.03, "dedos": 0.012}.get(nombre, self.alto[f][lado])
                if p[2] < alto:
                    suma(p[2] - alto, D[2], SUELO)
        # topes
        pasa = np.maximum(0, q - self.sobre) + np.minimum(0, q - self.bajo)
        for i in np.flatnonzero(pasa):
            suma(pasa[i], np.eye(self.n)[i], TOPE)
        u = (q - self.medio) / self.ancho
        suma(COMODO * u ** 3, np.diag(3 * COMODO * u ** 2 / self.ancho), 1.0)
        v, D = h.eje("Head", np.array([1.0, 0, 0]))
        suma(v[2], D[2], NIVELADA)
        for lado in LADOS:
            c, k = h.indice["cadera flexion " + lado], h.indice["rodilla " + lado]
            sobra = q[c] - np.radians(ISQUIO_RECTA) - ISQUIO_POR_RODILLA * q[k]
            if sobra > 0:
                D = np.zeros(self.n)
                D[c], D[k] = 1.0, -ISQUIO_POR_RODILLA
                suma(sobra, D, ISQUIO)
        self.plantado(suma, f, q)
        self.choques(suma, self.arma[f])
        self.sostener(suma, len(self.pisa[f]) > 0)
        if self.arma[f]:
            hoja, H = h.eje("RightHand", ADELANTE)
            otra, O = h.eje("LeftHand", ADELANTE)
            suma(otra - hoja, O - H, HOJA)
            (a, A), (b, B) = (h.punto(*h.puntos[l]["mano"]) for l in ("Right", "Left"))
            suma(b - a + SEPARACION * hoja, B - A + SEPARACION * H, AGARRE)
        # coordinación: hacia el promedio de las poses parecidas, más fuerte en lo que esas poses tienen en común
        for i in self.partes:
            d = self.poses[:, i] - q[i]
            distancia = np.einsum("ij,ij->i", d, d)
            cerca = np.argpartition(distancia, VECINAS)[:VECINAS]
            peso = np.exp(-(distancia[cerca] - distancia[cerca].min()) / (2 * MEDIDA ** 2 * len(i)))
            peso /= peso.sum()
            media = peso @ d[cerca]
            ancho = np.sqrt(peso @ (d[cerca] - media) ** 2 + MEDIDA ** 2)
            D = np.zeros((len(i), self.n))
            D[np.arange(len(i)), i] = 1.0 / ancho * MEDIDA
            suma(-media * MEDIDA / ancho, D, COORDINACION)
        self.filos = h.punto(*self.filo()) if any(abs(f - g) == 1 for g, _ in self.golpes) else None
        c, D = h.centro()
        r, J = np.concatenate(r), np.concatenate(J)
        return float(r @ r), J.T @ J, J.T @ r, c, D, self.filos, self.masas(self.arma[f])

    def masas(self, arma):
        """Cada parte del cuerpo como un peso en su centro, y el arma como dos: lugar, derivada y kilos."""
        h = self.h
        P, D, kilos = [], [], []
        for i in range(1, h.m.nbody):
            p, J = h.d.xipos[i].copy(), np.empty((3, h.m.nv))
            mj.mj_jac(h.m, h.d, J, None, p, i)
            k = np.sqrt(1.5 * h.m.body_inertia[i][0] / h.m.body_mass[i])
            if k * k * h.m.body_mass[i] < 0.004:
                P.append(p)
                D.append(J @ h.T)
                kilos.append(h.m.body_mass[i])
                continue
            for e in TETRAEDRO:     # cuatro pesos que giran igual que la parte entera
                v = h.d.xmat[i].reshape(3, 3) @ e * k
                mj.mj_jac(h.m, h.d, J, None, p + v, i)
                P.append(p + v)
                D.append(J @ h.T)
                kilos.append(h.m.body_mass[i] / 4)
        for a in self.mitades if arma else ():
            p, J = h.punto("RightHand", h.puntos["Right"]["mano"][1] + ADELANTE * a)
            P.append(p)
            D.append(J)
            kilos.append(self.kilos_arma / 2)
        return np.array(P), np.array(D), np.array(kilos)

    def tramo(self, desde, q):
        return [self.cuadro(desde + i, x) for i, x in enumerate(q)]

    # --- de dónde partir ---

    def quieta(self, f, q, vueltas=40):
        """La mejor pose de un cuadro solo, como si estuviera detenida: con el centro de masa encima de los pies."""
        def medir(q):
            costo, H, g, c, D, *_ = self.cuadro(f, q)
            if self.contornos[f] is not None:
                n, tope = self.contornos[f]
                z = c[:2] + self.empuje[f][:2] * self.empuje[f][2]
                sale = np.maximum(0, n @ z - tope)
                E = EQUILIBRIO * n @ D[:2]
                costo += float(np.sum((EQUILIBRIO * sale) ** 2))
                E = E[sale > 0]
                H, g = H + E.T @ E, g + E.T @ (EQUILIBRIO * sale[sale > 0])
            return costo, H, g
        costo, H, g = medir(q)
        freno = 1e-2
        for _ in range(vueltas):
            nuevo = q + np.clip(-np.linalg.solve(H + freno * np.eye(self.n), g), -0.4, 0.4)
            otro = medir(nuevo)
            if otro[0] < costo:
                listo = costo - otro[0] < 1e-3 * costo
                q, (costo, H, g), freno = nuevo, otro, max(1e-4, freno / 5)
                if listo:
                    break
            else:
                freno *= 8
                if freno > 1e6:
                    break
        return costo, q

    def candidatas(self, f):
        azar = np.random.default_rng(f)
        base = self.reposo.copy()
        base[:2] += self.avance[f]
        partidas = [base]
        for i in azar.choice(len(self.poses), PARTIDAS - 1, replace=False):
            q = self.poses[i].copy()
            q[:2], q[3] = base[:2], base[3]
            q[2] = base[2]
            partidas.append(np.where(np.abs(q[4]) + np.abs(q[5]) > 1.2, base, q))
        return [self.quieta(f, q) for q in partidas]

    def partir(self, grupo):
        """Las poses de los momentos clave, elegidas para que la cadena salte poco, y unidas por el camino más suave."""
        claves = sorted({0, self.F - 1} | {f for f in range(self.F) if f in self.claves})
        opciones = grupo.map(self.candidatas, claves, chunksize=1)
        costo, vino = [np.array([c for c, _ in opciones[0]])], []
        for (f0, antes), (f1, ahora) in zip(zip(claves, opciones), list(zip(claves, opciones))[1:]):
            peso = SALTO / max(0.15, (f1 - f0) / FPS)
            salto = np.array([[peso * np.sum((b - a) ** 2) for _, a in antes] for _, b in ahora]) + costo[-1]
            vino.append(salto.argmin(axis=1))
            costo.append(salto.min(axis=1) + [c for c, _ in ahora])
        i = int(costo[-1].argmin())
        camino = [i]
        for v in reversed(vino):
            i = int(v[i])
            camino.append(i)
        elegidas = np.array([opciones[k][i][1] for k, i in enumerate(reversed(camino))])
        return PchipInterpolator(claves, elegidas, axis=0)(np.arange(self.F))

    def choques(self, suma, arma=False):
        h = self.h
        capsulas = [(hueso, np.array(a), np.array(b), radio) for hueso, a, b, radio in CAPSULAS]
        for lado in LADOS:
            capsulas += [(lado + "UpperLeg", 0.3 * self.largo(lado, "UpperLeg"), self.largo(lado, "UpperLeg"), MUSLO),
                         (lado + "LowerLeg", np.zeros(3), self.largo(lado, "LowerLeg"), PANTORRILLA)]
        for lado in LADOS:
            ante = self.largo(lado, "LowerArm")
            puntos = [(lado + "LowerArm", 0.0 * ante, ANTEBRAZO), (lado + "LowerArm", 0.5 * ante, ANTEBRAZO),
                      (lado + "LowerArm", ante, MANO), (*h.puntos[lado]["mano"], MANO), (*h.puntos[lado]["dedos"], DEDOS),
                      (lado + "Hand", PULGAR, 0.025)]
            if arma and lado == "Right":     # la hoja tampoco atraviesa el cuerpo
                puntos += [(lado + "Hand", h.puntos[lado]["mano"][1] + ADELANTE * s, 0.05) for s in HOJA_PUNTOS]
                puntos += [(lado + "Hand", h.puntos[lado]["mano"][1] + ADELANTE * 0.07 + ABAJO * s, 0.03) for s in GUARDA]
            for hueso, corrido, grueso in puntos:
                p, D = h.punto(hueso, corrido)
                for otro, a, b, radio in capsulas:
                    i = h.id[otro]
                    R, o = h.d.xmat[i].reshape(3, 3), h.d.xpos[i]
                    local = R.T @ (p - o)
                    s = np.clip((local - a) @ (b - a) / ((b - a) @ (b - a)), 0.0, 1.0)
                    c = a + s * (b - a)
                    v = p - o - R @ c
                    lejos = np.linalg.norm(v)
                    if lejos < radio + grueso:
                        _, E = h.punto(otro, c)
                        suma(lejos - radio - grueso, (v / max(lejos, 1e-6)) @ (D - E), CHOQUE)

    def plantado(self, suma, f, q):
        """La postura de cualquier movimiento: la que menos cansa, la espalda con su curva, la cabeza sobre el ombligo, cada
        rodilla hacia su punta y, en un golpe, el peso en el pie que toca."""
        h = self.h
        delante = self.reparto.get(f)
        i = h.indice["columna flexion"]
        suma(q[i] - np.radians(CURVA), np.eye(self.n)[i], ESPALDA)
        (a, A), (b, B) = h.punto("Neck", np.zeros(3)), h.punto("Spine", np.zeros(3))
        frente = unidad(h.eje("Hips", ADELANTE)[0] * [1, 1, 0])
        suma((a - b - ADELANTADA * frente)[:2], (A - B)[:2], CABEZA)
        for parte, reposo, peso in (("flexion", CUELLO, CUELLO_FLEXION), ("lado", 0.0, CUELLO_FLEXION), ("giro", 0.0, CUELLO_GIRO)):
            i = h.indice["cuello " + parte]
            suma(q[i] - np.radians(reposo), np.eye(self.n)[i], peso)
        for lado in LADOS:
            i = h.indice["rodilla " + lado]
            falta = (np.radians(LISTA + self.hunde) if self.golpes else self.reposo[i]) - q[i]
            if f in self.estira and self.estira[f][0] == lado:
                suma(q[i] - np.radians(self.estira[f][1]), np.eye(self.n)[i], self.estira[f][2])
            elif falta > 0:
                suma(falta, -np.eye(self.n)[i], RESORTE * (1 + self.hunde / 15))
            i = h.indice["codo " + lado]
            if self.estira and q[i] < np.radians(CODO_VIVO):
                suma(q[i] - np.radians(CODO_VIVO), np.eye(self.n)[i], SOSTEN)
        c, C = h.centro()
        apoyados = [l for l in LADOS if l + " bola a" in self.pisa[f]]
        for lado in apoyados:
            (a, A), (b, B) = h.punto(*h.puntos[lado]["bola a"]), h.punto(*h.puntos[lado]["talon"])
            (k, K) = h.punto(lado + "LowerLeg", np.zeros(3))
            pie, Dp = (a + b) / 2, (A + B) / 2
            w, v = c - pie, k - pie
            u = unidad(w)
            fuera = np.eye(3) - np.outer(u, u)
            du = fuera @ (C - Dp) / np.linalg.norm(w)
            suma(fuera @ v, fuera @ (K - Dp) - (u @ v) * du - np.outer(u, v @ du), PIERNA / len(apoyados))
        pies = {}
        for lado in LADOS:
            (t, T), (b, B), (k, K) = h.punto(*h.puntos[lado]["talon"]), h.punto(*h.puntos[lado]["punta"]), h.punto(
                lado + "LowerLeg", np.zeros(3))
            largo = unidad((b - t)[:2])
            al_lado = np.array([-largo[1], largo[0]])
            suma((k - t)[:2] @ al_lado, al_lado @ (K - T)[:2], RODILLA_PIE)
            pies[lado] = ((t + b) / 2, (T + B) / 2)
        if delante is not None and len(apoyados) == 2:
            (a, A), (b, B) = sorted(pies.values(), key=lambda x: x[0][1])     # el de adelante primero
            suma((c - delante * a - (1 - delante) * b)[:2], (C - delante * A - (1 - delante) * B)[:2], PESO * (2 if f in self.estira else 1))

    def entremedio(self, f, q):
        """Los choques a medio camino entre un cuadro y el siguiente: una hoja a 20 m/s avanza 60 cm por cuadro y
        atraviesa una oreja sin tocarla en ninguno."""
        r, J = [], []

        def suma(v, D, peso):
            r.append(peso * np.atleast_1d(v))
            J.append(peso * np.atleast_2d(D) / 2)
        self.h.poner(q)
        self.choques(suma, self.arma[f])
        return (np.concatenate(r), np.concatenate(J)) if r else None

    def sostener(self, suma, apoyado):
        """Cuánto se aparta cada peso de donde no cuesta sostenerlo (colgando, o encima de su apoyo), en partes de lo que
        aguanta la articulación que lo sostiene."""
        h = self.h
        pierna = 0.66
        for lado in LADOS:
            hombro, A = h.punto(lado + "UpperArm", np.zeros(3))
            brazo = np.linalg.norm(self.largo(lado, "UpperArm"))
            entero = brazo + np.linalg.norm(self.largo(lado, "LowerArm"))
            for hueso, corrido, peso, largo in ((lado + "LowerArm", np.zeros(3), 0.030, brazo),
                                                (lado + "Hand", np.zeros(3), 0.020, entero)):
                p, D = h.punto(hueso, corrido)
                suma(p - hombro + [0, 0, largo], D - A, ESFUERZO * peso / HOMBRO / pierna)
        cadera, A = h.punto("Hips", np.zeros(3))
        for hueso, peso in (("Chest", 0.36), ("Head", 0.16)):
            p, D = h.punto(hueso, np.array([0, 0, 0.06]))
            suma((p - cadera)[:2], (D - A)[:2], ESFUERZO * peso / CADERA / pierna)
        if apoyado:
            c, D = h.centro()
            for lado in LADOS:
                p, A = h.punto(lado + "LowerLeg", np.zeros(3))
                suma((p - c)[:2], (A - D)[:2], ESFUERZO * 0.4 / RODILLA / pierna)

    def largo(self, lado, hueso):
        hijo = {"UpperLeg": "LowerLeg", "LowerLeg": "Foot", "LowerArm": "Hand", "UpperArm": "LowerArm"}[hueso]
        return self.h.m.body(lado + hijo).pos

    # --- las reglas entre cuadros ---

    def contorno(self, f):
        """Los lados de la zona de apoyo como `normal · p <= tope`, o None en el aire."""
        p = [v[:2] for v in self.pisa[f].values()]
        if len(p) < 3:
            return None
        from scipy.spatial import ConvexHull
        e = ConvexHull(np.array(p)).equations
        return e[:, :2], -e[:, 2] - MARGEN

    def suelo(self, cuadros, f):
        """La fuerza que tiene que hacer el suelo y el punto donde la hace, con cada parte del cuerpo y el arma por
        separado: así cuentan los giros. Devuelve también las derivadas respecto de los tres cuadros."""
        (P0, D0, m0), (P, D, m), (P2, D2, m2) = (cuadros[k][6] for k in (f - 1, f, f + 1))
        n = min(len(m0), len(m), len(m2))
        P0, P, P2, D0, D, D2, m = P0[:n], P[:n], P2[:n], D0[:n], D[:n], D2[:n], m[:n]
        k = FPS * FPS
        A = (P2 - 2 * P + P0) * k + [0, 0, G]
        F = m @ A
        dF = [np.tensordot(m, x, 1) * w for x, w in ((D0, k), (D, -2 * k), (D2, k))]
        alto = max(F[2], 0.3 * m.sum() * G)
        z, dz = np.empty(2), [np.empty((2, self.n)) for _ in range(3)]
        for i in range(2):
            N = m @ (A[:, 2] * P[:, i] - P[:, 2] * A[:, i])
            z[i] = N / alto
            for s, (x, w) in enumerate(((D0, k), (D, -2 * k), (D2, k))):
                dN = (m * P[:, i] * w) @ x[:, 2] - (m * P[:, 2] * w) @ x[:, i]
                if s == 1:
                    dN = dN + (m * A[:, 2]) @ x[:, i] - (m * A[:, i]) @ x[:, 2]
                dz[s][i] = (dN - (z[i] * dF[s][2] if F[2] >= alto else 0)) / alto
        e = self.empuje[f]
        return F, z + e[:2] * e[2], dz, dF

    def mano_invisible(self, cuadros, f, crudo=False):
        """Lo que tendría que sostener al cuerpo desde afuera: la fuerza y el giro que pide el movimiento menos lo mejor
        que pueden dar los pies, que sólo empujan y no resbalan. Si es cero, el movimiento se sostiene solo."""
        (P0, D0, m0), (P, D, m), (P2, D2, m2) = (cuadros[k][6] for k in (f - 1, f, f + 1))
        n = min(len(m0), len(m), len(m2))
        P0, P, P2, D0, D, D2, m = P0[:n], P[:n], P2[:n], D0[:n], D[:n], D2[:n], m[:n]
        k = FPS * FPS
        A = (P2 - 2 * P + P0) * k + [0, 0, G]
        pies = np.array(list(self.pisa[f].values()))
        medio = pies.mean(0)
        x = P - medio
        peso = m.sum() * G
        afuera = np.append(self.empuje[f][:2], 0.0) * peso
        b = np.concatenate([m @ A - afuera, m @ np.cross(x, A) - np.cross([0, 0, self.empuje[f][2]], afuera)])
        J = []
        for s, (d, w) in enumerate(((D0, k), (D, -2 * k), (D2, k))):
            q = np.empty((6, self.n))
            q[:3] = np.tensordot(m, d, 1) * w
            for a, (u, v) in enumerate(((1, 2), (2, 0), (0, 1))):
                q[3 + a] = (m * x[:, u] * w) @ d[:, v] - (m * x[:, v] * w) @ d[:, u]
                if s == 1:
                    q[3 + a] += (m * A[:, v]) @ d[:, u] - (m * A[:, u]) @ d[:, v]
            J.append(q)
        gen = []
        for p in pies:
            lejos = np.linalg.norm(p - medio)
            p = (p - medio) * max(0.0, 1 - MARGEN / max(lejos, 1e-6))
            for a in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                e = np.array([a[0] * ROCE, a[1] * ROCE, 1.0])
                gen.append(np.concatenate([e, np.cross(p, e)]))
        W = np.array([MANO_FUERZA] * 3 + [MANO_GIRO] * 3) / peso
        B = W[:, None] * np.array(gen).T
        y, _ = nnls(B, W * b / peso, maxiter=500)
        falta = W * b - B @ y * peso
        if crudo:
            return np.linalg.norm(falta[:3] / W[:3]), np.linalg.norm(falta[3:] / W[3:])
        U, s, _ = np.linalg.svd(B[:, y > 1e-9], full_matrices=False) if (y > 1e-9).any() else (np.zeros((6, 0)), np.zeros(0), 0)
        U = U[:, s > 1e-6 * s.max()] if len(s) else U
        lleno = [W[:, None] * q for q in J]
        return falta, [q - U @ (U.T @ q) for q in lleno], lleno

    def fuerza_de_manos(self, cuadros, f):
        """El giro que las dos manos le hacen al arma, entre las palmas: lo que cuesta acelerarla, frenarla y sostenerla.
        Devuelve N·m y sus derivadas respecto de los tres cuadros."""
        k = FPS * FPS
        P0, P, P2 = (cuadros[j][6][0][-2:] for j in (f - 1, f, f + 1))
        D0, D, D2 = (cuadros[j][6][1][-2:] for j in (f - 1, f, f + 1))
        largo = self.mitades[1] - self.mitades[0]
        u = (-SEPARACION / 2 - self.mitades[0]) / largo     # entre las palmas, sobre la línea de las dos mitades
        x, dx = P - (P[0] + (P[1] - P[0]) * u), D - (D[0] + (D[1] - D[0]) * u)
        A, m = (P2 - 2 * P + P0) * k + [0, 0, G], self.kilos_arma / 2
        cruz = lambda v, M: np.cross(v[None, :], M.T).T
        J = [m * w * sum(cruz(x[i], d[i]) for i in (0, 1)) for d, w in ((D0, k), (D, -2 * k), (D2, k))]
        J[1] = J[1] - m * sum(cruz(A[i], dx[i]) for i in (0, 1))
        return m * np.cross(x, A).sum(0), J

    def fisica(self, c, cuadros):
        """Residuos sobre el centro de masa: equilibrio con apoyos, caída libre sin ellos."""
        salida = []
        for f in range(1, self.F - 1):
            a = (c[f + 1] - 2 * c[f] + c[f - 1]) * FPS * FPS
            cual = (f - 1, f, f + 1)
            if self.par and all(self.arma[f - 1:f + 2]):
                T, J = self.fuerza_de_manos(cuadros, f)
                pide = np.linalg.norm(T)
                if pide > self.par:
                    salida.append((np.array([PAR * (pide / self.par - 1)]), cual, [PAR / self.par * (T / pide)[None] @ j for j in J]))
            if not self.pisa[f]:
                # en metros: la aceleración que sobra, vista como lo que desplaza en 0,1 s
                k = VUELO * 0.01 * FPS * FPS / 9.0
                salida.append((k * (a + [0, 0, G]) / (FPS * FPS), cual, [k * np.eye(3), -2 * k * np.eye(3), k * np.eye(3)]))
                continue
            falta, D, lleno = self.mano_invisible(cuadros, f)
            salida.append((falta, cual, D, lleno))
        return salida

    def todo(self, q):
        cortes = np.linspace(0, self.F, 2 * PROCESOS + 1).astype(int)
        partes = self.grupo.starmap(self.tramo, [(a, q[a:b]) for a, b in zip(cortes, cortes[1:])], chunksize=1)
        cuadros = [x for parte in partes for x in parte]
        c = np.array([x[3] for x in cuadros])
        costo = sum(x[0] for x in cuadros)
        fisica = [(r, cual, [j @ cuadros[f][4] if j.shape[1] == 3 else j for f, j in zip(cual, Js)], *lleno)
                  for r, cual, Js, *lleno in self.fisica(c, cuadros)]
        for f, v in self.golpes:
            (a, A), (b, B) = cuadros[f - 1][5], cuadros[f + 1][5]
            k = RAPIDEZ * FPS / 2.0
            fisica.append((RAPIDEZ * ((b - a) * FPS / 2.0 - v), (f - 1, f + 1), [-k * A, k * B]))
        for f, v in self.palancas:
            u = -self.mitades[0] / (self.mitades[1] - self.mitades[0])     # el puño, sobre la línea de las dos mitades del arma
            (a, A), (b, B) = ((P[-2] + (P[-1] - P[-2]) * u, D[-2] + (D[-1] - D[-2]) * u) for P, D in (cuadros[k][6][:2] for k in (f - 1, f + 1)))
            k = PALANCA * FPS / 2.0
            fisica.append((PALANCA * ((b - a) * FPS / 2.0 - v), (f - 1, f + 1), [-k * A, k * B]))
        tramo = int(round(ANTES * FPS))
        rapidos = sorted({k for f, _ in self.golpes for k in range(f - tramo, f + tramo) if 0 <= k < self.F - 1})
        medios = self.grupo.starmap(self.entremedio, [(f, (q[f] + q[f + 1]) / 2) for f in rapidos], chunksize=4)
        fisica += [(m[0], (f, f + 1), [m[1], m[1]]) for f, m in zip(rapidos, medios) if m]
        costo += sum(float(x[0] @ x[0]) for x in fisica)
        for orden, peso in ((3, self.liso[0]), (2, self.liso[1])):
            d = np.diff(q, orden, axis=0) * FPS ** orden * peso
            costo += float(np.sum(d * d)) / FPS
        quieto = np.diff(c, axis=0) * FPS * CENTRO * 10
        return costo + float(np.sum(quieto ** 2)) / FPS, cuadros, fisica, c

    def generar(self, cuenta=False, desde=None):
        global TRABAJO
        TRABAJO = self
        with get_context("fork").Pool(PROCESOS) as grupo:
            self.grupo = Grupo(grupo)
            return self.resolver(self.partir(self.grupo) if desde is None else desde, cuenta=cuenta)

    def resolver(self, q, vueltas=60, cuenta=False):
        n, F = self.n, self.F
        # lo que no cambia: la suavidad
        fijo = np.zeros((F, 4, n, n))
        for orden, peso in ((3, self.liso[0]), (2, self.liso[1])):
            d = np.diff(np.eye(F), orden, axis=0) * FPS ** orden / np.sqrt(FPS)
            S = d.T @ d
            for f in range(F):
                for k in range(min(4, F - f)):
                    fijo[f, k][np.diag_indices(n)] += S[f, f + k] * peso ** 2
        costo, cuadros, fisica, c = self.todo(q)
        freno, historia, flojas = 1.0, [costo], 0
        for vuelta in range(vueltas):
            H, g = fijo.copy(), np.zeros((F, n))
            for f in range(F):
                for k in range(-3, 4):
                    if 0 <= f + k < F:
                        g[f] += np.diag(fijo[min(f, f + k), abs(k)]) * q[f + k]
                H[f, 0] += cuadros[f][1]
                g[f] += cuadros[f][2]
            # al moverse cambia qué parte del pie empuja, y el paso que parecía bueno se pasa de largo. `tope` es lo más que puede
            # crecer la mano invisible en cualquier caso: al frenar se suma, y el paso deja de confiar en los pies
            tope = np.zeros((F, 4, n, n))
            for r, cual, D, *lleno in fisica:
                for a, f in enumerate(cual if lleno else ()):
                    for b in range(a, len(cual)):
                        tope[f, cual[b] - f] += lleno[0][a].T @ lleno[0][b]
                for a, f in enumerate(cual):
                    g[f] += D[a].T @ r
                    for b in range(a, len(cual)):
                        H[f, cual[b] - f] += D[a].T @ D[b]
            k = CENTRO * 10 * np.sqrt(FPS)
            for f in range(F - 1):
                A, B, v = cuadros[f][4], cuadros[f + 1][4], c[f + 1] - c[f]
                H[f, 0] += k * k * A.T @ A
                H[f + 1, 0] += k * k * B.T @ B
                H[f, 1] -= k * k * A.T @ B
                g[f] -= k * k * A.T @ v
                g[f + 1] += k * k * B.T @ v
            banda, frena = self.a_banda(H), self.a_banda(tope)
            mejora = False
            while freno < 1e7:
                b = banda + min(1.0, freno / CONFIA) * frena
                b[-1] += freno
                paso = cho_solve_banded((cholesky_banded(b, check_finite=False), False), -g.ravel(),
                                        check_finite=False).reshape(F, n)
                nuevo = q + np.clip(paso, -0.35, 0.35)
                otro = self.todo(nuevo)
                if otro[0] < costo:
                    mejora = costo - otro[0] > 2e-4 * costo
                    q, (costo, cuadros, fisica, c) = nuevo, self.asentar(nuevo, otro)
                    freno = max(1e-3, freno / 4)
                    break
                freno *= 4
            historia.append(costo)
            # una vuelta floja no es el final: los apoyos que empujan cambian de golpe y el paso siguiente suele destrabarse
            flojas = 0 if mejora else flojas + 1
            if flojas == PACIENCIA or freno >= 1e7:
                break
        if cuenta:
            print("costo", " ".join("%.0f" % x for x in historia[::max(1, len(historia) // 10)]), "en", vuelta + 1)
        return q

    def asentar(self, q, hecho):
        """Después de cada paso bueno; `parkour.py` vuelve a mirar qué partes del cuerpo se apoyan."""
        return hecho

    def a_banda(self, H):
        """Los bloques sobre la diagonal, en el orden que pide `cholesky_banded`."""
        n, F = self.n, self.F
        W = 4 * n - 1
        b = np.zeros((W + 1, F * n))
        i, j = np.indices((n, n))
        for k in range(4):
            fila, columna = i, j + k * n
            arriba = columna >= fila
            for f in range(F - k):
                b[W + (fila - columna)[arriba], (f * n + columna)[arriba]] = H[f, k][arriba]
        return b

    def pisadas(self):
        """Por pie: [desde, hasta, x, y] en segundos y metros, de la base de los dedos. Para llevarlo a otro cuerpo sin adivinar."""
        salida = {}
        for l in LADOS:
            lista = []
            for f in range(self.F):
                if l + " bola a" not in self.pisa[f]:
                    continue
                p = (self.pisa[f][l + " bola a"] + self.pisa[f][l + " bola b"])[:2] / 2
                if lista and f - lista[-1][1] <= 2 and np.linalg.norm(p - lista[-1][2:]) < 0.03:
                    lista[-1][1] = f
                else:
                    lista.append([f, f, *p])
            salida[l] = [[round(a / FPS, 4), round(b / FPS, 4), round(float(x), 5), round(float(y), 5)] for a, b, x, y in lista]
        return salida

    def informe(self, q):
        """Lo que se cumplió, en unidades que se entienden."""
        peor = {}
        centro, masas, zmp_fuera, vuelo, pisada = [], [], [], [], []
        for f in range(self.F):
            self.h.poner(q[f])
            for hueso, corrido, lugar, peso in self.metas[f]:
                if corrido is not None:
                    que = {APOYO: "apoyo", BLANCO: "blanco"}.get(peso, "mano")
                    peor[que] = max(peor.get(que, 0), 1000 * np.linalg.norm(self.h.punto(hueso, corrido)[0] - lugar))
            centro.append(self.h.centro()[0])
            masas.append((None,) * 6 + (self.masas(self.arma[f]),))
        c = np.array(centro)
        for f in range(1, self.F - 1):
            a = (c[f + 1] - 2 * c[f] + c[f - 1]) * FPS * FPS
            if self.contornos[f] is None and self.pisa[f]:     # sobre dos puntos no hay contorno que medir
                continue
            if self.contornos[f] is None:
                vuelo.append(np.linalg.norm(a + [0, 0, G]).round(1))
            else:
                n, tope = self.contornos[f]
                fuerza, z, _, _ = self.suelo(masas, f)
                pisada.append((np.linalg.norm(fuerza[:2]) / max(fuerza[2], 1.0), fuerza[2] / (self.h.masa * G)))
                zmp_fuera.append(1000 * np.max(n @ z - tope - MARGEN))
        print("   mm de error: " + ", ".join("%s %.0f" % v for v in peor.items()))
        if zmp_fuera:
            fuera = np.array(zmp_fuera)
            print("   equilibrio: %.0f mm fuera de los pies en el peor cuadro (negativo es dentro); %d de %d cuadros fuera, "
                  "%d por más de 5 cm" % (fuera.max(), np.sum(fuera > 0), len(fuera), np.sum(fuera > 50)))
        manos = np.array([self.mano_invisible(masas, f, crudo=True) if self.pisa[f] else (0, 0) for f in range(1, self.F - 1)])
        print("   mano invisible: %.0f N y %.0f N·m en el peor cuadro, %.0f y %.0f de media; %d de %d cuadros piden más de 20 N "
              "o 5 N·m (el cuerpo pesa %.0f N)" % (*manos.max(0), *manos.mean(0), np.sum((manos > [20, 5]).any(1)), len(manos),
                                                 self.h.masa * G))
        if self.par:
            pide = [np.linalg.norm(self.fuerza_de_manos(masas, f)[0]) for f in range(1, self.F - 1) if all(self.arma[f - 1:f + 2])]
            print("   arma: las manos hacen hasta %.0f N·m sobre el mango (pueden %.0f); %d cuadros por encima" % (
                max(pide), self.par, np.sum(np.array(pide) > 1.05 * self.par)))
        if pisada:
            roce, peso = np.array(pisada).T
            print("   pies: necesitan un roce de hasta %.2f (zapato en piso: 0,8) y cargan entre %.1f y %.1f veces el peso" % (
                roce.max(), peso.min(), peso.max()))
        for f, v in self.golpes:
            p = []
            for k in range(self.F):
                self.h.poner(q[k])
                p.append(self.h.punto(*self.filo())[0])
            rapido = np.linalg.norm(np.diff(p, axis=0), axis=1) * FPS
            u = (p[f + 1] - p[f - 1]) * FPS / 2
            print("   golpe en %.2f s: %.1f m/s de %.1f, a %.0f° de lo pedido" % (
                self.t[f], np.linalg.norm(u), np.linalg.norm(v), np.degrees(np.arccos(unidad(u) @ unidad(v)))))
        if vuelo:
            print("   vuelo: aceleración a %.1f m/s² de la gravedad (%s)" % (max(vuelo), " ".join("%.0f" % v for v in vuelo)))
        return c


def a_60(q, fps=None):
    fps = fps or FPS
    t = np.arange(len(q)) / fps
    return CubicSpline(t, q, axis=0)(np.arange((len(q) - 1) * FPS_JUEGO // fps + 1) / FPS_JUEGO)


def ritmo(fps):
    """Cuántos cuadros por segundo se resuelven. Lo rápido se afina a 60: a 30 una espada gira 40° entre dos cuadros y se
    pierde parte del empujón que da."""
    global FPS
    FPS = fps


def ritmo_de(q, ficha):
    return int(round((len(q) - 1) / ficha["duracion"]))


def pose_del_clip(humano, glb, clip, cuadro=0):
    q = humano.imitar(glb.pose(clip), humano.cuerpo, np.array([cuadro]))[0, :-1]
    humano.poner(q)
    q[2] -= min(humano.punto(*humano.puntos[l][p])[0][2] for l in LADOS for p in ("talon", "bola a", "bola b"))
    return q


def main():
    ruta, salida = sys.argv[1:3]
    ficha = leer(ruta)
    zurda = ficha.get("arriba") == "Left"     # la izquierda junto a la guarda: se resuelve el reflejo, y al final se refleja
    if zurda:
        ficha = reflejar(ficha)
    glb = Glb(GLB)
    humano = Humano(glb)
    sin = sys.argv[sys.argv.index("--sin") + 1].split(",") if "--sin" in sys.argv else ()
    ya = np.load(sys.argv[sys.argv.index("--ya") + 1]) if "--ya" in sys.argv else None
    if ya is not None:
        ritmo(ritmo_de(ya, ficha))
    mov = Movimiento(humano, ficha, sin=sin)
    reposo = pose_del_clip(humano, glb, ficha.get("empieza", "idle-loop"))
    if "postura" in ficha:
        reposo = mov.plantar(reposo)
    mov.preparar(reposo)
    if ya is not None:     # un movimiento resuelto antes, sin volver a calcularlo
        q = ya
    else:     # `--desde` parte de una solución anterior del mismo largo: varias veces más rápido
        antes = np.load(sys.argv[sys.argv.index("--desde") + 1]) if "--desde" in sys.argv else None
        q = mov.generar(cuenta=True, desde=antes if antes is not None and len(antes) == mov.F else None)
        if "golpe" in ficha and "--borrador" not in sys.argv:     # a 30 alcanza para mirar
            q = a_60(q)
            ritmo(FPS_JUEGO)
            mov = Movimiento(humano, ficha, sin=sin)
            mov.preparar(reposo)
            q = mov.generar(cuenta=True, desde=q)
    print("%s: %.1f s" % (ficha["nombre"], ficha["duracion"]))
    mov.informe(q)
    q60 = np.clip(a_60(q), humano.minimo, humano.maximo)
    pose = humano.pose_glb(q60)
    for x in faltas(humano.cuerpo.medir(pose)):
        print("   falta: %s %s %.0f° %s en el cuadro %d (%d)" % (x["que"], x["lado"], x["valor"], x["sentido"], x["cuadro"],
                                                                x["cuadros"]))
    cuadros = []
    pisadas = mov.pisadas()
    if zurda:
        orden, signo = espejo(humano.nombres)
        q60 = q60[:, orden] * signo
        pisadas = {l: [[a, b, -x, y] for a, b, x, y in pisadas[o]] for l, o in (("Left", "Right"), ("Right", "Left"))}
    for x in q60:
        D, P = humano.huesos(x)
        cuadros.append(dict(giros={h: m.round(6).tolist() for h, m in D.items()}, cadera=P["Hips"].round(6).tolist(),
                            manos={l: humano.punto(*humano.puntos[l]["mano"])[0].round(5).tolist() for l in LADOS}))
    os.makedirs(os.path.dirname(os.path.abspath(salida)), exist_ok=True)
    with open(salida, "w", encoding="utf-8") as fh:
        json.dump(dict(clip=ficha["nombre"], arriba="Left" if zurda else "Right", pisadas=pisadas, cuadros=cuadros, objetos=ficha.get("objeto", []),
                       arma="Espada2H" if "arma" in ficha else None), fh)
    np.save(salida[:-5] + ".npy", q)


if __name__ == "__main__":
    main()
