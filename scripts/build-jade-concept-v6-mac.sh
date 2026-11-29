#!/usr/bin/env bash
# Jade Gully concept V6: painting-warped layout + measured fidelity score.
# Offline Blender art only (Blender 5.2); the Saturn build is untouched.
#   bash scripts/build-jade-concept-v6-mac.sh               # all images
#   JADE_V4_QUICK=1 bash scripts/build-jade-concept-v6-mac.sh   # map/clean/score
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
python3 -m unittest tests.test_jade_concept_v4 tests.test_jade_concept_v5 tests.test_jade_route_audit \
  tests.test_jade_navigation_v5 tests.test_jade_concept_v6
python3 tools/warp_jade_concept_v6.py
MANIFEST="$ROOT/assets/levels/jade_gully_concept_v6.json"
python3 - "$MANIFEST" <<'PY'
import json, sys
sys.path.insert(0, '.')
from tools.validate_jade_concept_v4 import validate
from tools.compile_jade_navigation_v5 import compile_navigation
data = json.load(open(sys.argv[1]))
validate(data)
print('[jade v6] navigation', compile_navigation(data)['summary']['reachable_nodes_in_presentation_graph'], 'nodes')
PY
BLENDER="${BLENDER:-blender}"
"$BLENDER" --version | head -1
OUT="${JADE_V6_OUT:-$ROOT/build/jade-gully-concept-v6}"
JADE_MANIFEST="$MANIFEST" "$BLENDER" -b --factory-startup --python-exit-code 1 \
  --python tools/create_jade_gully_concept_v4.py -- "$OUT"
python3 -c "import json,sys; s=json.load(open(sys.argv[1])); print('[jade v6] score', json.dumps({k: s[k] for k in ('area_weighted_iou','dominant_class_agreement','keypoint_rms_pct_width','gates')}))" "$OUT/concept-v6-score.json"
printf '%s\n' "[jade v6] compare: $OUT/jade-gully-v4-compare.png" "[jade v6] class diff: $OUT/jade-gully-v6-class-diff.png"
