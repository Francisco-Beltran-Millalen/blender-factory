# Clips atómicos: una acción por clip

Especificación. Un clip hace una sola cosa; el árbol de animación del juego decide qué sigue. Hoy se aplica a la espada larga.

## Reglas

| Id | Regla | Por qué |
|---|---|---|
| T1 | Un golpe son tres clips: `-telegraph` (avisa), `-strike` (pega) y `-recovery` (vuelve) | El juego corta la vuelta para encadenar, alarga el aviso para que se lea o detiene el golpe al pegar, sin tocar los otros dos |
| T2 | Las tres piezas se animan sobre una sola curva y se cortan después | En `release` la hoja va a toda velocidad: animadas por separado, frenaría en cada unión |
| T3 | Toda acción empieza y termina en una guardia, exacta, vista desde `Root` | Dos clips que comparten la guardia se unen sin mezcla, en cualquier orden |
| T11 | Una pose compartida tiene archivo y nombre propios. Nunca es «el cuadro N» de otro clip | Corregir ese clip cambiaría la pose sin que nadie lo note |
| T4 | La guardia dice qué pie va delante: derecha y alta, el izquierdo; izquierda, el derecho | Un golpe que pasa el pie termina en la guardia contraria, y el siguiente ya sale de ahí |
| T5 | `Root` lleva el avance y empieza y termina debajo de la cadera. No sube ni baja | El motor mueve la cápsula con `Root`; si no está bajo la cadera, el cuerpo salta al cambiar de clip |
| T6 | El pie de apoyo no se mueve hasta que termina el golpe; el otro sube antes de viajar | Es lo que el root motion arregla: los pasos calzan con el suelo |
| T7 | Lo que varía de a poco se mezcla (`BlendSpace`: marcha, dirección); lo que pasa una vez se encadena (`StateMachine`) | Mezclar dos golpes a medias no da un golpe |
| T8 | La fuerza nace en la cadera: al cargar se enrosca y se hunde, arranca antes que el pecho y pasa de largo al pegar | La separación entre cadera y pecho es lo que se lee como potencia; si giran juntos, el golpe parece de brazos |
| T9 | El abdomen se arquea hacia un lado al cargar y se cierra hacia el otro al pegar | En los golpes verticales no hay giro que ver: la fuerza es ese arco |
| T10 | Se exagera la pose, no la duración del golpe: `-strike` dura entre 8 y 13 cuadros; sólo el giro completo dura más | Alargar el golpe lo vuelve lento; alargar la carga y abrir la pose lo vuelve violento |
| T12 | La mano empuña por lo que mide: la palma toca el mango y cada dedo se cierra hasta tocarlo. Nunca se copia de otro clip la distancia entre la mano y la espada | Los clips de origen traían la mano hasta 5 cm fuera del eje, y cada uno distinta |
| T13 | El giro de la mano alrededor del mango se elige para el clip entero, no pose por pose | Elegido por separado, la mano salta en medio del golpe |

T12 y T13 los hace `corrector/corregir_animaciones/motor/agarre.py`.

T8 a T10 se afinan en `fuerza`, dentro de `espada/atomicas.toml`, sin tocar las poses de origen.

`espada/atomicas_empaquetar.py` mide T3, T5 y T6, y que la hoja no toque la cabeza ni el suelo.

## Los clips

Todos llevan `longsword-` delante. El lado es el del que sale la espada.

| Acción | Sale de | Llega a |
|---|---|---|
| `slash-right`, `rise-right` | derecha | izquierda |
| `slash-left`, `rise-left` | izquierda | derecha |
| `slash-down` | alta | izquierda |
| `slash-up` | izquierda | izquierda |
| `thrust-right` | derecha | derecha |
| `thrust-left` | izquierda | izquierda |
| `spin-right`: el cuerpo da una vuelta entera | derecha | izquierda |

Más `guard-right-loop`, `guard-left-loop`, `guard-high-loop` y los seis `guard-<una>-to-<otra>`.

## Hacer o cambiar uno

1. `espada/atomicas.toml`: de qué guardia sale, a cuál llega, de dónde toma las poses y cuánto dura cada fase.
2. `blender -b personajes/humano/humano_longsword.blend --python-exit-code 1 --python espada/atomicas.py -- <salida.blend>` lo arma con las manijas del corrector.
3. `python3 espada/atomicas_empaquetar.py` corta, mide y deja los clips en `espada/work/atomicas/`.
4. `godot --path ../../godot-vfx-sfx res://labs/sword/lab.tscn` los prueba en un árbol con root motion: 1 a 9 pegan, Q W E cambian de guardia.

### Cambiar una guardia

Cada guardia es una pose propia, `espada/poses/guard-<cuál>.json`. Es la fuente de verdad: ningún golpe la define, todos la heredan.

1. Corregirla en el `<salida>_guardias.blend` que deja el paso 2: trae las tres, una pose cada una, y nada más.
2. Repetir el paso 2 con `guardias=<ese archivo>`: guarda las poses en `espada/poses/` y rehace la respiración, los cambios de guardia y los golpes.
3. Medir con el paso 3.

Cuando la guardia está aprobada, su ciclo entra a la biblioteca:

```
python3 corrector/pistas.py espada/work/crudo/longsword-guard-<cuál>-loop.npz <borrador.npz>
clips/clips.py aprobar <borrador.npz> --nuevo
```

Al leerla, los pies se apoyan solos: suben o bajan hasta el suelo y el que está casi plano queda plano. El cuerpo no se mueve, salvo que un pie flotara: ahí baja la cadera para que la pierna no se estire. Basta con poner los pies a ojo.

La izquierda es el espejo de la derecha en piernas, cadera, pecho y cabeza. La espada y los codos no se espejan: la mano derecha sigue arriba.

La guardia alta tiene piernas propias: va más erguida que las otras dos, con el mismo pie delante que la derecha.

### Un golpe corregido a mano

Sus poses van en `espada/poses/<golpe>.npz` y su ficha queda en `de`, `a` y `entero`, sin `fuerza` ni `dura`: el generador sólo pone las guardias
en los extremos y lo corta. Cada golpe tiene su archivo; otro golpe no toma poses de ahí (T11).

## El árbol (`labs/sword/longsword_tree.gd`, en el taller de Godot)

Se arma desde `longsword_moves.json`, así que un golpe nuevo entra sin tocar código.

| De | A | Cuándo | Mezcla |
|---|---|---|---|
| guardia | telegraph | al pedir el golpe | 0 s desde su guardia; 0,15 s desde otra |
| telegraph | strike | al terminar | 0 s |
| strike | recovery | al terminar | 0 s |
| recovery | telegraph de otro golpe | al pedirlo | 0,1 s |
| recovery | guardia | al terminar | 0 s |

## De dónde sale

- Fases de un golpe: [anatomía de un ataque en Dark Souls 3](https://www.gamedeveloper.com/game-platforms/anatomy-of-an-enemy-attack-in-dark-souls-3): pose de apertura, señal, ataque, pose final y retorno; la pose final puede cortarse con otro movimiento. También pide al menos 340 ms entre la señal y el golpe para que un rival alcance a reaccionar.
- Tiempos: [guía de espada de MoCap Online](https://mocaponline.com/blogs/mocap-news/sword-melee-animation-guide): aviso de 0,1 a 0,2 s en un golpe ligero, lo más rápido al 60 o 70 % del arco, y el siguiente golpe se acepta durante la vuelta.
- Root motion: [Unreal](https://dev.epicgames.com/documentation/en-us/unreal-engine/root-motion-in-unreal-engine) lo saca del hueso raíz y lo aplica a la cápsula, mezclado según el peso de cada clip; [Godot](https://docs.godotengine.org/en/stable/tutorials/animation/animation_tree.html) lo da con `root_motion_track` y `get_root_motion_position()`.
- Guardias: [Meyer, 1570](https://swordfight.uk/principal-guards-of-the-longsword/) y los [manuscritos del *vom Tag*](https://hroarr.com/article/how-do-you-do-the-vom-tag/): pie izquierdo delante y espada en el hombro derecho o en alto. Láminas en `referencias/poses_espada_larga/`.

En la industria no hay una sola forma de guardarlo: en Unreal es común un solo recurso (*montage*) con secciones. Aquí son clips separados
porque así los lee cualquier motor.
