# Animaciones de referencia

Sirven para medir (zancada, cadencia, apertura de piernas, fase de brazos) y
comparar con lo que genera el modelo. No se copian al juego tal cual.

Los archivos de esta carpeta no van a git porque pesan; este README es el
registro de qué hay, de dónde salió y con qué licencia. Al bajar algo nuevo,
anotarlo aquí con la dirección, la fecha y la licencia leída en la fuente.

## Lo que hay

| Carpeta | Autor | Licencia | Contenido |
|---|---|---|---|
| `Universal Animation Library[Standard]` | Quaternius | CC0 1.0 (dominio público; `License.txt` dentro) | Biblioteca de animaciones sobre un maniquí humanoide, en `.glb` y `.fbx`, con y sin root motion |
| `Universal Animation Library 2[Standard]` | Quaternius | CC0 1.0 (`License.txt` dentro) | Segunda biblioteca, mismo esqueleto; incluye el maniquí femenino en `.blend` |
| `Kevin Iglesias Human Animations 2.0 FREE` | Kevin Iglesias | Standard Asset Store EULA, según el PDF de cada paquete (leído el 17-dic-2026): uso comercial sin regalías, sin reventa, sin atribución obligatoria. La web (keviniglesias.com/#license) no publica más detalle. No subir estos archivos a un repositorio público | Paquetes gratis Melee, Archer, Crafting, Dance, Throwing y Spellcasting juntos (17-dic-2026), FBX sobre un esqueleto de 56 huesos con raíz `B-root` y huesos de arma `B-handProp.L/R`. A dos manos: `Animations/Male/Combat/2H/HumanM@Attack2H01.fbx` (1,6 s) y `HumanM@CombatIdle2H01.fbx` (1,33 s, ciclo) |
| `Reznick 2021 continuously varying locomotion` | E. Reznick, K. Embry, R. Neuman, E. Bolívar, N. Fey, R. Gregg | CC0 (licencia del artículo en Figshare, leída el 11-dic-2026) | `Normalized.mat` (1,5 GB, Figshare 10.6084/m9.figshare.14558184, bajado de https://ndownloader.figshare.com/files/28998063): ángulos de cadera, rodilla, tobillo, pelvis y pie, y marcadores, de 10 personas en cinta, cada zancada normalizada de talón a talón; caminar a 0,8, 1 y 1,2 m/s (plano y en pendiente) y correr a 1,8–2,4 m/s. `README.pdf` describe la estructura. Artículo: Scientific Data 8 (2021), doi 10.1038/s41597-021-01057-9 |

Ningún clip exportado sale de los archivos de Kevin Iglesias: sólo se miden (duraciones, ángulos medios en
`reference_timing.py`). Desde el 18-dic-2026 la espada a dos manos se arma con poses clave nuestras, porque los clips
derivados de esos archivos no se podían publicar.

Las acciones `ref_idle`, `ref_walk`, `ref_jog` y `ref_run` que trae el `.blend`
del goblin se usaron para calibrar el modelo de marcha.

## Videos (`videos/espada/`)

Bajados el 24-dic-2026, con subtítulos y ficha. Licencia estándar de YouTube: sólo se miran para armar poses
propias, no se publican ni se copian al juego.

| Video | Canal | Para qué sirvió |
|---|---|---|
| [Longsword Solo Flow for Beginners](https://www.youtube.com/watch?v=WeaCDGdYc2M) | HEMATICS | guardias, tajos encadenados y pasos que los acompañan |
| [Schwertkampf lernen: Die richtige Distanz halten](https://www.youtube.com/watch?v=3qnu5s0X9D0) | HEMATICS | distancia: avanzar, retroceder, paradas y contragolpes |
| [Footwork for Sword Fighting, and How to Practice it](https://www.youtube.com/watch?v=H2l7nOAJcwI) | Skallagrim | pasos: avanzar, pasar, juntar, triángulo, cruzar y girar |
| [Análisis del combate de Sora en Kingdom Hearts](https://www.youtube.com/watch?v=TNOvb3lg_RI) | Bio-Roxas | combate exagerado: encogerse, corte de 2 a 4 cuadros, pose sostenida, combo aéreo. Sólo se miró; los clips se hicieron desde cero |

## Candidatas para bajar

Anotadas de memoria: la licencia hay que confirmarla en la fuente antes de
descargar, y sólo entonces pasan a la tabla de arriba.

- **CMU Graphics Lab Motion Capture Database**: captura de movimiento humana
  muy amplia (caminar, correr, saltos, giros). Uso libre, también comercial.
- **100STYLE**: locomoción en cien estilos distintos; útil para ver qué cambia
  entre un estilo y otro. Creo que es CC BY 4.0.
- **Bandai Namco Research Motion Dataset** y **LAFAN1 (Ubisoft)**: buena
  calidad, pero su licencia no permite uso comercial ni derivados. Servirían
  sólo para mirar y medir, no para derivar animaciones del juego.
- **Mixamo**: gratis de usar en juegos, pero no es abierta y no se puede
  redistribuir; no va en un repositorio.

## Láminas (`poses_espada_larga/`)

| Qué | Origen | Licencia | Para qué |
|---|---|---|---|
| Joachim Meyer, *Kunst des Fechtens*, 1570: láminas A a O de espada larga | [Wiktenauer](https://wiktenauer.com/wiki/Joachim_Meyer), `Meyer_1570_Sword_*.png`, bajadas el 30-dic-2026 y achicadas a 1400 px | Obra de 1570, en dominio público; no se confirmó la licencia de los escaneos | Poses clave: base ancha y baja, guardias alta y de hombro, final de cada tajo |
