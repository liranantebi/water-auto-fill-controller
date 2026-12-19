#!/bin/bash
# Build the old (first commit) and current control logic for this computer, then:
#   ./run.sh         run the pass/fail tests on the current main.yaml
#   ./run.sh old     run the same tests on the old logic (known bugs: some MUST fail)
#   ./run.sh replay  print old/new event logs side by side
# Needs ESPHome:  ESPHOME=/path/to/esphome ./run.sh     (tested with 2026.12.1)
set -euo pipefail
cd "$(dirname "$0")"
ESPHOME="${ESPHOME:-esphome}"
OLD_REV="${OLD_REV:-bb6a277}"
B="$PWD/.esphome"              # build output, ignored by git
mkdir -p "$B/sim_old" "$B/sim_new" results
git show "$OLD_REV:main.yaml" > "$B/old.yaml"
python3 make_sim.py "$B/old.yaml" "$B/sim_old/sim.yaml" simold
python3 make_sim.py ../main.yaml "$B/sim_new/sim.yaml" simnew
for v in old new; do
  cp sim.h "$B/sim_$v/"
  (cd "$B/sim_$v" && "$ESPHOME" compile sim.yaml > compile.log 2>&1) || { tail -30 "$B/sim_$v/compile.log"; exit 1; }
done
case "${1:-new}" in
  replay)  python3 run_scenarios.py "$B" | tee results/latest.txt ;;
  old|new) SIM_BUILD="$B" SIM_VARIANT="${1:-new}" python3 -m unittest -v test_logic ;;
  *) echo "usage: $0 [new|old|replay]"; exit 2 ;;
esac
