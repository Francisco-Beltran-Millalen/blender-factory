"""Los nombres de los clips de espada a dos manos: una sola gramática para el taller, el laboratorio y el juego.

Estándar:

    <arma>-<acción>[-<dirección>][-<parte>][-loop]

- arma: `2h` (la librería de animación en Godot); `1h` (espada de una mano con escudo) y `bow` (arco), 20-dic.
- acción: `swing` (tajo, con dirección `left`, `right` o `up`), `thrust` (estocada, sin dirección), `block` (con el
  lado que se defiende), y las posturas del taller (`guard`, `stance`, `feet`).
- fases: una sola lista para ataques y bloqueos, las de Bannerlord con `windup` en vez de `ready` (se entiende mejor
  como el inicio del golpe). Un ataque o un bloqueo es UN clip (`2h-swing-right`, `2h-block-left`) con un marcador
  por fase en el cuadro donde empieza (`windup`, `release`, `recover`; el bloqueo no tiene `release`). La espera es
  su propio clip en ciclo, `<acción>-hold-loop`, porque dura lo que el jugador quiera (20-dic: menos clips, y el
  visor, el laboratorio y el juego leen las mismas fases de un solo lugar).
- `<ataque>-chain-<dirección>`: del fin del `release` del ataque a la carga del siguiente.
- `<ataque>-bounce`: el rebote cuando el golpe choca con un bloqueo.
- `-loop` al final: Godot lo importa como ciclo.

Ninguna otra parte del generador arma nombres de clip a mano.
"""
ARMA = "2h"
UNA_MANO = "1h"
ARCO = "bow"
MARCAS = ("windup", "release", "recover")
ESPERA = "hold"
ATAQUES = {"left": "swing-left", "right": "swing-right", "up": "swing-up", "thrust": "thrust"}
TIRO = "shoot"
ESCUDO = "shield"


def nombre_clip(*partes, ciclo=False, arma=ARMA):
    return "-".join((arma,) + partes) + ("-loop" if ciclo else "")


def nombre_ataque(direccion, arma=ARMA):
    return nombre_clip(ATAQUES[direccion], arma=arma)


def nombre_espera(clip):
    return clip + "-" + ESPERA + "-loop"


def nombre_bloqueo(lado):
    return nombre_clip("block", lado)


def nombre_cadena(desde, hacia):
    return nombre_clip(ATAQUES[desde], "chain", hacia)


def nombre_rebote(direccion):
    return nombre_clip(ATAQUES[direccion], "bounce")
