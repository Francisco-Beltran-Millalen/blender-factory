#!/bin/bash
# Resuelve varias fichas de `parkour/` a la vez: repertorio.sh [nombres]. Sin nombres, todas.
cd "$(dirname "$0")/.."
export REPERTORIO=${REPERTORIO:-parkour} OMP_NUM_THREADS=1 PROCESOS=${PROCESOS:-3}
[ $# -eq 0 ] && set -- $(cd simulacion/$REPERTORIO; ls *.toml | sed 's/\.toml//')
mkdir -p simulacion/work/$REPERTORIO
printf '%s\n' "$@" | xargs -P 6 -I{} sh -c '${PY:-simulacion/.venv/bin/python} -W ignore simulacion/parkour.py simulacion/$REPERTORIO/{}.toml > simulacion/work/$REPERTORIO/{}.log 2>&1'
for n in "$@"; do grep -v "^costo" simulacion/work/$REPERTORIO/$n.log | tail -12; done
