"""El teclado. Se puede cambiar en Preferencias > Mapa de teclas, buscando «golpes»."""
import bpy

NUMEROS = ("ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE", "ZERO")
CON_ALT = ("cadera", "pecho", "espada", "cabeza", "muneca-izq", "palma-der", "codo-izq", "codo-der", "pie-izq", "pie-der")
CON_ALT_MAYUS = ("espada-punta", "espada-puno", "espada-filo", "mano-der", "cuello", "hombro-izq", "hombro-der", "rodilla-izq", "rodilla-der")
FLECHAS = (("LEFT_ARROW", "X", -1), ("RIGHT_ARROW", "X", 1), ("UP_ARROW", "Y", 1), ("DOWN_ARROW", "Y", -1), ("PAGE_UP", "Z", 1), ("PAGE_DOWN", "Z", -1))
_teclas = []


def de(manija):
    """El atajo de una parte del cuerpo, como se lee."""
    con_mayus = manija in CON_ALT_MAYUS
    numero = (CON_ALT_MAYUS if con_mayus else CON_ALT).index(manija) + 1
    return f"Alt {'Mayús ' if con_mayus else ''}{numero % 10}"


def tecla(mapa, boton, cual, valores=None, **con):
    k = mapa.keymap_items.new(boton, cual, "PRESS", **con)
    for nombre, valor in (valores or {}).items():
        setattr(k.properties, nombre, valor)
    _teclas.append((mapa, k))


def registrar():
    config = bpy.context.window_manager.keyconfigs.addon
    if config is None:                # sin ventana no hay teclado
        return
    mapa = config.keymaps.new(name="Pose", space_type="EMPTY")
    for cual, eje, signo in FLECHAS:
        for gira in (False, True):
            for fino in (False, True):
                tecla(mapa, "golpes.empujar", cual, dict(eje=eje, signo=signo, gira=gira, fino=fino), alt=not gira, ctrl=gira, shift=fino, repeat=True)
    tecla(mapa, "golpes.reproducir", "V", alt=True)
    tecla(mapa, "golpes.volver", "M", alt=True)
    for manijas, mayus in ((CON_ALT, False), (CON_ALT_MAYUS, True)):
        for cual, manija in zip(NUMEROS, manijas):
            tecla(mapa, "golpes.tomar", cual, dict(manija=manija), alt=True, shift=mayus)


def quitar():
    for mapa, k in _teclas:
        mapa.keymap_items.remove(k)
    _teclas.clear()
