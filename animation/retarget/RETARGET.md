# Retarget: llevar la biblioteca a otro cuerpo

Fuente: `personajes/goblin/biblioteca`. Los ids **T** son reglas; los defectos se corrigen en la regla o en el clip original, nunca en el clip llevado.

## 1. Comandos

```
retarget/llevar.sh humano                                           # clips, muestra, glb y revisión (2 min)
SOLO="mantle slide" PARTE=_prueba retarget/llevar.sh humano parkour # algunos, sin pisar lo bueno
blender --gpu-backend opengl -b simulacion/work/humano_muestra.blend --python retarget/tiras.py -- carpeta mantle slide
# una raza de models/races
blender -b --factory-startup --python rig/montar_raza.py -- orca            # esqueleto, pesos y dedos (3 s)
blender -b --factory-startup --python retarget/llevar.py -- orca locomotion # 31 clips (8 s)
blender -b personajes/orca/orca.blend --python rig/muestra_raza.py -- locomotion personajes/orca/orca_muestra.blend
```

Una tanda (`PARTE`) se suma con `llevar.py -- --juntar`, que borra las partes: antes, copiar `<cuerpo>.blend` y `medidas.json`.

## 2. Contrato de un cuerpo

| Entrada | Contenido |
|---|---|
| Esqueleto | nombres y jerarquía de Godot; el reposo es libre |
| `cuerpos.toml` | dónde está el pulgar, largo de la mano, suela, piezas |
| `personajes/<raza>/esqueleto.toml` | articulaciones; `[manos]` y `[pulgar]` para los dedos |

Orden: ficha → `llevar.sh` → `medidas.json` → tiras → muestra.

## 3. Reglas

| Id | Regla |
|---|---|
| T1 | Medir ambos cuerpos antes. No hay escala única (humano / goblin: pierna 1,35; muslo 1,56; pantorrilla 1,23; brazo 1,22) |
| T2 | Copiar la orientación anatómica del miembro, no el ángulo del hueso |
| T3 | El mundo escala con la pierna; el arma, con el brazo |
| T4 | Cerca de una superficie manda el lugar; a más de 25 cm, los ángulos |
| T5 | Si un miembro no alcanza, se mueve la cadera, repartido en el tiempo |
| T6 | Una superficie sólo existe para lo que tiene enfrente |
| T7 | Cada punto se compara con su par (talón con talón) |
| T8 | Codo o rodilla casi rectos: manda la bisagra |
| T9 | Sólo la mano que sostiene desde arriba tiene prioridad sobre los pies |

## 4. Manos

| Capa | Dato | Archivo |
|---|---|---|
| Cuerpo | 15 huesos por mano | `manos.poner_dedos` (los encuentra en la malla) |
| Objeto | malla, eje y corte del mango | `armas.json` |
| Agarre | pose de los dedos | `agarres.json` |
| Regla | agarre por mano y categoría, y cuándo cambia | `agarres.toml` |

| Id | Regla |
|---|---|
| T20 | Sostener no es animación: el clip lleva la muñeca y el eje del arma |
| T21 | Un anillo de vértices = una articulación; nudillo a 1,2 veces la segunda falange |
| T22 | El mango cruza la palma cerca de los nudillos; cada dedo se dobla hasta tocar |
| T23 | El pulgar gira alrededor del largo de la mano, no hacia la palma |
| T24 | La otra mano busca el mismo mango; si no llega, adelanta el hombro |
| T25 | La mano apoyada se mide en 3 puntos con su grosor y va recta (`flat`) |

## 5. Razas (`rig/montar_raza.py`)

| Id | Regla |
|---|---|
| T30 | Esqueleto y pesos del goblin, deformado hueso por hueso; cada vértice copia el punto más cercano de su pedazo |
| T31 | Pesar la piel soldada y cortar los módulos después |
| T32 | Las ayudas (`HipFix`, `ArmpitFix`) conservan los ejes anatómicos; sólo se escala lo que corren |
| T33 | El faldón cuelga de 4 huesos propios (`*Tabard*`), no de los muslos |
| T34 | El eje de la palma sale de los dedos de la malla: 13° de error quiebran la mano en todos los clips |
| T35 | La locomoción de una raza no se escala: se genera (`ocho_direcciones.py`, `marcha.toml`) |

Lagarto (`rig/montar_lagarto.py`): una sola malla (`models/races/lizard.blend`), 6 huesos de cola y la mano
como un solo hueso (tiene cuatro dedos). Los clips llevados no traen cola: después de `llevar.py` se corre `rig/mover_cola.py` sobre
`lagarto.blend` (resorte desde la cadera, onda, suelo y piernas; no conoce los obstáculos).

```
blender -b --factory-startup --python rig/montar_lagarto.py
blender -b personajes/lagarto/lagarto_cuerpo.blend --python rig/construir_rig_control.py -- personajes/lagarto/lagarto_rig.blend
blender -b --factory-startup --python retarget/llevar.py -- lagarto locomotion parkour
blender -b personajes/lagarto/lagarto.blend --python rig/mover_cola.py
blender -b personajes/lagarto/lagarto.blend --python rig/muestra_raza.py -- parkour personajes/lagarto/lagarto_parkour.blend   # y `locomotion` -> lagarto_muestra.blend
```

## 6. Marcha propia: orca

Entrada `marcha.toml`; salida `orca_marcha.blend`, `marcha.json`, muestra. 64 clips: reposo, caminar, trotar y correr en 8 direcciones, 9 saltos
quieta y 30 en marcha. `-r` = misma dirección, despega el otro pie. Porte y saltos: `PLAYBOOK.md` §3.

- `Despeje` abre cada brazo lo justo para no entrar en la cadera.
- De costado corriendo: cadera girada 90°, torso al frente.
- `strafe_feet` corre el tobillo al revés al levantar el talón; compensado aquí, no en el goblin.
- Las perillas nuevas de `gait` son optativas: los 39 clips del goblin salen idénticos.
- Compartir: `generador/biblioteca.sh orca`.

## 7. Aceptación

Falta visible = suela hundida o pie que resbala > 1 cm; mano a > 2 cm de su contacto o del arma.

| Cuerpo | Clips | Resultado |
|---|---|---|
| Humano | 190 | 0 faltas visibles (141 copiando sólo ángulos). Rangos sin falta: magia 22, combate 19, movimiento 31, parkour 28 |
| Orca, marcha propia | 64 | pie ≤ 0,9 mm por cuadro, hundido ≤ 4,7 mm, uniones cerradas; 24 pasan un rango |
| Orca, parkour llevado | 62 | pie ≤ 1,3 cm; dedos hundidos hasta 11 cm en `handspring` y `cartwheel` |

## 8. Límites

- `ledge-climb` y `mantle` (humano): hombro, muñeca y tobillo pasan el rango.
- La cadera se corre 8 a 11 cm en `cartwheel`, `vault-spin`, `ledge-climb` y `handspring`.
- El meñique entra hasta 5 mm en el mango; los dedos cruzan el borde al llegar y soltar.
- Nadie revisa miembro contra cuerpo ni arma contra cuerpo. El arco no tiene cuerda.
- Obstáculos de medida fija piden *motion warping*.
- El goblin todavía no lleva dedos en su esqueleto. `armas.json` no está en la biblioteca.
