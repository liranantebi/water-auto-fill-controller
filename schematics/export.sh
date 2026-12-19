#!/bin/sh
# Run after editing water-auto-fill-controller.kicad_sch in KiCad: checks the wiring rules, then refreshes
# the PDF and SVG. Stops without exporting if the check finds an unconnected pin or other problem.
set -e
cd "$(dirname "$0")"
KICAD_CLI=${KICAD_CLI:-/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli}
SCH=water-auto-fill-controller.kicad_sch
REPORT=$(mktemp)
trap 'rm -f "$REPORT"' EXIT

if ! "$KICAD_CLI" sch erc --severity-all --exit-code-violations -o "$REPORT" "$SCH" >/dev/null 2>&1; then
  cat "$REPORT"
  echo "Wiring check failed, nothing exported." >&2
  exit 1
fi
"$KICAD_CLI" sch export pdf --no-background-color -o water-auto-fill-controller.pdf "$SCH" 2>/dev/null
"$KICAD_CLI" sch export svg -o . "$SCH" 2>/dev/null
