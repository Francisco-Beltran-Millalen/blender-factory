# Corregir animaciones a mano

El panel **Corregir** convierte un clip en unas 10 poses que se corrigen con diecinueve manijas. Lo aprobado pasa a ser el clip oficial (`clips/LEEME.md`).

Hoy abre `personajes/humano/humano_longsword.blend`: el cuerpo humano, su espada y sus 117 clips de espada larga.

## Abrir

```sh
animation/corrector/abrir.sh
```

No instala nada. En la vista 3D: tecla **N**, pestaña **Corregir**. Ahí están tus tres correcciones de `longsword-slash-right`.

## El dibujo del cuerpo

Abajo a la derecha de la vista 3D, junto al panel. **Un clic elige la parte**; `Mayús` + clic agrega otra. Después `G` mueve y `R` gira, o las flechas.

- Está visto de espaldas, como en el juego: su derecha es la derecha de la pantalla.
- Cada parte tiene el color de su manija. Al pasar el mouse dice su nombre y su atajo.
- La punta del hombro elige el hombro, el brazo elige el codo, la rótula elige la rodilla y el resto de la pierna elige el pie. La espada tiene cuatro partes: hoja, *Punta*, *Filo* (el anillo) y *Puño* (el pomo). La *Muñeca* es la banda junto a la mano derecha.
- En *Cuerpo* se esconde o se cambia de tamaño. Si no aparece, mira que estén puestos los *Gizmos* de la vista 3D.

## Corregir

1. **Elige el golpe** en el buscador: aparece en pantalla. Debajo está su nombre y sus versiones: *Original*, *Mano*, *Mano-2*… Un clic muestra
   cada una y la marcada es la que ves. *Ir a una corrección mía* salta a las que ya hiciste, de cualquier golpe.
   *Nueva corrección desde el original* hace una copia; el original no cambia. *Poses*: menos es más fácil, más se parece más al original.
   *Acción* separa el golpe en los clips que recibe el juego: *Telegraph* (avisa), *Strike* (pega) y *Recovery* (vuelve a la guardia). Al elegir
   una, la lista, la línea de tiempo y la cámara lenta muestran sólo ésa. La pose que comparten dos acciones es una sola: si la cambias, siguen calzando.
2. **Elige una pose** de la lista: un clic te lleva a ella, doble clic le cambia el nombre. Trabaja siempre parado en una pose, no entre dos.
3. **Elige una parte en el dibujo:** `G` mueve, `R` gira. Se guarda sola en la pose. `Ctrl+Z` deshace.
4. **Cambia el ritmo** con los segundos de cada pose. Con *Correr también las siguientes*, el resto se desplaza igual.
5. **Detalles pequeños, sin el mouse** (abajo).
6. *Recorrido de la punta* dibuja el arco. *Revisar* avisa si una mano no llega, si no rodea el mango o si un pie se hunde.
7. **Mirar en el duelo** abre el visor de duelo-godot en cámara lenta: 0 es el golpe actual, 1 el tuyo a tu ritmo, 2 el tuyo con el ritmo del juego. Es un borrador: el clip oficial no cambia.
8. **Aprobar** reemplaza el clip oficial, con su nombre de siempre, y guarda sus tres acciones por separado en `clips/oficial/`. Para volver atrás: `clips/clips.py restaurar humano <clip>`.
9. Guarda el archivo con `Ctrl+S`: ni *Mirar* ni *Aprobar* lo guardan.

| Manija | Arrastra |
|---|---|
| Cadera | Todo menos los pies |
| Pecho | Brazos y espada. Sólo gira |
| Espada | Las dos manos |
| Punta | Adónde apunta la espada. El puño queda quieto. Sólo `G` |
| Puño | Dónde está el mango. La espada sigue apuntando al mismo sitio. Sólo `G` |
| Filo | La hoja gira sobre sí misma. Sólo `R` |
| Muñeca | La espada, que gira en la muñeca derecha. El brazo queda quieto. Sólo `R` |
| Mano izquierda, mano derecha | Sólo esa mano: gira o se corre por el puño. La espada queda quieta |
| Codos | Hacia dónde apunta cada codo. Las manos no se mueven. Sólo `G` |
| Hombros | La clavícula: sube, baja, adelanta o atrasa el hombro. La mano no se mueve. Sólo `G` |
| Rodillas | Hacia dónde apunta cada rodilla. El pie no se mueve. Sólo `G` |
| Cuello | Se dobla o gira y se lleva la cabeza. Sólo `R` |
| Cabeza | Sólo la cabeza. Sólo `R` |
| Pies | Cada pierna |

## Sin el mouse

Con el puntero sobre la vista 3D:

| Tecla | Hace |
|---|---|
| `Alt` + `1`…`0` | Elige una manija; el número sale en el dibujo y en *Lista de partes y atajos* |
| `Alt` + `Mayús` + `1` `2` `3` `4` | Punta, Puño, Filo y Muñeca |
| `Alt` + `Mayús` + `5` `6` `7` `8` `9` | Cuello, hombro izquierdo, hombro derecho, rodilla izquierda y rodilla derecha |
| `Alt` + `V` | Cámara lenta: empieza y para |
| `↑` `↓` | Pasa a la pose siguiente o anterior |
| `Alt` + flechas | Mueve 1 cm, según se ve en pantalla |
| `Ctrl` + flechas | Gira 3°: `←` `→` en el plano de la pantalla, `↑` `↓` hacia adentro o afuera |
| con `Re Pág` / `Av Pág` | Mueve lejos o cerca; gira sobre la vertical |
| con `Mayús` además | La quinta parte: 2 mm, 0,6° |
| `Alt` + `M` | La mano elegida (o las dos) vuelve a empuñar: la palma toca el mango y los dedos lo rodean |

Las teclas se cambian en *Preferencias > Mapa de teclas*, buscando «golpes». El tamaño del paso se cambia en el panel. Los mismos ajustes están como botones. Entre dos poses, un ajuste crea una pose nueva ahí.

## Las pruebas

La sección *Pruebas* muestra varios clips seguidos en una sola acción, para juzgar la unión entre ellos. Las hace `generador/unir.py`. Debajo salen los clips
que la componen, con sus cuadros: un clic abre el clip (o su corrección, con lápiz), y es ahí donde se corrige. No van al juego.

## Las tentativas

En un cuerpo que trae estados (`export/<cuerpo>_states.json`), la sección *Tentativas* lista los clips que el juego usa y todavía nadie aprobó:

```sh
animation/corrector/abrir.sh personajes/goblin/goblin_trote.blend
```

- Un clic muestra el clip: su corrección si tiene (lápiz), o el original. Para tocar un original, *Nueva corrección desde el original*.
- Sale **uno por par**. Su espejo (el otro lado o, si no tiene lado, el otro pie, `-r`) toma la misma corrección al exportar. Un ciclo en espejo se
  corre medio ciclo, para que pise en la misma fase que los demás.
- La casilla anota que ya lo miraste; *Siguiente sin revisar* va al que falta. No aprueba ni cambia el juego: eso es `clips/clips.py estado`.
- Si una rodilla se apartara más de 4 cm entre dos poses, la corrección trae más poses que las pedidas.
- En las curvas (`jog-arc-…`) el camino dobla: al tocar la primera pose, la última la sigue girada.
- *Llevar al taller de Godot* exporta la corrección que estás viendo.

## Cámara lenta

`Alt` + `V`, o el botón del panel, con un clip corregido u original. Va a 100, 50, 25 o 10 % y usa cuadros intermedios, así que se ve continua. *Sólo alrededor de esta pose* repite de la pose anterior a la siguiente. Al mover una manija o tocar un botón, para en un cuadro entero. El visor del juego sigue siendo el que muestra la física.

## Si da tirones

Mover una manija entre dos poses deja un retoque suelto en ese cuadro. Muchos seguidos hacen que la espada tiemble. El panel los avisa: *Copia limpia* hace otra corrección sólo con las poses de la lista. Si un retoque valía la pena, antes ve a ese cuadro y pulsa *Pose nueva aquí*.

## Suavizar

*Suavizar (copia)* repasa la corrección entera y deja otra, con unas 14 poses: quita los tirones, clava los pies mientras apoyan y acerca la espada si una mano no llega. Incluye los retoques sueltos. **Un frenazo en seco de la espada se respeta:** queda en su cuadro y su lugar, con el nombre *Frena*. *Fuerza* más alta la deja más pareja y más lejos de la tuya.

## Borrar cuadros

Lleva la animación al cuadro que quieras (`←` `→`) y pulsa en el panel:

- **Empezar aquí:** borra lo anterior. **Terminar aquí:** borra lo que sigue.
- **Borrar desde aquí:** quita los cuadros siguientes, los que digas. El cuerpo pasa seguido de la pose anterior a la próxima. Sirve para acortar una pausa.

No deja borrar *Sale el corte* ni *Fin del corte*: el juego las necesita. Si el golpe ya no parte de la guardia, el juego une las dos posturas en 0,12 s (`fade_seconds` de su `MoveDef`): mira en el visor que no dé un tirón.

## En qué fijarse

Corrige en este orden, y mira el resultado después de cada paso:

1. **Carga y fin del corte.** Son las dos poses que se leen. Que se entiendan quietas.
2. **Cadera y pecho primero, espada después.** El cuerpo arranca y la hoja lo sigue.
3. **Arco.** La punta dibuja una curva limpia, sin esquinas. Puntos juntos = lento; separados = rápido.
4. **Ritmo.** Carga con tiempo, corte en pocos cuadros, y una pausa corta al final para que pese.
5. **Pies.** El que apoya no se mueve.

Corte de derecha de hoy: la hoja casi se para entre 0,28 y 0,40 s, el pecho gira 126° en 0,13 s y las manos pasan sobre la cara. Empieza por ahí.

## Ayudas

- [Poses clave en Blender](https://docs.blender.org/manual/en/dev/animation/armatures/posing/editing/pose_library.html): guardar una pose y reusarla.
- [Mecánica del corte](https://science-and-fiction.org/swordfighting/cuts.html) y [cortes rectos](https://swordfight.uk/straight-cuts/).
- [Animar golpes de espada para juegos](https://mocaponline.com/blogs/mocap-news/sword-melee-animation-guide) y [consejos de un animador de God of War](https://80.lv/articles/tips-on-weapon-attack-animation-from-god-of-war-animator).
- Cómo se hizo el addon: [guía de interfaz para addons](https://jlampel.github.io/blender_add-on_guidelines/03_interface.html), [Gizmo](https://docs.blender.org/api/5.1/bpy.types.Gizmo.html) y un [selector de cuerpo comercial](https://www.strayspark.studio/docs/animation-picker) de referencia.
- Videos de espada larga, sólo para mirar: `animation/referencias/videos/espada/`.

## Otras animaciones

Sirve para los 117 clips, no sólo para los golpes.

- **Clips que se repiten** (`-loop`): la corrección se llama `<clip>-mano-loop`. Con las teclas o *Pose nueva*, tocar una punta del ciclo toca la otra; con el mouse, el panel avisa si quedó abierto y *Cerrar el ciclo* lo arregla.
- **Clips que giran** (`guard-turn`, `step-cross`, `step-triangle`): el giro sigue en `Root`, en la ayuda `rumbo`.
- **Un cuerpo sin espada**: ver *El goblin*. Faltan manijas de orejas, cola y dedos del pie: hoy siguen como en el original.
- `generador/a_mano.py` queda sólo para `walk-loop` del goblin, hasta pasarlo al corrector. No sumarle clips.

## El goblin

```sh
corrector/abrir.sh personajes/goblin/goblin_trote.blend
```

Lo arma `generador/trote.py`: giros al trotar y trote de costado. Cambia esto:

- No hay manijas de espada. Cada mano se mueve sola y cuelga del pecho.
- El cuerpo avanza de verdad y la vista va con él (para soltarla: tecla `N`, *View*, *View Lock*). Un pie apoyado queda quieto aunque muevas la cadera.
- Para mover un pie que apoya, muévelo igual en todas las poses en que está en el suelo, o resbala.
- En un ciclo, la última pose es la primera corrida todo el camino: tocar una toca la otra.
- **Llevar al taller de Godot** reemplaza a *Mirar* y *Aprobar*: esa corrección pasa a ser la de su clip y el laboratorio de movimiento la recibe. Guarda después con `Ctrl+S`. Una transición sin corrección propia sale en espejo de la del otro lado.
- **Suavizar (copia)** alisa sólo lo que cambiaste respecto del original: conserva tus poses casi enteras, hace que entren y salgan de a poco, clava el pie que apoya y no deja que el otro se hunda. Una pose sin tocar entre dos corregidas cuenta como olvido y pasa de largo. Pide que la corrección dure lo mismo que el original. Las orejas las calcula solo: se atrasan según el giro que le hayas sumado a la cabeza (`motor/orejas.py`). Si cambias la cabeza, vuelve a suavizar para que la sigan.
- Un giro ya unido a un trote corregido guarda en `une` el nombre de esa versión: *Suavizar* compara con ella y respeta sus puntas. No borres esa versión mientras sigas corrigiendo, o las puntas vuelven al trote original. Las que empiezan con `base-` son copias quietas para eso mismo: así se puede corregir encima de una versión, y que dure distinto que el original.
- No tiene *Recorrido de la punta*.

## Por dentro

| Archivo | Rol |
|---|---|
| `corregir_animaciones/` | El addon (abajo) |
| `traer.py` | Arma el `.blend` desde `export/` y `modelo/`. Con `-- --pisar` borra las correcciones que tenga |
| `pistas.py` | De la pose de Blender al clip: recorrido en `Root`, huesos correctivos y marcas |
| `visor_duelo.py`, `visor_duelo.sh` | Mirar borradores en duelo-godot. Lo único propio de un juego |
| `probar.py` | Pruebas: `blender -b personajes/humano/humano_longsword.blend --python-exit-code 1 --python corrector/probar.py` |
| `probar_goblin.py` | Lo mismo para un cuerpo sin espada. El comando está en el archivo |
| `probar_interfaz.py` | Pruebas de clics y teclas en una pantalla virtual. El comando está en el archivo |
| `work/` | Borradores y respaldos. Fuera de git |

El addon tiene dos mitades. `interfaz/` llama a `motor/`; nunca al revés.

| `motor/`: sin botones, sirve sin ventana | `interfaz/`: lo que se ve |
|---|---|
| `manijas.py`: qué manijas hay. Lo propio de este cuerpo está aquí | `cuerpo.py`: las formas del dibujo, sólo medidas |
| `armar.py`: las pone en el esqueleto | `selector.py`: pinta el cuerpo y recibe los clics |
| `curvas.py`: leer y escribir curvas | `paneles.py`: la pestaña, una sección por paso |
| `poses.py`: cambiar y revisar una corrección | `botones_*.py`: clip, poses y manijas |
| `convertir.py`: de clip a pocas poses | `atajos.py`: el teclado |
| `agarre.py`: las manos en el mango y los dedos cerrados | |
| `suavizar.py`, `suavizar_libre.py` (sin espada), `camara_lenta.py`, `envio.py` | `propiedades.py`: lo que se guarda en el `.blend` |
| `al_dia.py`: actualiza archivos viejos | `estado.py`: qué hay en pantalla |

Para agregar una manija: una línea en `VISIBLES` y en `AYUDA`, su atajo en `atajos.py` y su forma en `cuerpo.PARTES`.

Para sacar los borradores del duelo: borrarlos de `work/borradores/`, correr `clips/clips.py enviar duelo-longsword --si` y borrar sus fichas de `data/trials/`. Cierra el editor de Godot antes de *Mirar*. Si no abre, mira `work/import.log` y `work/visor.log`.
