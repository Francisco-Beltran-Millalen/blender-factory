# Playbook de animación

Especificación. Cada regla tiene un id para citarla en el código y en los commits. **M** marcha, **E** esfuerzo, **I** intención, **G** gesto,
**A** arma, **P** proceso. Los límites del cuerpo viven en `generador/cuerpo.toml`; los mide `generador/revisar_cuerpo.py`.

## 1. Principio

En los contactos manda la velocidad, no la pose. El pie llega frenando y sale acelerando.

## 2. Tokens

| Token | Valor | Dónde |
|---|---|---|
| Cambio de rodilla | > 12° por cuadro = revisar | medición |
| Alcance de pierna (cadera a tobillo / largo) | > 0,97 = zona sensible: 5 mm mueven 15° | `soft_ik.py` |
| Pie no apoyado | > 12 mm del suelo | umbral de contacto del juego |
| Paso de frenada o giro | sube ≥ 30 mm | `STEP_CLEAR` |
| Fin del avance del pie | 80 % del vuelo | `LAND_SHARE` |
| Despegue de la punta | repartido en el 10 % del vuelo | `clear_in`, `toe_clear` |
| Apoyo al caminar | ≥ 62 % del ciclo, cuadros pares | `WALK_DUTY` |
| Trote del goblin | 2,5 m/s, rebote 80 mm, vaivén 23 mm, torso 15° | `gait_setup.json` |
| Strafe | 65 % de la zancada del trote, pie a 50 mm, talón 15°, torso 4° | `strafe()` |
| Frenada del trote | 15,5 m/s², 0,47 m | `stop_decel` |
| Pivote | tronco atrás 14°, cadera -50 mm, derrape 100 mm | `planned_clip` |
| Rodilla de apoyo humana a 1 m/s | 4 a 8° antes del otro pie, 34° al despegar | `datos/marcha_reznick.json` |

## 3. Marcha

| Id | Regla | Control |
|---|---|---|
| M1 | El pie llega con velocidad 0 **respecto del suelo** | `land_ease` |
| M2 | El pie sale desde 0 y sólo acelera. Ninguna curva de vuelo tiene pendiente al empezar | `off_push`, `swing_ease` |
| M3 | Pierna de atrás: primero empuja el tobillo con la pierna larga, después dobla la rodilla | `off_start` |
| M4 | El cuerpo frena a mitad del apoyo y acelera con el empuje | `SURGE` |
| M5 | `Root` avanza parejo y nunca se mueve en vertical | exportador |
| M6 | Cerca de la pierna recta: soft IK y bajar el cuerpo, nunca acortar la pierna | `soft_ik.py`, `absorb` |
| M7 | Suavizar aceleraciones de rodilla y cadera juntas, no un ángulo suelto | `absorb` |
| M8 | El pie rueda sobre la articulación de los dedos | `ball_pivot` |
| M9 | Un pie apoyado no se mueve en ningún clip | `pin_feet` |
| M10 | El arranque levanta un pie en el primer cuadro | `START_LEAD`, `START_RATE` |
| M11 | Frenada corta = más desaceleración, no más velocidad de reproducción | `stop_decel` |
| M12 | Los clips de una mezcla duran lo mismo y pisan en la misma fase; cambia la zancada | mezcla 2D |
| M13 | La diagonal mezclada desliza: el juego clava el pie con IK | `FootPlacement` |
| M14 | Strafe: despegar, desplazar, asentar. Pies 24 cm separados adelante y atrás, curva de 8 cm | `unstick`, `settle` |
| M15 | Pivote sobre la punta (talón 25° → 60°); el cuerpo sale mientras el pie empuja y se suelta al estirarse | `pivot_burst_time` |
| M16 | Pierna en el aire tras el giro: primero termina el pie, después se estira la pierna (≤ 15 cm) | `planned_clip` |
| M17 | El ritmo va horneado en el clip; el juego reproduce a 1× | `tempo` |

### Saltos

| Id | Regla |
|---|---|
| M20 | Todo salto baja antes de subir |
| M21 | La cadera deja y toca el suelo con la velocidad del vuelo; en el aire viaja pareja |
| M22 | El cuerpo va delante de los pies al empujar y detrás al caer |
| M23 | Lateral: empuja la pierna de atrás, recibe la otra, la que empujó se recoge debajo |
| M24 | La pierna despega al 96 % de su largo; más recta, la rodilla da un tirón |
| M25 | La altura no va en los huesos: `alto_m`, `despega_s`, `cae_s` (orca) o `takeoff_seconds`, `takeoff_phase` (goblin) |

### Porte

| Porte | Rasgos |
|---|---|
| Firme (goblin, `[porte.firme]`) | pies ≥ 30 cm, puntas y rodillas afuera, cadera baja, muñeca alineada con el antebrazo, puño libre con el codo atrás |
| Femenino (orca, `marcha.toml`) | ladeo de pelvis 6° caminando y 10° corriendo (masculino 2°), pies a la mitad de distancia, giro de pecho 13° (6°), ladeo que se detiene en cada lado (`roll_hold`) |
| Contra el muñeco de trapo | muñeca y codo sin retraso, dedos cerrados |

## 4. Esfuerzo

Lo aplica `simulacion/parkour.py`; lo mide `simulacion/examen_parkour.py`. Valen siempre, ninguna intención los salta.

| Id | Regla |
|---|---|
| E1 | Empujar = llegar con la rodilla doblada (≥ 45° en una pared), ceder y estirarse |
| E2 | Un pie sólo empuja; el roce sostiene hasta lo que empuja. Correr por una pared son dos pasos |
| E3 | Ningún hueso va más rápido que en un clip de animador (se mide su dirección, no sus ángulos) |
| E4 | Un empalme se reparte en todo el tramo |
| E5 | Fuerza máxima por articulación, calibrada con la carrera propia (~3× una persona) |
| E6 | El brazo libre equilibra a la pierna contraria o cuelga detrás del tronco |
| E7 | La caída se absorbe según su altura |
| E8 | La pierna libre pasa recogiendo la rodilla al pecho, no abriéndose |
| E9 | Tronco y cabeza no se tuercen si no se pidió |

## 5. Intención

`[intencion.*]` en `cuerpo.toml`: con qué se apoya, adónde va la rodilla, quién carga, cómo se comprueba. Va por **fase**:
`fase = [{ intencion = "trepar", lado = "Left", desde, hasta }]`. `volar`, `impulsar` y `recibir` se deducen de los apoyos; `colgar`, `trepar` y `pasar` se declaran.

| Id | Regla |
|---|---|
| I1 | Una intención nueva sirve al menos a dos movimientos |
| I2 | Trepar: canto interno del pie, rodilla al costado, cargan las piernas (`manos` encarece los brazos) |
| I3 | Un pie no suelta la pared hasta que el otro carga |
| I4 | Mano que sostiene: elegir el camino del codo en el clip entero, no cuadro a cuadro (`camino_de_codos`). Giro > 40° por cuadro = salto |
| I5 | Las puntas del clip no se mueven: ahí empalman esperas y cadenas |

## 6. Gesto (`REPERTORIO=magia`)

| Id | Regla |
|---|---|
| G1 | Se declara adónde va la palma y hacia dónde mira; los ángulos los resuelve el cálculo |
| G2 | Cargar es ir hacia el lado contrario |
| G3 | Lo que se suelta se sostiene ≥ 0,12 s (`sigue`) |
| G4 | La cara mira al blanco aunque gire el pecho |
| G5 | Gesto en el lugar: `Root` quieto (`quieto`) |

## 7. Arma

### Común

| Id | Regla | Medida |
|---|---|---|
| A1 | Masa, centro y radio de giro en `simulacion/armas.toml`; las manos tienen tope de fuerza | `con`, `fuerza_de_manos` |
| A2 | Orden: pies y cadera, pecho, manos, hoja | |
| A3 | Un tajo ocurre en un plano, con el filo delante mientras corta y la hoja atrasada | `tools/cuerpo/medir_tajo.py` (combat-godot): pecho 60 a 160°, manos 1,0 a 1,8 m |
| A4 | Un solo filo, del lado de los nudillos: medirlo con signo | |
| A5 | La punta recorre más que la mitad de la hoja: las manos frenan al pegar | razón 1 a 2 |
| A6 | Se pega plantado: la cadera no rebota y el final se sostiene 0,5 s | `medir_firmeza.py` |
| A7 | La pierna de atrás es el puntal | |
| A8 | No pedir una velocidad que el cuerpo no da: arruina codos y filo | |
| A9 | `exagera` pide tono (base, carga, giro); no se tocan poses | 1,5 |

### Espada larga (`espada/`, 117 clips)

| Id | Regla |
|---|---|
| A20 | Base de pies 1,0 a 1,26 largos de pierna; cadera al 57 a 66 % de su altura |
| A21 | La espada cuelga de `Weapon`, hijo de la mano derecha; el puño rueda ≤ 60° y el mango bascula ≤ 45° |
| A22 | Muñeca = flexión y desviación por separado |
| A23 | El filo manda sólo al cortar; los tajos bajan en diagonal |
| A24 | Lo que el brazo no puede se corrige en pecho y puño (`acomodar`), sin achicar el arco (`firme`) |
| A25 | Codos y hombros abiertos; paga la muñeca (`abre`, `suelta = .2`). `revisar_cuerpo.py` la marca a propósito |
| A26 | Estocada: hoja ya apuntando, pomo atrás, pecho a 95° que se desenrolla; la punta queda en la línea |
| A27 | Guardia: pie de delante al rival, el de atrás de lado. `guard-pass` cambia de guardia, `guard-step` no |
| A28 | En un paso, un pie sale cuando el otro ya pisó |
| A29 | Un golpe que avanza con la derecha termina con la derecha delante (`lead-right`) |
| A30 | Encadenar: usar el clip aprobado y resolver sólo entrada o salida (`disolver`, 14 cuadros). Nunca volver a resolverlo |

Congelados: `espada/slashes/` y `espada/uppercuts/` (vale el `.blend`). Resolver: `espada/serie.py -- <módulo> [ficha…]`. Ver: `espada/ver.sh`, `espada/tiras.py`. Publicar: `espada/empaquetar.py`.

### Espada heroica (`heroica.py`, `sora.py`)

| Id | Regla |
|---|---|
| A40 | Encogerse en ~0,1 s y sostener: se lee la espera |
| A41 | Cortar en 2 a 4 cuadros; la hoja se alarga ≤ 1,32× |
| A42 | La cadera cambia de altura en cada golpe |
| A43 | Pose final 0,2 a 0,4 s, brazo libre al lado contrario |
| A44 | Goblin: pies a dos anchos de hombros, cadera al 60 %; espalda en C que se invierte al cargar |
| A45 | Los pies van antes que la espada; un golpe empieza donde termina el anterior (`sigue`, `tras`) |
| A46 | Hojas en lados opuestos: clave intermedia por delante del cuerpo |
| A47 | La rodilla se orienta con el giro mínimo desde la pierna colgando (`con_la_pierna`) |

Resolver: `serie_heroica.py -- k/5` o `-- =sora k/8`. Publicar: `empaquetar_heroica.py [sora]`.

El taller entrega movimiento; el recorte, las fases y el ritmo se afinan en el panel **Combate** del juego.

## 8. Proceso

| Id | Regla |
|---|---|
| P1 | Mirar el render antes de proponer una causa; medir lo exportado, no el `.blend` |
| P2 | Medir velocidad del pie y de la cadera, cambio de rodilla y alcance |
| P3 | Una hipótesis por vez, medida antes y después |
| P4 | Primero la técnica en palabras (qué apoya, quién hace fuerza, orden); después 4 a 6 poses clave; después resolver |
| P5 | 2 o 3 variantes por ronda y tope de 3 rondas. Si no sale, mostrar qué lo impide |
| P6 | «Un poco» es poco: dosis chicas |
| P7 | Partir de lo aprobado; de cero el solucionador inventa otro movimiento |
| P8 | Corregir la regla, no el clip. Si una regla no se alcanza, buscar qué la impide; no subir el peso ni aflojar el umbral |
| P9 | El examen descarta, el ojo aprueba: mirar de costado y de espalda |
| P10 | Los datos humanos son una vara, no un reemplazo: gana el estilo exagerado |
| P11 | Al adoptar: proteger los clips que heredan (`jog-back`, costados), regenerar dos veces y comparar; lo ajeno queda idéntico |
| P12 | Al borrar variantes, por nombre exacto: un prefijo atrapa otros clips |
| P13 | Una captura de Godot con la ventana oculta no prueba nada (`DisplayServer.window_can_draw()`) |

Variante para comparar: `hornear(clip, into="<variante>-loop")`, sumarla a `FIRST_CLIPS` (`clip_viewer.gd`) y a `GOBLIN_LOOPS` (`reference_timing.py`).

## 9. Antipatrones (probados)

| No | Porque |
|---|---|
| Datos humanos promediados como caminata | correcta y sin estilo |
| Adelantar el despegue del pie de atrás, o el talón al 45 % | la rodilla se dobla antes: la pierna vuela |
| `trail` al caminar | la pierna cuelga atrás; es para correr |
| Curva suave (`sstep`) en el talón al despegar | llega quieto: no empuja |
| Subir la punta de golpe, o en el 30 % del vuelo | tirón de 58 mm, o raspa |
| Repartir la bajada de la pelvis alrededor del contacto | la rodilla salta más |
| Un deslizador por número (~30) | se rompe el movimiento |
| Quitar el rebote del trote, o alargar su paso | queda sin vida |
| Talón en la carrera | el juego detecta la pisada un cuadro tarde |
| Strafe con piernas cruzadas, arrastradas o con zancada entera | deforma y se ve forzado |
| Cambio de lado como clip que no se puede cortar | se traba al apretar A y D |
| Bajar la cadera para alcanzar el pie en el aire | los pies no se despegan |
| Pivote con el pie plano o con el cuerpo quieto al salir | la rodilla se rompe |
| Medir roce con líneas de tobillo a punta | 6 cm falsos: medir la malla |
| Pies más abiertos y mano sin cruzar en la locomoción del goblin | rechazado, no reintentar |

## 10. Biblioteca

Una por cuerpo en `personajes/<cuerpo>/biblioteca/` (`index.html`, `manifest.json`). La rehace `generador/biblioteca.sh` desde `export/`, que es la fuente (`clips/LEEME.md`).

| Cuerpo | Clips | En git |
|---|---|---|
| Goblin | 243 | no |
| Humano | 182 | no |
| Orca | 64 | sí |

- Un clip nuevo se clasifica en `generador/categorias.toml`; si no calza, la corrida se detiene.
- `issues` en el manifiesto = qué afinar primero. `group` = función del golpe (`attack-light`, `attack-area`…).

## 11. Pendiente

- `walk`: 19° de rodilla por cuadro al soltarse (`swing_hold`).
- Giros trotando y corriendo: 27° y 36° por cuadro; pide un giro más largo.
- Hombro con el brazo arriba: reposo a ~45°, anillos del deltoides al pecho, después correctivos.
- `arriba = "Left"` cortando desde la derecha: sin resolver. `juez.py` pesa toda arma con 1 kg.
- Rumbo: parkour jugable → transiciones con inercia → combate y magia por capas → motion matching sólo si hace falta.
