#!/usr/bin/env bash
# Blake PFD optional V4 topographic visual simulator launcher. No Docker rebuild needed.
set -euo pipefail
cd "$(dirname "$0")"
DATA="$HOME/.local/share/blake_pyefis"
CFG="$DATA/pfd_config.srtm_sim.yaml"
for file in "$DATA/obstacles.sqlite" "$CFG" "$DATA/terrain/N39W085.hgt" "$DATA/terrain/N38W085.hgt" \
  src/pyefis/user/blake_pfd/pfd_demo.py src/pyefis/user/blake_pfd/sensors_sim.py \
  src/pyefis/user/blake_pfd/core/obstacle_projection.py; do
  if [[ ! -f "$file" ]]; then
    echo "MISSING REQUIRED FILE: $file" >&2
    exit 1
  fi
done
if ! docker image inspect blake-pfd-cm5:latest >/dev/null 2>&1; then
  echo "MISSING DOCKER IMAGE: blake-pfd-cm5:latest" >&2
  exit 1
fi
printf '\nRunning moving KHAO-to-KCVG V4 topographic visual demo (NOT FOR FLIGHT).\n'
printf 'Open forwarded Codespaces port 6080 after it starts.\n'
printf 'Route loops back to the start after about 12 minutes.\n'
docker rm -f blake-pfd-test >/dev/null 2>&1 || true
exec docker run --platform linux/arm64 --rm -it -p 6080:6080 \
  -e BLAKE_PFD_SCENIC_DEMO=1 \
  -e BLAKE_PFD_V4_SCENIC_VISUALS=1 \
  -v "$DATA:/root/.local/share/blake_pyefis:ro" \
  -v "$CFG:/app/src/pyefis/user/blake_pfd/pfd_config.yaml:ro" \
  -v "$PWD/src/pyefis/user/blake_pfd/pfd_demo.py:/app/src/pyefis/user/blake_pfd/pfd_demo.py:ro" \
  -v "$PWD/src/pyefis/user/blake_pfd/sensors_sim.py:/app/src/pyefis/user/blake_pfd/sensors_sim.py:ro" \
  -v "$PWD/src/pyefis/user/blake_pfd/core/obstacle_projection.py:/app/src/pyefis/user/blake_pfd/core/obstacle_projection.py:ro" \
  --name blake-pfd-test blake-pfd-cm5:latest bash -lc \
  'Xvfb :99 -screen 0 1024x600x24 >/tmp/xvfb.log 2>&1 & sleep 2; x11vnc -display :99 -forever -shared -nopw -rfbport 5900 >/tmp/x11vnc.log 2>&1 & websockify --web=/usr/share/novnc/ 6080 localhost:5900 >/tmp/novnc.log 2>&1 & export DISPLAY=:99; exec /app/.venv/bin/python -m pyefis.user.blake_pfd.pfd_demo'
