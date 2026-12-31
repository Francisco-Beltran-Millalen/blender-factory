# Prompt para seguir: biblioteca de piezas, sin cuerpos

Copiar desde aquí en la sesión nueva. Borrar este archivo cuando el método esté en `LEEME.md`.

---

Trabaja en `blender-factory/animation/`. Lee `CLAUDE.md`, `clips/LEEME.md`, `clips/piezas.py`, `retarget/pieza.py` y `retarget/RETARGET.md`.

**Objetivo.** Animaciones reutilizables, con una sola fuente de verdad, que se puedan llevar a cualquier cuerpo y mezclar en un animation
tree. Un golpe no es un clip: son tres piezas, `telegraph` (avisa), `strike` (pega) y `recovery` (vuelve a una postura). El estándar se hace
cumplir con código. Importa más el método que cada resultado.

**Decidido por el usuario**
- La biblioteca oficial no se guarda por cuerpo. Este taller manda: cambiar nombres está bien aunque afecte a los juegos.
- Su última corrección a mano (`longsword-slash-right-mano-3`) es el `longsword-slash-right` oficial. Ya está aprobada.
- La palabra es `telegraph`, no `windup`.

**Propuesto por Claude; el usuario respondió «Ok» y pidió seguir en otra sesión**
- `clips/oficial/<set>.glb` sobre un esqueleto neutro (huesos humanoides y `Weapon`). Los glb de cada cuerpo son salida y no se editan.
- Posturas con nombre, en una lista corta. Cada telegraph sale de una y cada recovery llega a una.
- El último cuadro de una pieza es el primero de la siguiente. Un strike puede tener varias recoveries: a guardia o a otro golpe.
- Lo que no calza no se puede guardar como oficial.

**Ya hecho**
- La reorganización: `clips/`, `corrector/`, sin `duelo/`.
- `clips/piezas.py` corta en `release` y `recover`, quita los huesos de ayuda y lleva `Root` al origen. Las tres piezas de `slash-right`
  seguidas dan el golpe entero (0,0000 mm).
- `retarget/pieza.py` las llevó a humano, goblin y orca: los pies resbalan como mucho 0,24 cm por cuadro y la mano izquierda llega al arma.
  Imagen: `corrector/work/piezas_slash_right.png`.
- La recovery termina a 1,4 cm de media de `longsword-guard-lead-right-loop`. El telegraph empieza a 12,5 cm de
  `longsword-stance-roof-right-hold-loop`, la más cercana.

**Pasos**
1. Hecho: commit local. No hacer push sin que lo pida. `docs/orca_pbr_estilizado/` es de otra sesión.
2. Medir dónde empieza y termina cada golpe de espada larga, y sacar de ahí la lista de posturas. Mostrarla al usuario.
3. Escribir el estándar: nombres de pieza, postura de salida y de llegada, uniones y tolerancias, en `estandar.toml` y `LEEME.md`.
   Hoy `clips.py revisar` no mira `clips/oficial/`: agregarlo, con pruebas que fallen si una unión no calza.
4. Cortar los golpes de espada larga. Los enlaces (`*-to-*`) y contragolpes pueden no tener tres fases: decidirlo mirando sus marcas.
5. Ajustar a su postura los primeros cuadros del telegraph de `slash-right`, en una copia, y mostrarla antes de cambiar la oficial.
6. Pasar al esqueleto neutro también guardias, pasos y locomoción, sin cortarlos en tres. Después, las otras armas y la magia.
7. Hacer que `publicar`, `aprobar`, `enviar` y el corrector trabajen con piezas, y que los glb de cada cuerpo salgan del retarget.
8. Probar en el laboratorio de Godot una mezcla de verdad: guardia → telegraph → strike → dos recoveries distintas.
9. Cambiar los 9 nombres de `[heredados]` en `estandar.toml` (generador, `.blend` del goblin y del humano, laboratorio).

**Sin resolver**
- `humano_longsword.blend` todavía trae el `slash-right` anterior (99 cuadros) y las marcas ya son las del aprobado (81). Corregir de nuevo
  desde ese original daría marcas equivocadas; partir de `longsword-slash-right-mano-3`. Al aprobar hay que refrescar el original del `.blend`.
- `pieza.py` no aplica el agarre: los dedos quedan abiertos.
- `piezas.py` rechaza los clips que empiezan girados. Falta llevar también el rumbo al origen.
- El esqueleto neutro salió del humano. Goblin y orca tienen otra orientación de huesos en reposo; el retarget lo resuelve.
- `combat-godot` tiene 17 golpes iguales a estos pero con desplazamiento lateral de 14 a 60 cm (`espada/vaiven.py`). Se propuso guardarlos
  como variantes `-sway`; el usuario no respondió. `combate-longsword` sigue bloqueado en `envios.toml`.

**Cuidados.** No escribir en los repositorios de los juegos. Probar en copias: `humano_longsword.blend` es del usuario y puede estar abierto.
Como mucho dos Blender a la vez. El usuario juzga cómo se ve. Cuidar los tokens: una pieza de punta a punta antes de pasar todas.

---

## Clips atómicos de espada larga

La guía es `clips/ATOMICOS.md`. Aprobado y en la biblioteca: las tres guardias (`longsword-guard-{right,left,high}-loop`), las seis transiciones (`longsword-guard-<una>-to-<otra>`) y `longsword-slash-right`, en
sus tres piezas. En pausa: ahora se trabaja en el movimiento.

Al retomar:
- `slash-right`: el impacto (cuadro 25) pasa a la altura de las rodillas; para pegar en el torso hay que subirlo.
- Por revisar: `slash-left`, `slash-down`, `slash-up`, `rise-right`, `rise-left` (la muñeca se dobla 108°; probar `alivia`), `thrust-right`, `thrust-left`,
  `spin-right`. Lo que hay de `slash-left` en `clips/oficial/` es anterior a las guardias de hoy.
- `longsword-slash-right-to-rise` se hizo desde el `slash-right` anterior: medir si todavía calza.
- Después, decidir qué clips viejos reemplazan y llevarlos a los otros cuerpos.
