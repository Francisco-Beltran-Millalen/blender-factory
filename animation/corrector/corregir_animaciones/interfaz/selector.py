"""El cuerpo dibujado en la vista 3D. Un clic elige la parte; Mayús + clic agrega otra. Cada parte tiene el color de su manija."""
import blf
import bpy
import gpu
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

from ..motor import manijas as M
from . import atajos, cuerpo
from .estado import elegidas, en_curso, mia

MARGEN = 14            # puntos entre el dibujo y el borde
ALCANCE = 7            # puntos: un clic así de cerca también vale
FONDO, BORDE, LETRA = (.11, .11, .11, .85), (0, 0, 0, .8), 12
CLARO = {"quieta": .12, "encima": .45, "elegida": .60}       # cuánto blanco lleva el color de cada parte
_formas = {}           # geometría lista para dibujar; se arma una vez


class Marco:
    """Dónde cae el dibujo: abajo a la derecha, junto al panel."""

    def __init__(self, contexto):
        puntos = contexto.preferences.system.ui_scale
        self.puntos, self.escala = puntos, contexto.scene.golpes.tamano * puntos
        tapa = sum(r.width for r in contexto.area.regions if r.type == "UI" and r.alignment == "RIGHT" and r.width > 1) if contexto.preferences.system.use_region_overlap else 0
        self.margen = MARGEN * puntos
        self.pie = (LETRA + 10) * puntos
        ancho = (cuerpo.DERECHA - cuerpo.IZQUIERDA) * self.escala
        self.derecha = contexto.region.width - tapa - self.margen
        self.izquierda, self.abajo = self.derecha - ancho, self.margen
        self.arriba = self.abajo + self.pie + 1.03 * self.escala
        self.origen = Vector((self.izquierda - cuerpo.IZQUIERDA * self.escala, self.abajo + self.pie))

    def adentro(self, x, y):
        return self.izquierda <= x <= self.derecha and self.abajo <= y <= self.arriba

    def parte(self, x, y):
        if not self.adentro(x, y):
            return None
        return cuerpo.parte_en(((x - self.origen.x) / self.escala, (y - self.origen.y) / self.escala), ALCANCE * self.puntos / self.escala)


def geometria(manija):
    if manija not in _formas:
        relleno, linea = gpu.shader.from_builtin("UNIFORM_COLOR"), gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
        partes = []
        for forma in cuerpo.PARTES[manija]:
            p = [Vector((*q, 0)) for q in forma]
            partes.append((batch_for_shader(relleno, "TRIS", {"pos": p}, indices=tessellate_polygon([p])), batch_for_shader(linea, "LINE_STRIP", {"pos": [*p, p[0]]})))
        _formas[manija] = partes
    return _formas[manija]


def pintar(lotes, color, borde, grueso):
    relleno, linea = gpu.shader.from_builtin("UNIFORM_COLOR"), gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    linea.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    linea.uniform_float("lineWidth", grueso)
    linea.uniform_float("color", borde)
    relleno.uniform_float("color", color)
    gpu.state.blend_set("ALPHA")
    for dentro, contorno in lotes:
        dentro.draw(relleno)
        contorno.draw(linea)


def color_de(contexto, manija):
    """El color de su manija en la vista 3D, según el tema, a la misma luz para todas: si no, los azules no se ven."""
    juego = int(M.VISIBLES[manija][3].removeprefix("THEME")) - 1
    color = contexto.preferences.themes[0].bone_color_sets[juego].normal
    return [c / max(color) * .62 for c in color]


class GOLPES_GT_fondo(bpy.types.Gizmo):
    """Pinta todo, porque Blender no asegura en qué orden pinta los gizmos. Un clic entre dos partes no suelta lo elegido."""
    bl_idname = "GOLPES_GT_fondo"

    def draw(self, contexto):
        marco = Marco(contexto)
        a, b, c, d = marco.izquierda, marco.abajo, marco.derecha, marco.arriba
        esquinas = [Vector(p) for p in ((a, b, 0), (c, b, 0), (c, d, 0), (a, d, 0))]
        relleno = gpu.shader.from_builtin("UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        relleno.uniform_float("color", FONDO)
        batch_for_shader(relleno, "TRIS", {"pos": esquinas}, indices=((0, 1, 2), (0, 2, 3))).draw(relleno)
        encima, cuales = next((g.manija for g in self.group.partes if g.is_highlight), None), elegidas(M.rig())
        with gpu.matrix.push_pop():
            gpu.matrix.translate(marco.origen)
            gpu.matrix.scale_uniform(marco.escala)
            for manija in [m for m in cuerpo.PARTES if m in M.VISIBLES]:
                self.pintar_parte(contexto, marco, manija, manija in cuales, manija == encima)
        self.escribir(marco, encima, cuales)

    def pintar_parte(self, contexto, marco, manija, elegida, encima):
        blanco = CLARO["elegida" if elegida else "encima" if encima else "quieta"]
        color = [c + (1 - c) * blanco for c in color_de(contexto, manija)]
        pintar(geometria(manija), (*color, 1), (1, 1, 1, 1) if elegida else BORDE, (2.6 if elegida else 1.4) * marco.puntos)

    def escribir(self, marco, encima, cuales):
        texto = f"{M.VISIBLES[encima][2]}  ·  {atajos.de(encima)}" if encima else " + ".join(M.VISIBLES[m][2] for m in cuales) if cuales else "Elige una parte"
        blf.size(0, LETRA * marco.puntos)
        ancho = blf.dimensions(0, texto)[0]
        blf.position(0, max(marco.izquierda + 4, (marco.izquierda + marco.derecha - ancho) / 2), marco.abajo + 8 * marco.puntos, 0)
        blf.color(0, 1, 1, 1, .95 if encima or cuales else .6)
        blf.draw(0, texto)

    def test_select(self, contexto, lugar):
        marco = Marco(contexto)
        return 0 if marco.adentro(*lugar) and marco.parte(*lugar) is None else -1


class GOLPES_GT_parte(bpy.types.Gizmo):
    """Recibe el mouse en una parte del cuerpo."""
    bl_idname = "GOLPES_GT_parte"
    __slots__ = ("manija",)

    def draw(self, contexto):
        pass                           # la pinta el fondo

    def test_select(self, contexto, lugar):
        return 0 if Marco(contexto).parte(*lugar) == self.manija else -1


class GOLPES_OT_nada(bpy.types.Operator):
    bl_idname, bl_label = "golpes.nada", "Dibujo del cuerpo"
    bl_description = "Un clic en una parte la elige. Mayús + clic agrega otra"
    bl_options = {"INTERNAL"}

    def execute(self, contexto):
        return {"CANCELLED"}


class GOLPES_GGT_cuerpo(bpy.types.GizmoGroup):
    bl_idname, bl_label = "GOLPES_GGT_cuerpo", "Dibujo del cuerpo"
    bl_space_type, bl_region_type = "VIEW_3D", "WINDOW"
    bl_options = {"PERSISTENT", "SCALE"}

    @classmethod
    def poll(cls, contexto):
        return contexto.scene.golpes.dibujo and mia(en_curso()[1])

    def setup(self, contexto):
        fondo = self.gizmos.new(GOLPES_GT_fondo.bl_idname)
        fondo.target_set_operator("golpes.nada")
        self.partes = []
        for manija in [m for m in cuerpo.PARTES if m in M.VISIBLES]:
            g = self.gizmos.new(GOLPES_GT_parte.bl_idname)
            g.manija = manija
            g.use_tooltip = True
            valores = g.target_set_operator("golpes.tomar")
            valores.manija, valores.con_mouse = manija, True
            self.partes.append(g)


CLASES = (GOLPES_OT_nada, GOLPES_GT_fondo, GOLPES_GT_parte, GOLPES_GGT_cuerpo)


def quitar():
    _formas.clear()
