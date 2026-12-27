"""El cuerpo que se mueve de lado a lado al encadenar: cada golpe carga el peso hacia un costado y sale en diagonal hacia el otro.

Trabaja sobre una ficha ya escrita y sólo le agrega recorrido lateral a la cadera y a las pisadas; los giros, los brazos y la espada no
cambian. Se pisa hacia el lado del pie que queda delante, así la base se abre y las piernas no se cruzan.

`golpes`: (carga, impacto, x, delante[, coletazo]). `x`: dónde termina la cadera, en metros a la izquierda de la línea de salida.
`coletazo`: cuánto se va antes hacia el lado contrario.
"""
import numpy as np

COLETAZO = .08
ABRE, SIGUE = .20, .60           # el pie de delante pisa más allá de la cadera; el de atrás hace sólo una parte del camino


def _claves(golpes):
    t, x, antes = [0.0], [0.0], 0.0
    for carga, impacto, fin, _, *resto in golpes:
        va = fin - antes
        atras = antes - np.sign(va) * (resto[0] if resto else COLETAZO)
        for tt, xx in ((carga, atras), (impacto - .10, atras + (fin - atras) * .70), (impacto, atras + (fin - atras) * .94), (impacto + .11, fin)):
            assert tt > t[-1], (golpes, tt)
            t.append(tt)
            x.append(xx)
        antes = fin
    return np.array(t), np.array(x)


def _suave(t, x, en):
    i = int(np.clip(np.searchsorted(t, en) - 1, 0, len(t) - 2))
    u = float(np.clip((en - t[i]) / (t[i + 1] - t[i]), 0, 1))
    return x[i] + (x[i + 1] - x[i]) * u * u * (3 - 2 * u)


def vaiven(ficha, golpes):
    t, x = _claves(golpes)
    f = dict(ficha)
    f["cuerpo"] = [dict(c, cadera=(c["cadera"][0] + _suave(t, x, c["t"]), *c["cadera"][1:])) for c in ficha["cuerpo"]]
    pasos = []
    for paso in ficha["pasos"]:
        lado, llega, lugar = paso[0], paso[2], paso[3]
        antes = corre = 0.0
        for carga, impacto, fin, delante, *_ in golpes:
            if llega > carga:
                # lo que llega mucho después del golpe es la vuelta a la guardia
                corre = fin if llega > impacto + .3 else fin + (fin - antes) * ABRE if lado == delante else antes + (fin - antes) * SIGUE
                antes = fin
        pasos.append((lado, paso[1], llega, (lugar[0] + corre, lugar[1]), *paso[4:]))
    f["pasos"] = pasos
    return f


def pisada(ficha, lado, t):
    """Dónde está apoyado el pie `lado` cuando ya aterrizó lo que empezó antes de `t`."""
    lugar = ficha["pies"][lado][0]
    for paso in ficha["pasos"]:
        if paso[0] == lado and paso[2] <= t + .02:
            lugar = paso[3]
    return lugar
