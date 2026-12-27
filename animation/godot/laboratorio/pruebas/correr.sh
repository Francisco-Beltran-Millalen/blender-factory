#!/usr/bin/env bash
# Corre las pruebas del laboratorio: primero las de GUT (rápidas), después los
# ensayos, todos a la vez. Uso: correr.sh [ensayo...]  (sin nombres: todos;
# con nombres, por ejemplo «jump turn», sólo esos ensayos y sin GUT).
set -uo pipefail

godot_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
logs="$(mktemp -d)"
cd "$godot_dir"

if [[ $# -eq 0 ]]; then
	tests="$(ls laboratorio/pruebas/test_*.gd | sed 's|^|res://|' | paste -sd,)"
	if godot --headless --path . -s addons/gut/gut_cmdln.gd -gtest="$tests" -gexit >"$logs/gut.log" 2>&1 \
		&& ! grep -q "Failed to load script" "$logs/gut.log"; then
		echo "PASS gut ($(grep -m1 'Passing Tests' "$logs/gut.log" | awk '{print $3}') pruebas)" | tee "$logs/gut.result"
	else
		echo "FAIL gut" | tee "$logs/gut.result"
	fi
	mapfile -t trials < <(ls laboratorio/pruebas/*trial.gd)
else
	trials=()
	for name in "$@"; do trials+=("laboratorio/pruebas/${name%_trial}_trial.gd"); done
fi

for trial in "${trials[@]}"; do
	name="$(basename "$trial" .gd)"
	( start=$SECONDS
	  if godot --headless --path . -s "$trial" >"$logs/$name.log" 2>&1; then result=PASS; else result=FAIL; fi
	  echo "$result $name ($((SECONDS - start)) s)" | tee "$logs/$name.result" ) &
done
wait
echo "registros: $logs"
! grep -qs FAIL "$logs"/*.result
