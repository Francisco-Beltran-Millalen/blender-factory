"""El ragdoll con músculos para clips ya hechos: dice qué articulación no puede hacer el clip, en qué cuadro y por cuánto.

Instalar, una vez, desde `animation/` (Python 3.11 o más; las versiones probadas están en `simulacion/requirements.txt`):

    uv venv simulacion/.venv
    uv pip install --python simulacion/.venv/bin/python mujoco numpy scipy

Lo normal se mide en la Universal Animation Library 1 y 2, que no está en git: dónde va cada una, en `referencias/README.md`.

Usar, desde `animation/`:

    simulacion/.venv/bin/python -W ignore simulacion/juez_clip.py <glb> [patrones] [--json salida.json]

`patrones`: nombres de clip del `.glb` con comodines (`jog-turn-*`); sin ellos, todos. `--json`: escribe además el informe completo.
`-W ignore` calla los avisos de MuJoCo al armar el muñeco.

`juez.py` juzga si un golpe se sostiene solo, y a ese examen no llega ni un clip de caminar hecho por un animador: en el trote
del juego manda el clip. Aquí el muñeco hace el clip con una mano que lo ayuda en la cadera, y se mide cuánto ayuda:

    ayuda      el empujón de afuera, en pesos del cuerpo, que los pies no alcanzan a dar
    fuerza     qué parte de su máximo pide cada articulación
    se aparta  cuántos grados se queda atrás una articulación porque llegó a su máximo

Los ángulos se filtran a `CORTE` Hz, como en biomecánica: la física no sirve para golpes de un cuadro, que son de `suavidad.py`.
Lo normal es lo que piden los clips de un animador, llevados a la talla del goblin y pasados por lo mismo. Un ciclo se repite
`VUELTAS` veces y se mide la del medio.
"""
import argparse
import fnmatch
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(AQUI, "..", "generador"), AQUI]
try:
    import mujoco as mj
    import numpy as np
    from scipy.interpolate import CubicSpline
    from scipy.optimize import nnls
    from scipy.signal import butter, sosfiltfilt
except ImportError as falta:
    raise SystemExit("juez_clip: falta el paquete «%s»; cómo instalarlo, al principio de simulacion/juez_clip.py" % falta.name)

import juez  # noqa: E402
import mover  # noqa: E402
import suavidad  # noqa: E402
from humano import A_BLENDER, LADOS, Humano  # noqa: E402
from revisar_cuerpo import FPS, UAL, Cuerpo, Glb  # noqa: E402

VUELTAS = 3
CORTE = 12.0                        # Hz
ORILLA = 30                         # cuadros que se reflejan en cada punta antes de filtrar
PARTES = 8                          # pasos de física por cuadro
TIRA, FRENA = 900.0, 60.0           # cuánto corrige cada articulación lo que se aparta (1/s² y 1/s)
HOLGURA = np.radians(5.0)           # lo que cede una articulación después de su límite
PESO_ARTICULAR = 0.05               # cuánto pesa, al repartir el empuje en los pies, aliviar las articulaciones frente a la cadera
PESO_ECONOMIA = 1e-4                # y cuánto, no empujar de más
VUELTAS_NNLS = 800                  # iteraciones, como mucho
OTRA_TALLA = 0.02                   # parte de diferencia de pierna desde la que se cambia también el tiempo
PUNTAS_SUELTAS = 3                  # cuadros de cada punta de un clip que no es ciclo y no se miden
ANIMADOR = ("Walk_Loop", "Jog_Fwd_Loop", "Sprint_Loop")
PUNTOS = ("talon", "bola a", "bola b", "punta")
ALTO, QUIETO = 0.018, 0.45          # un punto apoya si está a menos de esto del suelo (m) y se mueve menos que esto (m/s)
SUELO = 15                          # percentil de las alturas del pie, cuadro a cuadro, que se toma como suelo
GRUPOS = ("columna flexion", "columna lado", "columna giro", "cadera flexion", "cadera apertura", "cadera rotacion", "rodilla",
          "tobillo")
MINIMO_NORMAL = 1.0                 # lo normal nunca es menos que esto (× o grados): si no, cualquier cosa parecería enorme
FILAS = 4                           # articulaciones que se muestran por clip, las que más se pasan
PROCESOS, LIBRES = 8, 2             # clips a la vez, como mucho, y núcleos que quedan para lo demás


def pisadas(h, q):
    """Por cuadro, los puntos de los pies que apoyan, y la altura del suelo."""
    lugares = []
    for x in q:
        h.poner(x)
        lugares.append([h.punto(*h.puntos[l][p])[0] for l in LADOS for p in PUNTOS])
    lugares = np.array(lugares)
    firmes = [i for i in range(lugares.shape[1]) if PUNTOS[i % len(PUNTOS)] != "punta"]      # la punta se dobla al despegar
    suelo = np.percentile(lugares[:, firmes, 2].min(1), SUELO)
    rapidez = np.linalg.norm(np.gradient(lugares[:, :, :2], 1 / FPS, axis=0), axis=2)
    apoya = (lugares[:, :, 2] - suelo < ALTO) & (rapidez < QUIETO)
    nombres = [l + " " + p for l in LADOS for p in PUNTOS]
    return [[n for n, si in zip(nombres, fila) if si] for fila in apoya], suelo


def angulos(h, glb, cuerpo, clip):
    """El clip en los ángulos del muñeco, a la medida del goblin y con el tiempo de su largo de pierna."""
    pose = glb.pose(clip)
    n = len(pose["Hips"][1])
    q = h.imitar(pose, cuerpo, np.arange(n))
    error, q = q[:, -1], q[:, :-1]
    q[:, 3:6] = np.unwrap(q[:, 3:6], axis=0)
    talla = suavidad.pierna(h.cuerpo) / suavidad.pierna(cuerpo)
    cadera = pose["Hips"][1] @ A_BLENDER.T * talla
    q[:, :3] = cadera - A_BLENDER @ h.cuerpo.lugar["Hips"]
    if abs(talla - 1.0) > OTRA_TALLA:
        t = np.arange(n) / FPS * np.sqrt(talla)
        q = CubicSpline(t, q, axis=0)(np.arange(int(t[-1] * FPS) + 1) / FPS)
    return q, error


def repetir(q, veces):
    """Un ciclo detrás de otro: cada vuelta sigue desde donde quedó la anterior."""
    gira = q[-1, 3] - q[0, 3]
    c, s = np.cos(gira), np.sin(gira)
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    corre = q[-1, :3] - R @ q[0, :3]
    fuera, tanda = [q[:-1]], q[:-1]
    for _ in range(veces - 1):
        tanda = tanda.copy()
        tanda[:, :3] = tanda[:, :3] @ R.T + corre
        tanda[:, 3] += gira
        fuera.append(tanda)
    return np.concatenate(fuera)


def filtrar(q):
    antes = 2 * q[0] - q[ORILLA:0:-1] if len(q) > ORILLA else np.repeat(q[:1], ORILLA, 0)
    despues = 2 * q[-1] - q[-2:-ORILLA - 2:-1] if len(q) > ORILLA + 1 else np.repeat(q[-1:], ORILLA, 0)
    largo = np.concatenate([antes, q, despues])
    return sosfiltfilt(butter(2, CORTE, fs=FPS, output="sos"), largo, axis=0)[len(antes):len(antes) + len(q)]


def agarres(suelo, apoyan):
    """Lo que pueden empujar los puntos que apoyan: una columna por cada orilla de su cono de roce."""
    B = [suelo.lugar(n)[1].T @ [a * juez.ROCE, c * juez.ROCE, 1.0] for n in apoyan for a, c in ((1, 0), (-1, 0), (0, 1), (0, -1))]
    return np.array(B).T if B else np.zeros((suelo.T.shape[1], 1))


def de_los_pies(B, b, peso, tope, juzga):
    """De la fuerza `b` que hace falta, lo que dan los pies: primero la de la cadera, después aliviar las articulaciones."""
    filas = np.vstack([B[:6] / peso, PESO_ARTICULAR * (B[6:] / tope[:, None])[juzga], PESO_ECONOMIA * np.eye(B.shape[1])])
    pide = np.concatenate([b[:6] / peso, PESO_ARTICULAR * (b[6:] / tope)[juzga], np.zeros(B.shape[1])])
    return B @ nnls(filas, pide, maxiter=VUELTAS_NNLS)[0]


def soltar(h, pisa, q):
    """El muñeco hace `q`: por cuadro, parte del máximo de cada articulación, ayuda en la cadera y grados que se aparta."""
    m = juez.armar(h, False)
    d, T = mj.MjData(m), h.T
    suelo = juez.Suelo(m, d, h)
    curva = CubicSpline(np.arange(len(q)) / FPS, q, bc_type="not-a-knot")
    tope = np.array([juez.FUERZA[x.split()[0]] * juez.ESCALA for x in h.nombres[6:]])
    juzga = np.array([x.startswith(GRUPOS) for x in h.nombres[6:]])
    limite = np.where(juzga, tope, np.inf)
    peso = m.body_mass.sum() * juez.G
    x, v, M = q[0].copy(), curva(0, 1), np.empty((m.nv, m.nv))
    usa, ayuda, aparta = [], [], []
    paso = 1.0 / FPS / PARTES
    for f in range(len(q)):
        pide, empuja = np.zeros(len(tope)), 0.0
        aparta.append(np.degrees(x - q[f]))
        for parte in range(PARTES):
            t = (f + parte / PARTES) / FPS
            d.qpos[:], d.qvel[:] = T @ x, T @ v
            mj.mj_fwdPosition(m, d)
            mj.mj_fwdVelocity(m, d)
            mj.mj_fullM(m, d, M)
            Mr, hr = T.T @ M @ T, T.T @ d.qfrc_bias
            quiere = curva(t, 2) + TIRA * (curva(t) - x) + FRENA * (curva(t, 1) - v)
            b = Mr @ quiere + hr
            pies = de_los_pies(agarres(suelo, pisa[f]), b, peso, tope, juzga)
            fuerza = b - pies
            pide = np.maximum(pide, np.abs(fuerza[6:]) / tope)
            empuja = max(empuja, np.linalg.norm(fuerza[:3]) / peso)
            llena = np.flatnonzero(np.abs(fuerza[6:]) > limite) + 6
            if len(llena):     # la que llegó a su máximo va a donde la lleven; las demás siguen el clip
                otras = np.setdiff1d(np.arange(len(x)), llena)
                da = np.sign(fuerza[llena]) * limite[llena - 6] + (pies - hr)[llena]
                quiere[llena] = np.linalg.solve(Mr[np.ix_(llena, llena)], da - Mr[np.ix_(llena, otras)] @ quiere[otras])
            v = v + paso * quiere
            x = x + paso * v
            pasada = (x < h.minimo - HOLGURA) | (x > h.maximo + HOLGURA)
            v[pasada] = 0.0
            x = np.clip(x, h.minimo - HOLGURA, h.maximo + HOLGURA)
        usa.append(pide)
        ayuda.append(empuja)
    return np.array(usa), np.array(ayuda), np.abs(np.array(aparta))[:, 6:]


def pares():
    return [(g + " " + lado).strip() for g in GRUPOS for lado in (("",) if g.startswith("columna") else LADOS)]


def probar(ruta, clip, animador):
    """El informe de un clip: lo peor de cada medida y en qué cuadro."""
    h = Humano(Glb(mover.GLB))
    glb = Glb(ruta, UAL if animador else None)
    uno, error = angulos(h, glb, Cuerpo(glb), clip)
    ciclo = suavidad.es_ciclo(clip)
    q = repetir(uno, VUELTAS) if ciclo else uno
    largo = len(uno) - 1 if ciclo else len(uno)
    tramo = slice(largo, 2 * largo) if ciclo else slice(PUNTAS_SUELTAS, len(q) - PUNTAS_SUELTAS)
    pisa, suelo = pisadas(h, q)
    q[:, 2] -= suelo
    usa, ayuda, aparta = soltar(h, pisa, filtrar(q))
    desde = largo if ciclo else 0

    def peor(x):
        return round(float(x[tramo].max()), 2), int(x[tramo].argmax()) + tramo.start - desde
    return dict(clip=clip, animador=animador, cuadros=largo, copia=round(float(error.max()), 1), ayuda=peor(ayuda),
                ayuda_media=round(float(ayuda[tramo].mean()), 2),
                fuerza={n: peor(usa[:, h.nombres.index(n) - 6]) for n in pares()},
                aparta={n: peor(aparta[:, h.nombres.index(n) - 6]) for n in pares()})


def sin_lado(articulacion):
    return articulacion.replace(" Left", "").replace(" Right", "")


def normales(informe):
    """Por articulación, sin lado, lo más que piden los clips de un animador."""
    fuera = {}
    for s in informe:
        if s["animador"]:
            for que in ("fuerza", "aparta"):
                for n, (v, _) in s[que].items():
                    clave = que, sin_lado(n)
                    fuera[clave] = max(fuera.get(clave, MINIMO_NORMAL), v)
    return fuera


def contar(s, normal):
    print("\n%s (%d cuadros)   ayuda %.1f pesos c%d, %.2f de media" % (s["clip"], s["cuadros"], *s["ayuda"], s["ayuda_media"]))
    for que, unidad in (("fuerza", "×"), ("aparta", "°")):
        filas = sorted(((v / normal[que, sin_lado(n)], n, v, c) for n, (v, c) in s[que].items()), reverse=True)
        print("   %-7s %s" % (que, ", ".join("%s %.1f%s c%d (%.1f de lo normal)" % (n, v, unidad, c, veces) for veces, n, v, c in filas[:FILAS])))


def pedido():
    """Los argumentos, y los clips a juzgar como (glb, clip, es de un animador): primero los de referencia."""
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("glb", help="el archivo con los clips")
    p.add_argument("patrones", nargs="*", help="nombres de clip con comodines; sin ellos, todos")
    p.add_argument("--json", metavar="SALIDA", help="escribe además el informe completo")
    a = p.parse_args()
    if not os.path.isfile(a.glb):
        p.error("no existe " + a.glb)
    faltan = [os.path.normpath(r) for r in suavidad.REFERENCIAS if not os.path.isfile(r)]
    if faltan:
        p.error("falta la biblioteca de animaciones de referencia, que no está en git (ver referencias/README.md):\n  " + "\n  ".join(faltan))
    suyos = [c for c in Glb(a.glb).clips if any(fnmatch.fnmatchcase(c, x) for x in a.patrones or ["*"])]
    if not suyos:
        p.error("ningún clip de %s coincide con %s" % (a.glb, " ".join(a.patrones) or "*"))
    tareas = [(r, c, True) for r in suavidad.REFERENCIAS for c in Glb(r, UAL).clips if c in ANIMADOR]
    return a, tareas + [(a.glb, c, False) for c in suyos]


def main():
    a, tareas = pedido()
    with ProcessPoolExecutor(min(PROCESOS, max(1, (os.cpu_count() or 2) - LIBRES))) as grupo:
        informe = list(grupo.map(probar, *zip(*tareas)))
    normal = normales(informe)
    for s in informe:
        contar(s, normal)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(informe, fh, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
