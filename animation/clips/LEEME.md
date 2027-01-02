# Clips: una fuente, una puerta

Especificación. La hace cumplir `clips.py revisar`, que corre antes de cada commit, al publicar, al aprobar y al armar la biblioteca.

## Dónde está cada cosa

| Qué | Dónde | Quién lo escribe |
|---|---|---|
| **El clip oficial y sus marcas** | `personajes/<cuerpo>/export/` | sólo los generadores y `clips.py` |
| Una acción por clip, sin cuerpo: golpes en tres piezas y guardias enteras | `clips/oficial/<set>.glb` | `clips.py`, desde el clip oficial del humano |
| Cada clip aprobado en su propio `.glb`, por categoría, y su `indice.json` | `personajes/<cuerpo>/aprobados/<categoría>/<grupo>/` | `clips.py`; son copias de `export/`, no se editan |
| Correcciones a mano aprobadas | `personajes/<cuerpo>/a_mano/` | `clips.py aprobar`; `original/` guarda a qué volver |
| Clips retirados y su motivo | `personajes/<cuerpo>/a_mano/retirados.json` | `clips.py retirar` |
| **El estado de cada clip** | `personajes/<cuerpo>/export/<cuerpo>_states.json` | `clips.py estado`, `aprobar` y `publicar` |
| Nombres y marcas permitidos | `clips/estandar.toml` | a mano |
| Categoría, función y descripción | `generador/categorias.toml` | a mano |
| Qué clips pide cada árbol | `clips/arboles.toml` | a mano |
| Qué recibe cada juego | `clips/envios.toml` | a mano |
| Biblioteca para compartir | `personajes/<cuerpo>/biblioteca/` | `generador/biblioteca.sh`, desde `export/` |

## Reglas

| Id | Regla |
|---|---|
| C1 | Un clip tiene un solo lugar: `export/`. Los juegos reciben copias y nada vuelve de un juego |
| C2 | Nombre: `[<set>-]<acción>[-<dirección o parte>][-lead-right][-hold][-r][-loop]`, con palabras de `estandar.toml` |
| C3 | El mismo movimiento se llama igual en todos los cuerpos. Sin versiones ni autor en el nombre: `-mano-2` vive sólo en el `.blend` |
| C4 | Una corrección aprobada reemplaza al clip con su mismo nombre. Si un generador lo pisa, `aplicar` la repone |
| C5 | Todo clip tiene categoría y función |
| C6 | Marcas en cuadros; `foot-l` y `foot-r`, en segundos. Todo ataque dice cuándo corta (`release`) |
| C7 | `-loop` cierra: menos de 1° entre el último cuadro y el primero |
| C8 | Los clips de una mezcla son ciclos, duran lo mismo y pisan en la misma fase (M12 del PLAYBOOK) |
| C9 | Un cuerpo no pierde un clip que usa uno de sus árboles |
| C10 | Un generador no pisa clips que ya están sin `--si` |
| C11 | Un clip por acción: un golpe aprobado son `-telegraph`, `-strike` y `-recovery`. Cada uno empieza en el último cuadro del anterior, y el árbol del juego decide cuál sigue |

Cómo se hacen los clips de una sola acción y el árbol que los une: `clips/ATOMICOS.md`.
| C12 | Sólo los ciclos de una mezcla comparten duración (C8). Una transición dura lo que pida el movimiento: importa en qué pie empieza y termina, y que su primera y última pose sean las del ciclo con que se une |
| C13 | Todo clip está `rechazada`, `tentativa` o `aprobada`, por archivo: el mismo nombre puede estar en dos. Sin anotar es `tentativa` |
| C14 | Una `rechazada` no se ve en ningún juego: el taller de Godot la quita antes de usar el cuerpo y `enviar` no la manda. Sigue en su archivo |
| C15 | Un archivo con `"*": "rechazada"` en la tabla está completo: lo que no se nombra es un error, y Godot lo trata como rechazado. `goblin_trote.glb` lo está |
| C16 | Dos archivos no tienen vivo el mismo clip: al reemplazar uno, el viejo se rechaza |
| C17 | Un árbol no pide un clip que sólo existe rechazado |
| C18 | Sólo la persona dueña aprueba. Lo que entra de un generador es `tentativa`; si un generador cambia un clip `aprobada`, vuelve a `tentativa`, y un rechazo se queda |
| C19 | Un juego recibe sólo lo que está en `export/`, nunca un `.glb` de una carpeta de trabajo. En el taller, `receive` lo exige a los cuerpos que llevan estados |
| C20 | `aprobados/` dice lo mismo que `export/`. Se crea con `separar` y después sigue sola a los clips y a sus estados. Va sin malla: el esqueleto y una animación |

C7 no cuenta `Root`, que lleva el giro. La tabla de estados es `{"<archivo>.glb": {"<clip>": "<estado>"}}`, con el clip tal como está en el `.glb` (con `-loop`).

C7, la fase de C8 y la marca de corte de C6 salen como «afinar» y no detienen nada. Lo demás es error.

## Qué hacer

```
clips/clips.py buscar "slash right" --cuerpo humano      # también 'guard-*', --set 2h, --grupo attack, --a-mano
clips/clips.py ver humano longsword-slash-right
clips/clips.py buscar jog --cuerpo goblin --estado rechazada
clips/clips.py estado goblin                             # cuántos hay en cada estado y cuáles no son tentativos
clips/clips.py estado goblin jog-loop                    # el de un clip, en cada archivo que lo tiene
clips/clips.py estado goblin jog-loop rechazada --archivo goblin.glb      # cambiarlo; no guarda si rompe una regla
clips/clips.py arboles                                   # qué le falta a cada cuerpo
clips/clips.py revisar
clips/clips.py retirar humano <clip> "<motivo>"          # se deshace con restaurar
clips/clips.py restaurar humano <clip>                   # quita la corrección o el retiro
clips/clips.py separar goblin                            # crea o rehace aprobados/
clips/clips.py enviar duelo-longsword                    # muestra qué cambiaría; con --si lo escribe
```

- **Reemplazar un clip por el de otro archivo:** publicar el nuevo y rechazar el viejo con `estado`.
- **Crear:** el generador o la ficha escribe el clip y lo pasa por `clips.py publicar`. Si no hay nombre o categoría para él, primero se agregan.
- **Agregar uno solo, ya aprobado:** `python3 corrector/pistas.py <crudo.npz> <borrador.npz>` y `clips/clips.py aprobar <borrador.npz> --nuevo`. Lo pone en
  `export/`, y también en `clips/oficial/` si es un golpe o una guardia. `restaurar` lo saca.
- **Modificar a mano:** `corrector/abrir.sh`, corregir y *Aprobar* (`corrector/LEEME.md`).
- **Árbol nuevo:** una entrada en `arboles.toml`, con los cuerpos que ya lo cumplen.

Pruebas: `python3 clips/probar.py`. En una copia nueva del repositorio: `git config core.hooksPath .githooks`.

## Pendiente

- `export_godot.py` (los destinos de `export_targets.json`) y `biblioteca.sh` todavía no miran los estados: copian también lo rechazado.
- `orca_caminar.glb` sigue llegando al taller desde `generador/work/`, sin estados (C19).
- **Espada larga: elegir la oficial.** `combat-godot` tiene 63 clips del 25-dic, 18:50, posteriores a los de aquí, que son los del duelo. `espada/empaquetar.py` produce los de `combat-godot`.
- `[heredados]` en `estandar.toml`: nueve nombres viejos, como `jog-loop` por `jog-forward-loop`. Cambiarlos toca el generador, el taller de Godot y mount-and-blade-godot a la vez.
- `combate/generar.py` todavía escribe en `combat-godot` antes de publicar, y `combate/hacha_generar.py` es anterior a `espada/hacha_una_mano.py`.
- Los huesos correctivos del humano usan las fórmulas de `combat-godot/tools`.
