"""Golpes encadenados de la espada a dos manos. Se ejecuta dentro de `espada_2h.py` (comparte `fundir`,
`mezclar_espadas`, `con_espada`...) y `armar` llama a `transiciones` al final.

Si el jugador hace clic durante un golpe, el golpe termina completo y en vez de volver a la guardia pasa a
una animación de transición hacia el siguiente golpe, en la dirección del mouse al hacer clic. No hay referencias de
encadenados a dos manos: se inventan uniendo las poses que ya existen.

- transición: `nombre_cadena(desde, hacia)` va del último cuadro del golpe de `desde` (el fin de su `release`) a la
  espada alzada de `hacia` (el último cuadro de su `windup`), en lo que dura la carga de `hacia`. El cuerpo y la espada
  se funden juntos y las manos se vuelven a poner en el mango en cada cuadro. Para el juego hace de `windup` del golpe
  encadenado: después siguen `hold`, `release` y `recover` de `hacia` como siempre. Los pares de `hechas` no salen de
  aquí: los tajos de cuerpo entero de un lado al otro traen su propia cadena (`espada_2h_tajo.py`). Entre posturas de
  pies distintas los pies se funden y resbalan (20-dic: pendiente).
"""


def transiciones(rig, extremos, agarre, hechas):
    informe = {}
    for desde, (fin_cuerpo, fin_espada, _, _, _) in extremos.items():
        for hacia, (_, _, alzada_cuerpo, alzada_espada, cuadros) in extremos.items():
            if (desde, hacia) in hechas:
                continue
            cuerpos, espadas = [], []
            for i in range(cuadros + 1):
                w = L["sstep"](i / cuadros)
                cuerpos.append(fundir(fin_cuerpo, alzada_cuerpo, w))
                espadas.append(mezclar_espadas(fin_espada, alzada_espada, w))
            _, falta = con_espada(rig, cuerpos, agarre, espadas, con_claviculas=True)
            nombre = nombre_cadena(desde, hacia)
            U["escribir"](rig, nombre, cuerpos)
            informe[nombre] = falta
    return informe
