"""Pruebas de lo que se ve y se toca, con mouse y teclado simulados. No guarda nada. Se corre en una pantalla virtual, y sirve también con `generador/work/goblin_trote.blend`:

    xvfb-run -a -s "-screen 0 1600x1000x24" env -u WAYLAND_DISPLAY blender personajes/humano/humano_longsword.blend --enable-event-simulate --python corrector/cargar.py --python corrector/probar_interfaz.py -- [carpeta para las capturas]
"""
import os
import sys
import traceback

import bpy

from corregir_animaciones.interfaz import cuerpo, selector
from corregir_animaciones.interfaz.estado import elegidas, en_curso, mia
from corregir_animaciones.motor import camara_lenta as C
from corregir_animaciones.motor import manijas as M
from corregir_animaciones.motor import poses as P

CAPTURAS = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else None
malas = []


def que(bien, texto):
    print(("  bien  " if bien else "  FALLA ") + texto, flush=True)
    if not bien:
        malas.append(texto)


def vista():
    ventana = bpy.context.window_manager.windows[0]
    area = next(a for a in ventana.screen.areas if a.type == "VIEW_3D")
    return ventana, area, next(r for r in area.regions if r.type == "WINDOW")


def lugar_de(manija):
    """Un punto de la ventana que cae en esa parte del dibujo."""
    ventana, area, region = vista()
    with bpy.context.temp_override(window=ventana, area=area, region=region):
        marco = selector.Marco(bpy.context)
    forma = max(cuerpo.PARTES[manija], key=len)
    x, y = (sum(p[i] for p in forma) / len(forma) for i in (0, 1))
    return round(region.x + marco.origen.x + x * marco.escala), round(region.y + marco.origen.y + y * marco.escala)


def raton(x, y, clic=False, **con):
    ventana = vista()[0]
    ventana.event_simulate(type="MOUSEMOVE", value="NOTHING", x=x, y=y)
    if clic:
        for valor in ("PRESS", "RELEASE"):
            ventana.event_simulate(type="LEFTMOUSE", value=valor, x=x, y=y, **con)


def tecla(cual, **con):
    ventana = vista()[0]
    x, y = lugar_de("pecho")
    for valor in ("PRESS", "RELEASE"):
        ventana.event_simulate(type=cual, value=valor, x=x, y=y, **con)


def captura(nombre):
    if CAPTURAS:
        bpy.ops.screen.screenshot(filepath=os.path.join(CAPTURAS, nombre + ".png"))


def pasos():
    ob = M.rig()
    if not mia(en_curso()[1]):
        P.mostrar(ob, next(a for a in bpy.data.actions if mia(a)))
    yield
    for manija in [m for m in cuerpo.PARTES if m in M.VISIBLES]:
        raton(*lugar_de(manija))
        yield
        raton(*lugar_de(manija), clic=True)
        yield
        que(elegidas(ob) == [manija], f"un clic en el dibujo elige {M.VISIBLES[manija][2]}: {elegidas(ob)}")
    raton(*lugar_de("pecho"), clic=True)
    yield
    raton(*lugar_de("cadera"), clic=True, shift=True)
    yield
    que(set(elegidas(ob)) == {"pecho", "cadera"}, f"Mayús + clic agrega otra: {elegidas(ob)}")
    captura("dos")
    raton(*lugar_de("pecho"), clic=True, shift=True)
    yield
    que(elegidas(ob) == ["cadera"], "Mayús + clic otra vez la suelta")
    x, y = lugar_de("cadera")
    abajo = lugar_de("pie-izq")[1]
    raton(x, abajo, clic=True)
    yield
    que(elegidas(ob) == ["cadera"], f"un clic en el fondo del dibujo no suelta lo elegido: {elegidas(ob)}")
    raton(*lugar_de("espada-filo" if M.con_arma() else "codo-der"))
    yield
    captura("encima")
    antes = ob.pose.bones["cadera"].location.copy()
    tecla("RIGHT_ARROW", alt=True)
    yield
    que((ob.pose.bones["cadera"].location - antes).length > .005, "Alt + flecha mueve lo elegido con el puntero sobre el dibujo")
    tecla("FIVE", alt=True, shift=True)
    yield
    que(elegidas(ob) == ["cuello"], "Alt + Mayús + 5 elige el cuello")
    escena, accion = bpy.context.scene, en_curso()[1]
    escena.golpes.pose = 3
    que(escena.frame_current == accion.golpe_poses[3].cuadro and escena.golpes.pose == 3, "elegir en la lista lleva a la pose")
    tecla("V", alt=True)
    yield
    yield
    que(C.andando(), "Alt + V empieza la cámara lenta")
    raton(*lugar_de("cabeza"), clic=True)
    yield
    que(not C.andando() and elegidas(ob) == ["cabeza"], "un clic en el dibujo para la cámara lenta y elige")
    escena.golpes.tamano = 420
    yield
    raton(*lugar_de("pie-izq"), clic=True)
    yield
    que(elegidas(ob) == ["pie-izq"], "con otro tamaño también")
    captura("grande")
    if not M.con_arma():
        return
    escena.golpes.fase = "STRIKE"
    yield
    captura("strike")
    tecla("V", alt=True)
    yield
    yield
    desde, hasta = P.fases(accion)["STRIKE"]
    que(C.andando() and desde <= escena.frame_current <= hasta, "la cámara lenta repite sólo la acción elegida")
    C.parar()
    escena.golpes.fase = "GOLPE"
    escena.golpes.tamano = 300
    P.mostrar(ob, bpy.data.actions[accion["origen"]])
    yield
    captura("original")


def andar(guion):
    try:
        next(guion)
        return .12
    except StopIteration:
        pass
    except Exception:
        traceback.print_exc()
        malas.append("se cayó")
    print("todo bien" if not malas else f"{len(malas)} mal", flush=True)
    os._exit(1 if malas else 0)


bpy.app.timers.register(lambda guion=pasos(): andar(guion), first_interval=2)
