#!/usr/bin/env bash
# V6 M5: Saturn Entry Hills vertical slice in Ymir (emulator evidence only).
# Does not modify the classic or Adventure layouts. Evidence stays local
# unless --publish is given.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -m unittest tests.test_jade_entry_hills -v
export XTREME_STAGE_LAYOUT=entry_hills
PUBLISH=(--no-publish)
[[ "${1:-}" == "--publish" ]] && PUBLISH=()
echo "[entry-hills] Ymir submissions/s and XFP1 p95 are emulator diagnostics, NOT display FPS."
python3 scripts/qualify-ymir.py --require-sonic "${PUBLISH[@]}" \
  --case idle --case jump_in_place --case hud_pages --case entry_run
