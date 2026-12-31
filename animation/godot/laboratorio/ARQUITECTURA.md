# Laboratorio de movimiento

Aquí se prueba el movimiento de los personajes fuera de cualquier juego. Llegó
el 17-dic-2026 desde `mount-and-blade-godot` (`src/movement_lab/`,
`tests/movement_lab/`, `assets/characters/goblin/lab/`); la historia anterior
está en ese repo y su plan en
`mount-and-blade-godot/docs/research/2026-12-root-motion/plan.md`.

- Abrir: `godot --editor --path godot` y F5 (escena `laboratorio/lab.tscn`).
  El visor de clips es `laboratorio/clip_viewer.tscn`.
- `longsword_lab.tscn` prueba los clips atómicos de espada larga en un árbol con
  root motion (`clips/ATOMICOS.md`): `longsword_fighter.gd`, `longsword_tree.gd`.
- `barbarian_viewer.tscn` es el mismo visor con el bárbaro y la espada larga
  (`espada/ver.sh`). Lee los `.glb` de combat-godot al abrirse, sin copiarlos
  ni importarlos; F5 recarga después de empaquetar. Los pasos encadenados y
  las cadenas de golpes están en `longsword_sequences.gd`.
- En las tres escenas, el selector de arriba (o la tecla P) cambia de personaje
  (`character_switch.gd`).
- El exportador copia el personaje a `laboratorio/goblin/`
  (`personajes/goblin/export_targets.json`). Después de exportar:
  `godot --headless --import --path godot` y
  `godot --headless --path godot -s laboratorio/locomotion_tree_writer.gd`.
- Pruebas: `godot/laboratorio/pruebas/correr.sh` (GUT y todos los ensayos a
  la vez) o `correr.sh jump turn` (sólo esos ensayos).
- El código va en inglés, tipado y sin comentarios; los warnings de GDScript
  son errores (`project.godot`). Máximo 400 líneas por archivo.
- `move_intent.gd`, `player_input.gd`, `viewer_input.gd` y `orbit_camera.gd`
  son copias propias: el juego tiene las suyas y pueden separarse.

## Reglas

En el suelo la entrada manda la velocidad del cuerpo (`LocomotionDriver` →
`RootMotionBody.drive`) y los clips la siguen; el root motion (`step`) sólo se
lee fuera de línea, para medir clips. En el aire el cuerpo sigue la gravedad y
el control aéreo (`air_step`); en una pared lo mueve `ClimbMotor`
(`climb_step`).

- **Orden de capas.** `PlayerInput → MovementBroker → motores → RootMotionBody`,
  sin saltarse ninguna.
- **Un motor activo.** El broker elige una propuesta; sólo la ganadora avanza y
  mueve el cuerpo.
- **Un dueño por dato.** Sólo el broker escribe `LocomotionState`. Sólo
  `GroundService` lee el suelo. `LocomotionTree.kind_of` es el único mapa de
  estado a tipo. `FootContacts` dice si un pie está apoyado; `FootLock` es
  dueño de la sujeción de un pie.
- **Datos hacia abajo, eventos hacia arriba.** Las intenciones bajan a los
  motores; los cambios de estado suben como señales.
- **Sin lógica en los datos.** `MoveIntent`, `TransitionProposal` y `LabTuning`
  sólo guardan valores.
- **La entrada manda la velocidad; los clips la siguen.** `GroundVelocity` es
  el único lugar que la moldea: arrancar y frenar son rápidos, un cambio de
  marcha conserva el impulso (`gait_change_m_s2`) y un giro a velocidad lo
  limita el agarre (`grip_m_s2`). Nunca dejar que el root motion de un clip
  decida cuándo se detiene un movimiento en el suelo.
- **Arranques, frenadas y pivotes muestran peso con `ClipPath`, nunca con root
  motion.** Arranque y pivote prestan su curva de velocidad
  (`ClipPath.speed_at`); la frenada entra donde al clip le queda tanto
  recorrido como la distancia de frenado del cuerpo. La voltereta presta su
  curva en la dirección apretada y devuelve el control con el cuerpo de pie
  (`roll_recovered_s`).
- **Un salto al trotar o correr despega del pie apoyado y aterriza en el
  ciclo.** Se entra al clip en la fase del ciclo (`GaitClips.jump_entry`),
  nunca después de `JUMP_LATEST_ENTRY`, para que siempre se vea la carga.
- **Todo salto se agacha antes de subir.** El despegue ocurre cuando las
  piernas del clip se estiran, nunca en el cuadro en que se aprieta la tecla.
- **Una caída muestra su pose sólo después de `fall_pose_delay_s`.**
- **La entrada nunca espera a un clip.** Un pivote desde la carrera puede
  esperar un pie apoyado, como mucho `pivot_window_cycles`.
- **Un viaje pedido durante un fundido queda en cola.** Tratarlo como ya
  entrado (`get_travel_path`); no volver a pedirlo cada cuadro.
- **El tiempo de los clips pasa por `RootMotionBody`** (`seek`,
  `set_clip_rate`); nada más toca el tiempo del árbol.
- **Los modificadores del esqueleto corren después de mover el cuerpo**, en el
  orden de `ProceduralRig`. Los pies se arreglan con IK y sujeciones, nunca
  moviendo el cuerpo.
- **Nombres de clips, ruta del esqueleto y pista raíz se declaran una vez**
  (`LocomotionTree`, `RootMotionBody.ROOT_TRACK`, `GaitClips`).
- **Todo cambio de comportamiento pasa por un ensayo** en
  `laboratorio/pruebas/` (armado con `lab_harness.gd`) antes de mostrarlo. No
  aflojar un límite sin decir por qué en el commit.
