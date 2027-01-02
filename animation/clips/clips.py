#!/usr/bin/env python3
"""La puerta única a las animaciones: buscar, corregir, retirar, revisar y enviar a un juego. Reglas: `clips/LEEME.md`.

    clips/clips.py buscar [texto o patrón] [--cuerpo c] [--set s] [--grupo g] [--a-mano] [--estado e]
    clips/clips.py ver <cuerpo> <clip>
    clips/clips.py estado <cuerpo> [<clip>] [<estado>] [--archivo x.glb]    muestra o cambia: rechazada, tentativa, aprobada
    clips/clips.py arboles [cuerpo]                    qué le falta a cada cuerpo para cada árbol
    clips/clips.py revisar [cuerpo ...]                sale con error si algo no cumple el estándar
    clips/clips.py aprobar <borrador.npz> [--nuevo]    una corrección a mano pasa a ser el clip; con --nuevo entra uno que no existía
    clips/clips.py restaurar <cuerpo> <clip>           vuelve al clip generado; si entró con --nuevo, lo saca
    clips/clips.py retirar <cuerpo> <clip> <motivo>    lo saca, y no vuelve aunque el generador lo escriba
    clips/clips.py aplicar [cuerpo ...]                repone lo corregido y lo retirado después de generar
    clips/clips.py publicar <cuerpo> <fuente> <glb> [--si]    entrada de un generador; sin --si no pisa clips que ya están
    clips/clips.py separar <cuerpo>                    cada clip aprobado en su propio .glb, por categoría, en `aprobados/`
    clips/clips.py enviar <envío> [--si]               a un juego (`envios.toml`); sin --si sólo cuenta qué cambiaría
"""
import argparse
import contextlib
import fnmatch
import glob
import importlib.util
import json
import os
import re
import sys
import tomllib

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from archivo_glb import FPS, Archivo  # noqa: E402

TALLER = os.path.dirname(AQUI)
PERSONAJES = os.environ.get("PERSONAJES", os.path.join(TALLER, "personajes"))      # otra carpeta, para las pruebas
DIRECCIONES = ("forward", "forward-left", "left", "back-left", "back", "back-right", "right", "forward-right")
NO_CIERRA, FUERA_DE_FASE = 1.0, .1           # grados; parte del ciclo
ESTADOS = RECHAZADA, TENTATIVA, APROBADA = "rechazada", "tentativa", "aprobada"
SIN_ANOTAR = "*"          # en la tabla de un archivo: el estado de lo que no se nombra. Quien la lleva está completa
ATAQUES = {"attack", "attack-light", "attack-heavy", "attack-thrust", "attack-finisher", "attack-area", "attack-dash", "attack-counter", "attack-air"}


def toml(nombre):
    with open(os.path.join(AQUI, nombre), "rb") as fh:
        return tomllib.load(fh)


def leer_json(ruta, falta=None):
    if not os.path.exists(ruta):
        return falta
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)


def escribir_json(ruta, datos, **como):
    texto = json.dumps(datos, ensure_ascii=False, **como)
    with open(ruta + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(texto + ("\n" if como.get("indent") else ""))
    os.replace(ruta + ".tmp", ruta)


def corto(clip):
    """Como queda en Godot, que le quita `-loop` al importarlo. Las marcas usan este nombre."""
    return clip.removesuffix("-loop")


def set_de(clip, estandar):
    pre = clip.split("-")[0]
    return pre if pre in estandar["set"] and pre != "cuerpo" else "cuerpo"


# --- Los clips de un cuerpo ---

class Fuente:
    """Un glb de `export/` con sus marcas."""

    def __init__(self, ruta):
        self.ruta, self.nombre, self.glb = ruta, os.path.basename(ruta)[:-4], Archivo(ruta)
        self.ruta_marcas = ruta[:-4] + "_markers.json"
        tabla = leer_json(self.ruta_marcas)
        self.con_marcas = tabla is not None
        self.marcas = (tabla or {"clips": {}})["clips"]
        self.marcas_cambiadas = False

    @property
    def archivo(self):
        return self.nombre + ".glb"

    def poner_marcas(self, clip, marcas):
        if self.marcas.get(corto(clip)) != marcas:
            self.marcas_cambiadas = True
            if marcas is None:
                self.marcas.pop(corto(clip), None)
            else:
                self.marcas[corto(clip)] = marcas

    def guardar(self):
        cambio = self.glb.guardar()
        if self.marcas_cambiadas:
            escribir_json(self.ruta_marcas, {"fps": FPS, "clips": self.marcas}, separators=(",", ":"))
        return cambio or self.marcas_cambiadas


class Cuerpo:
    def __init__(self, nombre):
        self.nombre, self.carpeta = nombre, os.path.join(PERSONAJES, nombre)
        self.fuentes = [Fuente(r) for r in sorted(glob.glob(os.path.join(self.carpeta, "export", "*.glb")))]
        if not self.fuentes:
            sys.exit(f"{nombre}: no hay clips en {self.carpeta}/export")
        self.ruta_retirados = os.path.join(self.carpeta, "a_mano", "retirados.json")
        self.retirados = leer_json(self.ruta_retirados, {})
        self.ruta_estados = ruta_estados(nombre)
        self.estados = leer_json(self.ruta_estados, {})

    def estado(self, f, clip):
        tabla = self.estados.get(f.archivo, {})
        return tabla.get(clip, tabla.get(SIN_ANOTAR, TENTATIVA))

    def vivo(self, f, clip):
        return self.estado(f, clip) != RECHAZADA

    def anotar(self, f, clip, estado):
        self.estados.setdefault(f.archivo, {})[clip] = estado

    def guardar_estados(self):
        escribir_json(self.ruta_estados, self.estados, indent=1)

    def donde(self, clip, archivo=None):
        """El que tiene el clip. Si son varios: el pedido y, si no, el que está vivo."""
        tienen = [f for f in self.fuentes if clip in f.glb.clips()]
        return min(tienen, key=lambda f: (f.archivo != archivo, not self.vivo(f, clip)), default=None)

    def exigir(self, clip):
        f = self.donde(clip)
        if f is None:
            parecidos = [c for x in self.fuentes for c in x.glb.clips() if clip in c][:6]
            sys.exit(f"{self.nombre} no tiene {clip}" + (f". ¿Alguno de éstos? {', '.join(parecidos)}" if parecidos else ""))
        return f

    def todos(self):
        return [(f, c) for f in self.fuentes for c in f.glb.clips()]

    def ruta_mano(self, clip, original=False):
        return os.path.join(self.carpeta, "a_mano", *(["original"] if original else []), clip + ".npz")

    def a_mano(self):
        return sorted(os.path.basename(r)[:-4] for r in glob.glob(os.path.join(self.carpeta, "a_mano", "*.npz")))


def ruta_estados(cuerpo):
    return os.path.join(PERSONAJES, cuerpo, "export", cuerpo + "_states.json")


def cuerpos():
    return sorted(os.path.basename(os.path.dirname(os.path.dirname(r))) for r in {os.path.dirname(x) + "/" for x in glob.glob(os.path.join(PERSONAJES, "*", "export", "*.glb"))})


_categorias = {}


def categorias(cuerpo):
    """`generador/categorias.py` lee el cuerpo del ambiente al cargarse: uno por cuerpo."""
    if cuerpo not in _categorias:
        antes = os.environ.get("CUERPO")
        os.environ["CUERPO"] = cuerpo
        spec = importlib.util.spec_from_file_location("categorias_" + cuerpo, os.path.join(TALLER, "generador", "categorias.py"))
        m = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(m)
        finally:
            os.environ.pop("CUERPO") if antes is None else os.environ.update(CUERPO=antes)
        _categorias[cuerpo] = m
    return _categorias[cuerpo]


def clasificar(cuerpo, clip):
    """(categoría, grupo, descripción). Un clip llevado desde el goblin se ordena como el del goblin."""
    try:
        return categorias(cuerpo).clasificar(clip)
    except LookupError:
        return categorias("goblin").clasificar(clip)


# --- Correcciones a mano ---

def leer_npz(ruta):
    with np.load(ruta) as z:
        return json.loads(str(z["datos"])), {k: z[k] for k in z.files if k != "datos"}


def escribir_npz(ruta, datos, pistas):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    np.savez_compressed(ruta, datos=json.dumps(datos, ensure_ascii=False), **pistas)


def aplicar(c, guardar=True):
    """Repone sobre `export/` lo corregido y lo retirado. Repetirlo no cambia nada."""
    hecho = []
    for clip in c.a_mano():
        datos, pistas = leer_npz(c.ruta_mano(clip))
        f = c.donde(clip, datos["fuente"] + ".glb") or next((f for f in c.fuentes if f.nombre == datos["fuente"]), None)
        if f is None:
            sys.exit(f"{clip}: no existe {datos['fuente']}.glb en {c.nombre}")
        if clip in f.glb.clips():
            if f.glb.notas(clip).get("a_mano") == datos["sello"]:
                f.poner_marcas(clip, datos["marcas"])
                continue
            if not f.glb.notas(clip):          # viene del generador: es a lo que se vuelve con `restaurar`
                escribir_npz(c.ruta_mano(clip, True), {"clip": clip, "fuente": f.nombre, "marcas": f.marcas.get(corto(clip))}, f.glb.leer(clip))
        f.glb.poner(clip, pistas, {"a_mano": datos["sello"]})
        f.poner_marcas(clip, datos["marcas"])
        hecho.append("corregido " + clip)
    for clip in c.retirados:
        f = c.donde(clip)
        if f:
            escribir_npz(c.ruta_mano(clip, True), {"clip": clip, "fuente": f.nombre, "marcas": f.marcas.get(corto(clip))}, f.glb.leer(clip))
            f.glb.quitar(clip)
            f.poner_marcas(clip, None)
            hecho.append("retirado " + clip)
    if guardar:
        for f in c.fuentes:
            f.guardar()
    return hecho


def exigir_sano(c):
    """Antes de escribir: lo que se va a guardar tiene que cumplir el estándar."""
    errores, _ = revisar(c)
    if errores:
        sys.exit("No se guardó nada. " + c.nombre + ":\n  " + "\n  ".join(errores))


def cortar_de_nuevo(c, nuevo=None):
    """Lo que hay en `clips/oficial/` sigue a su clip: los golpes, en tres piezas; las guardias, enteras. `nuevo`: uno que todavía no está."""
    import piezas
    f = c.donde(nuevo) if nuevo and c.nombre == piezas.FUENTE else None
    va = f and piezas.se_guarda(c, nuevo, f)
    hechas = piezas.guardar(c, nuevo) if va else []
    hechas += piezas.al_dia(c)
    if hechas:
        print("Piezas:", ", ".join(hechas))


def separar_de_nuevo(c):
    """`aprobados/`, si ese cuerpo la tiene, sigue a los clips y a sus estados."""
    import sueltos
    if os.path.isdir(sueltos.carpeta(c)):
        decir_separados(*sueltos.separar(c))


def decir_separados(escritos, sacados):
    if escritos or sacados:
        print(f"aprobados/: {len(escritos)} escritos, {len(sacados)} sacados")


def cmd_separar(a):
    import sueltos
    c = Cuerpo(a.cuerpo)
    decir_separados(*sueltos.separar(c))
    print(f"{c.nombre}: {len(sueltos.hay(c))} clips en {os.path.relpath(sueltos.carpeta(c), TALLER)}")


def fuente_para(c, clip):
    """El `.glb` donde va un clip nuevo: el que ya tiene los de su set."""
    estandar = toml("estandar.toml")
    cuantos = {f.nombre: sum(set_de(x, estandar) == set_de(clip, estandar) for x in f.glb.clips()) for f in c.fuentes}
    f = max(c.fuentes, key=lambda f: cuantos[f.nombre])
    if not cuantos[f.nombre]:
        sys.exit(f"{c.nombre} no tiene clips del set de {clip}")
    return f


def cmd_aprobar(a):
    datos, pistas = leer_npz(a.borrador)
    c, clip = Cuerpo(datos["cuerpo"]), datos["origen"]
    if a.nuevo and c.donde(clip) and not os.path.exists(c.ruta_mano(clip)):
        sys.exit(f"{clip} ya existe: apruébalo sin --nuevo")
    f = c.donde(clip) or fuente_para(c, clip) if a.nuevo else c.exigir(clip)
    faltan = set(f.glb.leer(clip if clip in f.glb.clips() else f.glb.clips()[0])) - set(pistas)
    if faltan:
        sys.exit(f"El borrador no trae {len(faltan)} pistas de {clip}: {sorted(faltan)[:4]}")
    import hashlib
    sello = hashlib.sha256(b"".join(k.encode() + np.asarray(v, np.float32).tobytes() for k, v in sorted(pistas.items())) + json.dumps(datos["marcas"], sort_keys=True).encode()).hexdigest()[:12]
    nuevos = {"clip": clip, "fuente": f.nombre, "borrador": datos["clip"], "marcas": datos["marcas"], "sello": sello}
    ruta = c.ruta_mano(clip)
    antes = open(ruta, "rb").read() if os.path.exists(ruta) else None
    escribir_npz(ruta, nuevos, pistas)
    try:
        aplicar(c, guardar=False)
        exigir_sano(c)
    except BaseException:
        os.remove(ruta) if antes is None else open(ruta, "wb").write(antes)
        raise
    for x in c.fuentes:
        x.guardar()
    c.anotar(c.donde(clip, nuevos["fuente"] + ".glb"), clip, APROBADA)
    c.guardar_estados()
    print(f"{clip} ({c.nombre}): ahora es {datos['clip']}, {APROBADA}. Volver atrás: clips/clips.py restaurar {c.nombre} {clip}")
    cortar_de_nuevo(c, clip)
    separar_de_nuevo(c)


def sacar_nuevo(c, clip):
    """Entró con `aprobar --nuevo`: no hay un clip generado al que volver."""
    import piezas
    usan = [x["nombre"] for x in toml("arboles.toml")["arbol"] if c.nombre in x["cuerpos"] and clip in pedidos(x)]
    if usan:
        sys.exit(f"Lo usa el árbol {', '.join(usan)}: sácalo antes de clips/arboles.toml")
    f = c.exigir(clip)
    f.glb.quitar(clip)
    f.poner_marcas(clip, None)
    f.guardar()
    os.remove(c.ruta_mano(clip))
    if c.estados.get(f.archivo, {}).pop(clip, None):
        c.guardar_estados()
    if c.nombre == piezas.FUENTE:
        piezas.quitar(clip)
    print(f"{clip} ({c.nombre}): fuera; no había uno generado")
    separar_de_nuevo(c)


def cmd_restaurar(a):
    c = Cuerpo(a.cuerpo)
    original = c.ruta_mano(a.clip, True)
    if not os.path.exists(original):
        if not os.path.exists(c.ruta_mano(a.clip)):
            sys.exit(f"{a.clip} no está corregido ni retirado en {a.cuerpo}")
        return sacar_nuevo(c, a.clip)
    datos, pistas = leer_npz(original)
    f = next(f for f in c.fuentes if f.nombre == datos["fuente"])
    f.glb.poner(a.clip, pistas)
    f.poner_marcas(a.clip, datos["marcas"])
    c.retirados.pop(a.clip, None)
    f.guardar()
    if c.estado(f, a.clip) == APROBADA:
        c.anotar(f, a.clip, TENTATIVA)
        c.guardar_estados()
    if os.path.exists(c.ruta_retirados):
        escribir_json(c.ruta_retirados, c.retirados, indent=1)
    for ruta in (c.ruta_mano(a.clip), original):
        if os.path.exists(ruta):
            os.remove(ruta)
    print(f"{a.clip} ({c.nombre}): otra vez el generado")
    cortar_de_nuevo(c)
    separar_de_nuevo(c)


def cmd_retirar(a):
    c = Cuerpo(a.cuerpo)
    c.exigir(a.clip)
    if os.path.exists(c.ruta_mano(a.clip)):
        sys.exit(f"{a.clip} tiene una corrección a mano. Antes: clips/clips.py restaurar {a.cuerpo} {a.clip}")
    usan = [x["nombre"] for x in toml("arboles.toml")["arbol"] if c.nombre in x["cuerpos"] and a.clip in pedidos(x)]
    if usan:
        sys.exit(f"Lo usa el árbol {', '.join(usan)}: sácalo antes de clips/arboles.toml")
    c.retirados[a.clip] = a.motivo
    os.makedirs(os.path.dirname(c.ruta_retirados), exist_ok=True)
    aplicar(c, guardar=False)
    exigir_sano(c)
    escribir_json(c.ruta_retirados, c.retirados, indent=1)
    for f in c.fuentes:
        f.guardar()
    separar_de_nuevo(c)
    print(f"{a.clip} ({c.nombre}): retirado. Volver atrás: clips/clips.py restaurar {c.nombre} {a.clip}")


def cmd_aplicar(a):
    for nombre in a.cuerpos or cuerpos():
        c = Cuerpo(nombre)
        print(nombre + ":", ", ".join(aplicar(c)) or "al día")
        cortar_de_nuevo(c)
        separar_de_nuevo(c)


def anotar_publicado(c, f, cambian):
    """Lo nuevo de un generador entra como tentativa; una aprobación era del clip anterior. Un rechazo se queda."""
    tabla = c.estados.get(f.archivo, {})
    nuevos = [x for x in f.glb.clips() if SIN_ANOTAR in tabla and x not in tabla]
    nuevos += [x for x in cambian if x in f.glb.clips() and tabla.get(x) == APROBADA]
    for clip in nuevos:
        c.anotar(f, clip, TENTATIVA)
    return nuevos


def cmd_publicar(a):
    """Lo que escribe un generador entra aquí, con el prefijo de su set, y sale con las correcciones puestas."""
    destino = os.path.join(PERSONAJES, a.cuerpo, "export", a.fuente + ".glb")
    prefijo = a.prefijo + "-" if a.prefijo else ""
    g = Archivo(a.glb)
    g.renombrar(lambda n: prefijo + n)
    marcas = leer_json(a.glb[:-4] + "_markers.json", {"clips": {}})["clips"]
    paso = os.path.join(PERSONAJES, a.cuerpo, "export", ".paso-" + a.fuente + ".glb")       # `glob` no mira los que empiezan con punto
    try:
        g.guardar(paso)
        c = Cuerpo(a.cuerpo)
        c.fuentes = [f for f in c.fuentes if f.nombre != a.fuente]
        nueva = Fuente(paso)
        nueva.nombre, nueva.con_marcas, nueva.marcas = a.fuente, True, {prefijo + k: v for k, v in marcas.items()}
        c.fuentes.append(nueva)
        aplicar(c, guardar=False)
        vieja = Archivo(destino) if os.path.exists(destino) else None
        cambian = [n for n in vieja.clips() if n not in nueva.glb.clips() or not iguales(vieja.leer(n), nueva.glb.leer(n))] if vieja else []
        anotados = anotar_publicado(c, nueva, cambian)
        exigir_sano(c)
        if vieja:
            if cambian and not a.si:
                sys.exit(f"No se guardó nada: cambiaría {len(cambian)} de los {len(vieja.clips())} clips de {a.fuente}: {', '.join(cambian[:6])}{'…' if len(cambian) > 6 else ''}\nSi es lo que quieres, repite con --si")
        nueva.glb.guardar(paso)
        os.replace(paso, destino)
        escribir_json(destino[:-4] + "_markers.json", {"fps": FPS, "clips": nueva.marcas}, separators=(",", ":"))
        if anotados:
            c.guardar_estados()
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.remove(paso)
    print(f"{a.fuente}: {len(nueva.glb.clips())} clips en {os.path.relpath(destino, TALLER)}")
    c = Cuerpo(a.cuerpo)
    cortar_de_nuevo(c)
    separar_de_nuevo(c)


# --- Buscar ---

def ficha(c, f, clip):
    try:
        categoria, grupo, texto = clasificar(c.nombre, clip)
    except LookupError:
        categoria, grupo, texto = "?", "?", ""
    return dict(clip=clip, cuerpo=c.nombre, categoria=categoria, grupo=grupo, texto=texto, segundos=(f.glb.cuadros(clip) - 1) / FPS,
                estado=c.estado(f, clip), origen="a mano" if f.glb.notas(clip).get("a_mano") else "generado", fuente=f.nombre,
                marcas=f.marcas.get(corto(clip), {}))


def cmd_buscar(a):
    estandar, filas = toml("estandar.toml"), []
    for nombre in [a.cuerpo] if a.cuerpo else cuerpos():
        c = Cuerpo(nombre)
        for f, clip in c.todos():
            if a.texto and not (fnmatch.fnmatchcase(corto(clip), a.texto) or fnmatch.fnmatchcase(clip, a.texto) if "*" in a.texto else all(t in clip for t in a.texto.split())):
                continue
            x = ficha(c, f, clip)
            if (a.set and set_de(clip, estandar) != a.set) or (a.grupo and a.grupo not in x["grupo"]) or (a.a_mano and x["origen"] != "a mano") or (a.estado and x["estado"] != a.estado):
                continue
            filas.append(x)
    for x in sorted(filas, key=lambda x: (x["clip"], x["cuerpo"])):
        print(f"{x['clip']:44} {x['cuerpo']:8} {x['categoria'] + '/' + x['grupo']:32} {x['segundos']:5.2f} s  {x['estado']:10} {x['origen']:9} {x['fuente']}")
    print(f"{len(filas)} clips")


def cmd_ver(a):
    c = Cuerpo(a.cuerpo)
    elegido = c.exigir(a.clip)
    arboles = [t["nombre"] for t in toml("arboles.toml")["arbol"] if a.clip in pedidos(t)]
    otros = ", ".join(n for n in cuerpos() if n != c.nombre and Cuerpo(n).donde(a.clip)) or "ningún otro cuerpo"
    for f in [elegido, *(f for f in c.fuentes if f is not elegido and a.clip in f.glb.clips())]:
        for k, v in (*ficha(c, f, a.clip).items(), ("arboles", ", ".join(arboles) or "ninguno"), ("también en", otros)):
            print(f"{k:12} {v:.2f}" if isinstance(v, float) else f"{k:12} {v}")


def cmd_estado(a):
    c = Cuerpo(a.cuerpo)
    if a.archivo and a.archivo not in [f.archivo for f in c.fuentes]:
        sys.exit(f"{c.nombre} no tiene export/{a.archivo}. Hay: {', '.join(f.archivo for f in c.fuentes)}")
    if not a.clip:
        for f in (f for f in c.fuentes if a.archivo in (None, f.archivo)):
            por = {e: [x for x in f.glb.clips() if c.estado(f, x) == e] for e in ESTADOS}
            print(f"{f.archivo}: " + ", ".join(f"{len(v)} {e}" for e, v in por.items()))
            for e, v in por.items():
                if v and (a.archivo or e != TENTATIVA):
                    print(f"  {e}: {' '.join(v)}")
        return
    tienen = [f for f in c.fuentes if a.clip in f.glb.clips() and a.archivo in (None, f.archivo)]
    if not tienen:
        c.exigir(a.clip)
        sys.exit(f"{a.archivo} no tiene {a.clip}")
    if not a.estado:
        for f in tienen:
            print(f"{a.clip} ({f.archivo}): {c.estado(f, a.clip)}")
        return
    if len(tienen) > 1:
        sys.exit(f"{a.clip} está en {', '.join(f.archivo for f in tienen)}: di cuál con --archivo")
    f, antes = tienen[0], set(revisar(c)[0])
    c.anotar(f, a.clip, a.estado)
    nuevos = [x for x in revisar(c)[0] if x not in antes]
    if nuevos:
        sys.exit("No se guardó nada:\n  " + "\n  ".join(nuevos))
    c.guardar_estados()
    print(f"{a.clip} ({f.archivo}): {a.estado}")
    separar_de_nuevo(c)


# --- Revisar ---

def pedidos(arbol):
    huecos = {"{dir}": DIRECCIONES, "{lado}": ("left", "right"), "{grados}": toml("estandar.toml")["grados"]}
    fuera = arbol["clips"]
    for hueco, valores in huecos.items():
        fuera = [p.replace(hueco, str(v)) for p in fuera for v in (valores if hueco in p else [""])]
    return fuera


def mal_nombre(clip, estandar):
    """Por qué el nombre no cumple, o nada."""
    if clip in estandar["heredados"]:
        return None
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", clip):
        return "sólo minúsculas, números y guiones"
    cual, resto = set_de(clip, estandar), clip
    for cola in reversed(estandar["final"]):
        resto = resto.removesuffix("-" + cola)
    partes = resto.split("-")[0 if cual == "cuerpo" else 1:]
    s = estandar["set"][cual]
    if not partes or partes[0] not in s["acciones"]:
        return f"«{partes[0] if partes else ''}» no es una acción del set {cual}"
    grados = [str(g) for g in estandar["grados"]] if "turn" in partes[1:] else []
    ajenas = [p for p in partes[1:] if p not in s["partes"] and not (p in grados and p == partes[-1])]
    return f"«{ajenas[0]}» no es una palabra del set {cual}, o va en otro orden" if ajenas else None


def malas_marcas(clip, m, cuadros, reglas):
    for k, v in m.items():
        if k in reglas["tramos"]:
            if any(len(t) != 2 or not 0 <= t[0] <= t[1] <= (cuadros - 1) / FPS + .01 for t in v):
                yield f"la marca {k} se sale del clip"
        elif k in reglas["cuadros"]:
            if not isinstance(v, int) or not 0 <= v < cuadros:
                yield f"la marca {k} = {v} no es un cuadro del clip (0 a {cuadros - 1})"
        elif k not in reglas["banderas"]:
            yield f"la marca {k} no está en el estándar"
    for grupo in reglas["orden"]:
        v = [m[k] for k in grupo if k in m]
        if v != sorted(v):
            yield f"las marcas {', '.join(grupo)} están desordenadas"


def costura(pistas):
    """Grados que salta el hueso que peor cierra entre el último cuadro y el primero. `Root` no: lleva el giro."""
    d = [abs(float(v[0] @ v[-1])) / (np.linalg.norm(v[0]) * np.linalg.norm(v[-1])) for k, v in pistas.items()
         if k.endswith("|rotation") and k != "Root|rotation"]
    return float(np.degrees(2 * np.arccos(min(1, min(d))))) if d else 0.0


def fase(glb, clip):
    """El centro del apoyo del pie izquierdo dentro del ciclo, de 0 a 1: donde el pie va más lento en el mundo."""
    pistas = glb.leer(clip)
    x = np.mean([glb.lugar(pistas, h) for h in ("LeftFoot", "LeftToes")], 0)
    v = np.linalg.norm(np.diff(x[:, ::2], axis=0), axis=1)
    return float(-np.angle(np.fft.rfft(v.max() - v)[1]) / (2 * np.pi) % 1)


def revisar_arbol(c, arbol):
    faltan, rechazados = [], []
    for p in pedidos(arbol):
        f = c.donde(p)
        if f is None:
            faltan.append(p)
        elif not c.vivo(f, p):
            rechazados.append(p)
    errores = [f"árbol {arbol['nombre']}: {que} {', '.join(v)}" for que, v in (("falta", faltan), ("sólo hay rechazado:", rechazados)) if v]
    if errores:
        return errores, []
    if not arbol.get("mezcla"):
        return [], []
    errores, avisos, clips = [], [], [(p, c.donde(p).glb) for p in pedidos(arbol)]
    if any(not p.endswith("-loop") for p, _ in clips):
        errores.append(f"árbol {arbol['nombre']}: mezcla clips que no son ciclos")
    duran = {p: g.cuadros(p) for p, g in clips}
    if len(set(duran.values())) > 1:
        errores.append(f"árbol {arbol['nombre']}: no duran lo mismo: " + ", ".join(f"{p} {n}" for p, n in duran.items()))
    fases = {p: fase(g, p) for p, g in clips}
    base = fases[clips[0][0]]
    corridos = {p: (x - base + .5) % 1 - .5 for p, x in fases.items()}
    peores = [f"{p} {x:+.2f}" for p, x in corridos.items() if abs(x) > FUERA_DE_FASE]
    if peores:
        avisos.append(f"árbol {arbol['nombre']}: pisan en otra fase del ciclo que {clips[0][0]}: {', '.join(peores)}")
    return errores, avisos


def revisar_estados(c):
    errores, archivos = [], {f.archivo: f for f in c.fuentes}
    for archivo, tabla in c.estados.items():
        donde = f"{c.nombre}_states.json, {archivo}"
        errores += [f"{donde}: «{e}» no es un estado ({', '.join(ESTADOS)}): {x}" for x, e in tabla.items() if e not in ESTADOS]
        if archivo not in archivos:
            errores.append(f"{donde}: no existe ese archivo en export/")
            continue
        clips = archivos[archivo].glb.clips()
        errores += [f"{x}: tiene estado en {archivo}, pero el clip no está" for x, e in tabla.items()
                    if x != SIN_ANOTAR and x not in clips and x not in c.retirados and e != RECHAZADA]
        sin = [x for x in clips if x not in tabla] if SIN_ANOTAR in tabla else []
        if sin:
            errores.append(f"{archivo}: sin estado {', '.join(sin[:6])}{'…' if len(sin) > 6 else ''}. Se anota con: clips/clips.py estado {c.nombre} <clip> <estado>")
    return errores


def revisar(c):
    """(errores, avisos). Un error no deja publicar; un aviso es algo por afinar."""
    estandar, errores, avisos, vistos = toml("estandar.toml"), [], [], {}
    clips = {clip for _, clip in c.todos()}
    for f, clip in c.todos():
        vivo, otros = c.vivo(f, clip), vistos.setdefault(corto(clip), [])
        errores += [f"{clip}: ya está en {donde}; Godot no los distingue" for donde, otro in otros if donde == f.nombre or (vivo and otro)]
        otros.append((f.nombre, vivo))
        mal = mal_nombre(clip, estandar)
        if mal:
            errores.append(f"{clip}: {mal} (clips/estandar.toml)")
        try:
            grupo = clasificar(c.nombre, clip)[1]
        except LookupError as e:
            errores.append(str(e))
            grupo = ""
        errores += [f"{clip}: {x}" for x in malas_marcas(clip, f.marcas.get(corto(clip), {}), f.glb.cuadros(clip), estandar["marcas"])]
        if grupo in ATAQUES and "release" not in f.marcas.get(corto(clip), {}):
            avisos.append(f"{clip}: es un ataque y no dice cuándo corta (marca release)")
        if clip.endswith("-hold-loop") and not clip.removesuffix("-hold-loop") in clips and not clip.endswith("-r-loop"):
            errores.append(f"{clip}: es la espera de un clip que no existe")
        if clip.endswith("-loop"):
            salto = costura(f.glb.leer(clip))
            if salto > NO_CIERRA:
                avisos.append(f"{clip}: el ciclo no cierra, salta {salto:.1f}°")
        if f.glb.notas(clip).get("a_mano") and not os.path.exists(c.ruta_mano(clip)):
            errores.append(f"{clip}: está corregido, pero falta su archivo en a_mano/")
        if clip in c.retirados:
            errores.append(f"{clip}: está retirado y volvió. Corre: clips/clips.py aplicar {c.nombre}")
    for f in c.fuentes:
        sobran = [m for m in f.marcas if m not in {corto(x) for x in f.glb.clips()}]
        if sobran:
            errores.append(f"{f.nombre}: marcas de clips que no están: {', '.join(sobran[:5])}")
    for clip in c.a_mano():
        datos = leer_npz(c.ruta_mano(clip))[0]
        f = c.donde(clip, datos["fuente"] + ".glb")
        if f is None or f.glb.notas(clip).get("a_mano") != datos["sello"]:
            errores.append(f"{clip}: su corrección no está puesta. Corre: clips/clips.py aplicar {c.nombre}")
    for arbol in toml("arboles.toml")["arbol"]:
        if c.nombre in arbol["cuerpos"]:
            e, v = revisar_arbol(c, arbol)
            errores += e
            avisos += v
    return errores + revisar_estados(c), avisos


def cmd_revisar(a):
    import piezas
    import sueltos
    mal, usados, estandar = 0, set(), toml("estandar.toml")
    for nombre in a.cuerpos or cuerpos():
        c = Cuerpo(nombre)
        errores, avisos = revisar(c)
        errores += piezas.revisar(c) + sueltos.revisar(c)
        usados |= {clip for _, clip in c.todos()}
        mal += len(errores)
        print(f"{nombre}: {len(c.todos())} clips, {len(errores)} errores, {len(avisos)} por afinar")
        for x in errores:
            print("  ERROR", x)
        if not a.corto:
            for x in avisos:
                print("  afinar", x)
    if not a.cuerpos:
        for viejo in set(estandar["heredados"]) - usados:
            mal += 1
            print(f"  ERROR {viejo}: ya nadie lo usa; bórralo de [heredados] en clips/estandar.toml")
    sys.exit(1 if mal else 0)


def cmd_arboles(a):
    cuales = {n: Cuerpo(n) for n in ([a.cuerpo] if a.cuerpo else cuerpos())}
    for arbol in toml("arboles.toml")["arbol"]:
        print(f"{arbol['nombre']} ({arbol['nodo']}, {len(pedidos(arbol))} clips)")
        for n, c in cuales.items():
            faltan = [p for p in pedidos(arbol) if (f := c.donde(p)) is None or not c.vivo(f, p)]
            estado = "completo" if not faltan else "nada" if len(faltan) == len(pedidos(arbol)) else "falta " + ", ".join(faltan)
            print(f"  {n:8} {estado}")


# --- Enviar a un juego ---

def cmd_enviar(a):
    envio = toml("envios.toml")["envio"].get(a.envio)
    if envio is None:
        sys.exit("Envíos: " + ", ".join(toml("envios.toml")["envio"]))
    if a.si and envio.get("espera"):
        sys.exit("Este envío está en espera: " + envio["espera"])
    f = Fuente(os.path.join(PERSONAJES, envio["cuerpo"], "export", envio["fuente"] + ".glb"))
    prefijo = envio["quita"] + "-" if envio.get("quita") else ""
    carpeta = os.path.normpath(os.path.join(TALLER, envio["carpeta"]))
    if not os.path.isdir(carpeta):
        sys.exit("No existe " + carpeta)
    destino = os.path.join(carpeta, envio["archivo"] + ".glb")
    c = Cuerpo(envio["cuerpo"])
    for clip in [x for x in f.glb.clips() if not c.vivo(f, x)]:
        f.glb.quitar(clip)
        f.marcas.pop(corto(clip), None)
    f.glb.renombrar(lambda n: n.removeprefix(prefijo))
    marcas = {k.removeprefix(prefijo): v for k, v in f.marcas.items()}
    nuevos, viejos = f.glb.clips(), []
    distintos = nuevos
    if os.path.exists(destino):
        g = Archivo(destino)
        viejos = g.clips()
        distintos = [n for n in nuevos if n not in viejos or not iguales(f.glb.leer(n), g.leer(n))]
    print(f"{destino}\n  cambian {len(distintos)} de {len(nuevos)}: {', '.join(distintos[:8])}{'…' if len(distintos) > 8 else ''}")
    se_van = [v for v in viejos if v not in nuevos]
    if se_van:
        print("  se van", ", ".join(se_van))
    if not a.si:
        print("  No se escribió nada. Para enviarlo: --si")
        return
    f.glb.guardar(destino)
    escribir_json(destino[:-4] + "_markers.json", {"fps": FPS, "clips": marcas}, separators=(",", ":"))
    print("  enviado")


def iguales(a, b):
    """La misma pose en cada cuadro: un cuaternión y su contrario son el mismo giro."""
    def distancia(k):
        x, y = a[k], b[k]
        return np.minimum(np.abs(x - y).max(1), np.abs(x + y).max(1)).max() if k.endswith("|rotation") else np.abs(x - y).max()
    return set(a) == set(b) and all(a[k].shape == b[k].shape and distancia(k) < 1e-4 for k in a)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="orden", required=True)

    def orden(nombre, hace, *args):
        q = s.add_parser(nombre)
        q.set_defaults(hace=hace)
        for x in args:
            q.add_argument(*x[0], **x[1])
    uno, varios = (("cuerpo",), {}), (("cuerpos",), {"nargs": "*"})
    clip = (("clip",), {})
    orden("buscar", cmd_buscar, (("texto",), {"nargs": "?"}), (("--cuerpo",), {}), (("--set",), {}), (("--grupo",), {}), (("--a-mano",), {"action": "store_true"}), (("--estado",), {"choices": ESTADOS}))
    orden("ver", cmd_ver, uno, clip)
    orden("estado", cmd_estado, uno, (("clip",), {"nargs": "?"}), (("estado",), {"nargs": "?", "choices": ESTADOS}), (("--archivo",), {}))
    orden("arboles", cmd_arboles, (("cuerpo",), {"nargs": "?"}))
    orden("revisar", cmd_revisar, varios, (("--corto",), {"action": "store_true"}))
    orden("aprobar", cmd_aprobar, (("borrador",), {}), (("--nuevo",), {"action": "store_true"}))
    orden("restaurar", cmd_restaurar, uno, clip)
    orden("retirar", cmd_retirar, uno, clip, (("motivo",), {}))
    orden("aplicar", cmd_aplicar, varios)
    orden("publicar", cmd_publicar, uno, (("fuente",), {}), (("glb",), {}), (("--prefijo",), {"default": ""}), (("--si",), {"action": "store_true"}))
    orden("separar", cmd_separar, uno)
    orden("enviar", cmd_enviar, (("envio",), {}), (("--si",), {"action": "store_true"}))
    a = p.parse_args()
    a.hace(a)


if __name__ == "__main__":
    main()
