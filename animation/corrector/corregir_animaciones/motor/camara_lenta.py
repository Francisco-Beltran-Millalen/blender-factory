"""Reproducir en cámara lenta con pasos de cuadro intermedios: a 10 % se ve continuo, no a saltos. Sirve para cualquier clip, corregido u original."""
import time

import bpy

from . import curvas as K
from . import manijas as M
from . import poses as P

PAUSA = .5                 # segundos quieto antes de repetir
REFRESCO = 1 / 60
_marcha = {}               # vacío = parado


def andando():
    return bool(_marcha)


def tramo(accion, cuadro, cerca):
    """Los cuadros que se repiten: la fase elegida, o de la pose anterior a la siguiente."""
    inicio, fin = P.fases(accion).get(bpy.context.scene.golpes.fase, (0, K.largo(accion)))
    if not cerca or not len(accion.golpe_poses):
        return inicio, fin
    poses = sorted(p.cuadro for p in accion.golpe_poses)
    antes, despues = [c for c in poses if c < cuadro], [c for c in poses if c > cuadro]
    return max(antes[-1] if antes else 0, inicio), min(despues[0] if despues else fin, fin)


def empezar(ob, accion):
    escena = bpy.context.scene
    desde, hasta = tramo(accion, escena.frame_current, escena.golpes.cerca)
    capa = ob.data.collections["Manijas"]
    _marcha.update(accion=accion.name, desde=desde, hasta=hasta, ahora=float(desde if escena.golpes.cerca else desde + (escena.frame_current - desde) % (hasta - desde)),
                   quieto=0.0, reloj=time.perf_counter(), vuelve=escena.frame_current, manijas=capa.is_visible)
    if escena.golpes.esconde:
        capa.is_visible = False
    bpy.app.timers.register(latido, first_interval=REFRESCO)


def parar(vuelve=False):
    """Se queda en el cuadro entero más cercano, o vuelve al de partida."""
    if not _marcha:
        return
    ob, escena = M.rig(), bpy.context.scene
    if ob:
        accion = ob.animation_data.action if ob.animation_data else None
        otra = accion is not None and accion.name != _marcha["accion"]       # se cambió de clip andando: manda el nuevo, no lo que había antes
        ob.data.collections["Manijas"].is_visible = len(accion.golpe_poses) > 0 if otra else _marcha["manijas"]
    escena.frame_set(_marcha["vuelve"] if vuelve else min(round(_marcha["ahora"]), _marcha["hasta"]))
    _marcha.clear()
    redibujar()


def avanzar(segundos):
    """El cuadro que toca después de `segundos` de reloj."""
    m = _marcha
    if m["ahora"] >= m["hasta"]:
        m["quieto"] += segundos
        if m["quieto"] >= PAUSA:
            m["ahora"], m["quieto"] = float(m["desde"]), 0.0
    else:
        m["ahora"] = min(m["ahora"] + segundos * M.FPS * int(bpy.context.scene.golpes.rapidez) / 100, m["hasta"])
    return m["ahora"]


def latido():
    if not _marcha:
        return None
    ob = M.rig()
    accion = ob.animation_data.action if ob and ob.animation_data else None
    ocupado = any(o.bl_idname.startswith("TRANSFORM_") for v in bpy.context.window_manager.windows for o in v.modal_operators)
    if accion is None or accion.name != _marcha["accion"] or ocupado:       # se cambió de clip o se está moviendo una manija
        parar()
        return None
    reloj = time.perf_counter()
    cuadro = avanzar(min(reloj - _marcha["reloj"], .1))
    _marcha["reloj"] = reloj
    bpy.context.scene.frame_set(int(cuadro), subframe=cuadro % 1)
    return REFRESCO


def redibujar():
    for ventana in bpy.context.window_manager.windows:
        for area in ventana.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()
