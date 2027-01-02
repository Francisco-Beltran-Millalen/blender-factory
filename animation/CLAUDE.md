# animation/

Animación de personajes: generador, rig de control, retarget y bibliotecas. Aquí no se modelan mallas (`../models/`) ni se prueba en Godot: eso es del taller, el repo vecino `godot-vfx-sfx`.
Rutas relativas a `animation/`. Reglas de movimiento: `PLAYBOOK.md`. Otro cuerpo: `retarget/RETARGET.md`.

## Mapa

| Carpeta | Contiene |
|---|---|
| `generador/` | Marcha (`gait_model.py` sin Blender, `locomotion.py`), 8 direcciones (`ocho_direcciones.py`), el set de caminar con sus transiciones (`caminar.py`, `transiciones.py`), acciones, exportación, biblioteca, `cuerpo.toml` (límites) |
| `rig/` | Rig de control, raíz, montar una raza o una escultura sobre un esqueleto |
| `retarget/` | Llevar clips a otro cuerpo; dedos, agarres y armas |
| `simulacion/` | Solucionador con física: parkour, magia, golpes. `aprobados/` = puntos de partida |
| `espada/` | Espada larga y heroica por poses clave |
| `clips/` | **La puerta única a las animaciones**: estándar de nombres, árboles, envíos a juegos y `clips.py` (`clips/LEEME.md`) |
| `corrector/` | Addon de Blender para corregir clips a mano: poses, manijas, cámara lenta, aprobar (`corrector/LEEME.md`) |
| `combate/` | Empaquetado para el juego de combate |
| `personajes/<cuerpo>/` | `.blend`, `personaje.json`, ajustes, `export/` (los clips oficiales), `aprobados/` (cada clip aprobado en su `.glb`, por categoría), `a_mano/` (correcciones aprobadas), `biblioteca/` |
| `referencias/` | Material de terceros para medir. Fuera de git; origen y licencia en su `README.md` |

### Archivos de un personaje

| Archivo | Rol |
|---|---|
| `<nombre>_vNN.blend` | vale el número más alto; un cambio de malla o esqueleto es una versión nueva |
| `personaje.json` | esqueleto, objetos que se exportan, medidas del pie, resortes, `a_mano` |
| `gait_setup.json` | velocidades y estilo del panel |
| `export_targets.json` | destinos: carpeta, o `{carpeta, fuera: [patrones]}` |
| `goblin/*.png` | hojas de referencia; los `.blend` de `models/goblin` las enlazan por ruta: no mover ni renombrar |
| `marcha.toml` | velocidad y estilo de la marcha: lo leen `ocho_direcciones.py` (orca, que escribe `marcha.json`) y `caminar.py` (`[transicion]`) |

## Clips

- El clip oficial está en `personajes/<cuerpo>/export/` y en ningún otro lado. Buscar, retirar, restaurar, revisar y enviar: `clips/clips.py`. No editar esos `.glb` por otro camino ni copiar clips desde un juego.
- Antes de crear uno: `clips/clips.py buscar`. Al terminar: `clips/clips.py revisar`, que también corre en cada commit.
- `publicar --si`, `enviar --si` y `aprobar` cambian lo que la persona dueña ya eligió: mostrar qué cambia y preguntar.

## Contratos

| Tema | Valor |
|---|---|
| Unidades | metros, 60 fps (también `animation/fps` del `.import`), frente = -Y |
| Huesos | nombres de Godot (`SkeletonProfileHumanoid`) |
| Desplazamiento | en `Root`, nunca vertical |
| Clip | `<marcha>[-<dirección>]-loop`, `-start`, `-stop`, `-pivot`; `-r` = espejo u otro pie |
| Espada a dos manos | `2h-<acción>[-<dirección>][-<parte>][-loop]`; la gramática está en `generador/espada_2h_nombres.py` y ningún generador arma nombres a mano |
| Pista | una pista NLA silenciada por acción; se exporta la pista, no la acción |
| `ref_*` | referencias para medir: no se exportan |
| Marcadores | glTF no los lleva: `<personaje>_markers.json` + addon `clip_markers` (del taller de Godot) |
| `-loop` | Godot quita el sufijo al importar |
| Giro | lo lleva el clip en `Root`: pie que pisa derecho → antihorario; izquierdo → horario; ese pie frena y es el eje |

## Comandos

```
# goblin: regenerar (sin guardar) y exportar
blender -b personajes/goblin/goblin_v14.blend --python generador/locomotion.py
blender -b personajes/goblin/goblin_v14.blend --python generador/export_godot.py
# orca: su marcha (~30 s)
blender -b --factory-startup personajes/orca/orca_cuerpo.blend --python generador/ocho_direcciones.py -- muestra
# transiciones de caminar (~30 s): arranques, frenadas, pivotes y giros sobre los ciclos ya hechos -> generador/work/<cuerpo>_caminar.*
blender -b --factory-startup personajes/orca/orca_marcha.blend --python generador/caminar.py
# goblin: giros por ángulo y trote de costado, borrador para corregir a mano -> personajes/goblin/goblin_trote.blend
corrector/abrir.sh personajes/goblin/goblin_trote.blend            # corregir; el botón «Llevar al taller de Godot» exporta y entrega
# probar en el taller: recibir los archivos y jugar (Q: hacia dónde mira)
cd ../../godot-vfx-sfx; python3 factory/characters.py receive goblin; godot --path . res://labs/movement/lab.tscn
# clips: buscar, qué le falta a cada árbol, revisar
clips/clips.py buscar "slash right"; clips/clips.py arboles; clips/clips.py revisar
# corregir a mano
corrector/abrir.sh
# bibliotecas para compartir
generador/biblioteca.sh goblin|humano|orca          # SIN_VISTAS=1 retoma una corrida cortada
# mirar y medir
blender -b --python generador/render_costado.py -- <glb> <clip> 28,30,32,1,2 <carpeta>
python3 generador/revisar_cuerpo.py <glb> [patrones]
python3 generador/revisar_cuerpo.py <glb> [patrones] --suavidad       # golpes de un cuadro
simulacion/.venv/bin/python -W ignore simulacion/juez_clip.py <glb> [patrones]   # ragdoll con músculos: qué articulación pide más de lo normal
blender -b <blend> --python generador/medir_transiciones.py -- generador/locomotion.py
```

La exportación completa del goblin encadena más generadores: está en `../README.md`.

## Rig de control y clips a mano

- Rig: Rigify (`GoblinControl`). `GoblinRig` lo sigue si `seguir_rig_de_control` = 1; lo exportado es siempre `GoblinRig`.
- `generador/a_mano.py`: `pasar <clip> [cada] [primero]` lleva el clip al rig, `hornear <clip>` lo escribe en el esqueleto del juego, `medir <clip>` compara.
- Un clip listado en `a_mano` no lo reescribe el generador y se hornea al exportar.
- `hornear` vuelve a resolver las piernas con los largos del juego: los huesos `DEF-` se comprimen hasta 4 %.
- Panel (tecla N, pestaña «Animación»): ejecutar el texto `abrir_panel.py` en cada sesión.

## Agregar un personaje

1. `personajes/<nombre>/` con su `.blend`: huesos con nombres de Godot, reposo mirando a -Y.
2. `personaje.json` desde el del goblin: `rig`, `export_objects`, `foot`, `springs`.
3. Rig de control: `blender -b <origen>.blend --python rig/construir_rig_control.py -- <destino>.blend`.
4. Raza de `models/races`: `rig/montar_raza.py` (ver `retarget/RETARGET.md`).

## Forma de trabajo

- La persona dueña juzga cómo se ve y elige; aquí se mide, se corrige y se muestra. No lanzar el juego ni decidir por aspecto.
- Preferir herramientas nativas de Godot (AnimationTree, root motion). Nada de código por animación.
- Cambio de estructura en el generador: volcar las curvas antes y después; diferencia 0 en los clips que no se tocan.
- Como máximo dos Blender a la vez.
- No correr `--import` ni cerrar procesos si hay un editor abierto.

## Pendiente

- Arranques con pisadas planificadas (hoy, fase que acelera).
- Velocidades del juego (5 y 10 m/s) contra las de las marchas (1,0 / 2,3 / 4,2 m/s).
- `CONTROLS` de `gait_model.py` y la pose `idle()` de `locomotion.py` todavía suponen al goblin.
- Orca en el taller: faltan arranques y frenadas de trote y carrera, y separar el salto en despegue, aire y caída.
