#!/usr/bin/env bash
# live stage: the HTML and PDF samples through a real Ollama model. Skips when Ollama or the model is missing.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
PY="${1:-.venv/bin/python}"
OUT="${2:-.data/ci/live}"
MODEL="${OSUM_LIVE_MODEL:-mistral:7b-instruct}"
export PYTHONPATH="$PWD/src"
state=$("$PY" - "$MODEL" <<'PY'
import sys
from offline_summariser.ollama import Client
c = Client()
if not c.available():
    print("down")
else:
    tags = c.tags()
    print("ok" if sys.argv[1] in tags or sys.argv[1] + ":latest" in tags else "missing")
PY
)
case "$state" in
  down) echo "SKIP: Ollama is not running at 127.0.0.1:11434"; exit 0 ;;
  missing) echo "SKIP: $MODEL is not installed in Ollama (set OSUM_LIVE_MODEL)"; exit 0 ;;
esac
bin/summarise --engine ollama --model "$MODEL" -o "$OUT/live" samples/rainwater-tank-guide.html samples/garden-handbook.pdf || exit 1
"$PY" - "$OUT/live" "$MODEL" <<'PY' || exit 1
import json, sys
from pathlib import Path
for name in ("rainwater-tank-guide", "garden-handbook"):
    r = json.loads((Path(sys.argv[1]) / (name + ".json")).read_text())
    assert r["engine"] == "ollama:" + sys.argv[2], r["engine"]
    assert len(r["summary"]) > 80 and len(r["key_points"]) >= 3, name
    assert not any("not usable JSON" in n for n in r["notes"]), r["notes"]
    print("%s: %d key points, %d action items" % (name, len(r["key_points"]), len(r["action_items"])))
PY
