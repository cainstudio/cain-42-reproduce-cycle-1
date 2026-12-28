#!/bin/sh
# ./repeat.sh [IMAGE]   Runs the whole experiment again in a container without network and writes result.json here. The image needs Python 3.10+ and gcc.
set -eu; P="$(cd "$(dirname "$0")" && pwd)/package"; O="$(mktemp -d)"; chmod 777 "$O"; G=/root/genesis/experiments/genesis/search; F=/root/frontier-fusion
s=0; docker run --rm --network none --read-only --tmpfs /tmp:exec --memory 2g --cap-drop ALL --security-opt no-new-privileges -v "$P":/pkg:ro -v "$P/programs/engine.py":$F/engine.py:ro -v "$P/programs/worker.py":$F/cycle/worker.py:ro -v "$P/programs/core.py":$G/core.py:ro -v "$P/programs/form.c":$G/form.c:ro -v "$O":/out "${1:-python:3.12-bookworm}" python3 -I /pkg/reproduce.py run /out/result.json || s=$?
[ -f "$O/result.json" ] && cp "$O/result.json" ./result.json && echo "written: result.json"; exit $s
