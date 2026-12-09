#!/usr/bin/env python3
"""Blake PFD V5 guarded visual comparison installer (NO Docker rebuild).

Accepts only reconstructed/verified V4 and V3 sources. Updates two Python
files plus V5 tests and launcher; any drift causes fail-closed without writes.
No hardware pipeline, terrain elevations, classifications or FAA records edited.
"""
from __future__ import annotations
import ast
from datetime import datetime
from hashlib import sha256
import os
from pathlib import Path
from shutil import copy2
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
PFD_REL = "src/pyefis/user/blake_pfd/pfd_demo.py"
SIM_REL = "src/pyefis/user/blake_pfd/sensors_sim.py"
BEFORE_PFD = '423ae8a05cf880a6889b8181931967dca090b82d25bec5462caf24f1f2a8f4be'
AFTER_PFD = '916d4acc458f5a73ef74d680571da1364f39062e554b3d0f1815f12695a0979d'
BEFORE_SIM = '54e21327f6096e031ebcb4d8dacc372d37729588e02fa17db547f69d10c38ca6'
AFTER_SIM = 'cb276490b72ea4fbcfb7c48c30f90a80ac29050f67b4a8540ff78279462d89e0'
PFD_REPLACEMENTS = [('    def draw_synthetic_terrain(\n', '    # BLAKE_V5_REAL_RELIEF_COMPARISON\n    @staticmethod\n    def _v5_visuals_enabled() -> bool:\n        return os.environ.get("BLAKE_PFD_V5_REAL_RELIEF") == "1"\n\n    def draw_synthetic_terrain(\n'), ('        # Scenic-mode topographic contours use the SAME camera/real vertices.\n', '        # V5 adds stronger display-only hillshade from the actual 3D mesh.\n        # Both the camera geometry and classifier still receive unmodified SRTM.\n        v5_visuals = self._v5_visuals_enabled() and not getattr(\n            self, "use_hardware", False\n        )\n\n        # Scenic-mode topographic contours use the SAME camera/real vertices.\n'), ('            brightness = max(0.61, min(1.24, brightness))\n\n            base_color = brush.color()\n', '            brightness = max(0.61, min(1.24, brightness))\n\n            if v5_visuals and warning_level == "NONE":\n                # Geometric sun angle with lighting-only slope sensitivity.\n                # The underlying projection/elevations stay exactly as sampled.\n                lit_east = 12.0 * normal_east\n                lit_north = 12.0 * normal_north\n                lit_up = normal_up\n                lit_magnitude = (\n                    lit_east * lit_east + lit_north * lit_north\n                    + lit_up * lit_up\n                ) ** 0.5\n                if lit_magnitude > 0.0:\n                    sun_response = (\n                        0.62 * lit_east + 0.38 * lit_north\n                        + 0.72 * lit_up\n                    ) / lit_magnitude\n                else:\n                    sun_response = 0.72\n                brightness = max(0.56, min(1.36, (\n                    0.72 + 0.48 * sun_response\n                    + 0.20 * (relative_height - 0.5)\n                )))\n\n            base_color = brush.color()\n            if v5_visuals and warning_level == "NONE":\n                # Natural earth/vegetation tones only for truly safe triangles.\n                base_color = QColor(85, 119, 75)\n'), ('            if v4_visuals and warning_level in ("NONE", "CAUTION"):\n', '            if (\n                v4_visuals\n                and warning_level in ("NONE", "CAUTION")\n                and (\n                    not v5_visuals\n                    or os.environ.get("BLAKE_PFD_V5_CONTOURS") == "1"\n                )\n            ):\n'), ('        painter.restore()\n\n    @staticmethod\n    def _obstacle_mast_length_px', '        # Clearly mark the stationary mountainous test to prevent its\n        # unrelated flight plan readout being interpreted as true navigation.\n        if (\n            v5_visuals\n            and os.environ.get("BLAKE_PFD_MOUNTAIN_DEMO") == "1"\n        ):\n            painter.setPen(QPen(QColor(255, 255, 255, 220), 1))\n            painter.setFont(QFont("DejaVu Sans", 10, QFont.Weight.Bold))\n            painter.drawText(\n                QPointF(width * 0.38, height * 0.145),\n                "MOUNTAIN TEST - STATIC / NOT ROUTE",\n            )\n\n        painter.restore()\n\n    @staticmethod\n    def _obstacle_mast_length_px')]
SIM_REPLACEMENTS = [('        profile = self.config.simulation.profile\n', '        # BLAKE_V5_REAL_MOUNTAIN_TEST: optional STATIONARY high-relief scene.\n        # Requires real N40W106 SRTM data. No fabricated elevation values.\n        # Normal and V3 Cincinnati modes are unchanged when opt-in is absent.\n        if os.environ.get("BLAKE_PFD_MOUNTAIN_DEMO") == "1":\n            gps_lat_deg, gps_lon_deg = _MOUNTAIN_TEST_POSITION\n            altitude_ft = _MOUNTAIN_TEST_ALTITUDE_FT + 60.0 * sin(elapsed_s * 0.07)\n            heading_deg = _MOUNTAIN_TEST_HEADING_DEG\n            gps_track_deg = heading_deg\n\n        profile = self.config.simulation.profile\n'), ('# An approximately 19 NM route starting just SW of KHAO toward KCVG.\n', '# Rocky Mountain National Park / Longs Peak vicinity, real SRTM only.\n# THIS IS A STATIC TEST SCENE, unrelated to the displayed flight plan.\n_MOUNTAIN_TEST_POSITION = (40.3300, -105.5300)\n_MOUNTAIN_TEST_ALTITUDE_FT = 15000.0\n_MOUNTAIN_TEST_HEADING_DEG = 240.0\n\n\n# An approximately 19 NM route starting just SW of KHAO toward KCVG.\n')]
TEST_REL = "tests/user/blake_pfd/test_v5_real_relief.py"
TEST_SOURCE = '"""V5 opt-in mountain scene and unchanged projection geometry regression tests."""\nfrom types import SimpleNamespace\nfrom math import isclose\nfrom pyefis.user.blake_pfd import sensors_sim\nfrom pyefis.user.blake_pfd.pfd_demo import BlakePfdDemo\nfrom pyefis.user.blake_pfd.core.synthetic_camera import SyntheticCamera\n\n\ndef _source(monkeypatch):\n    config = SimpleNamespace(\n        simulation=SimpleNamespace(reset_counter=0, paused=False, profile="level")\n    )\n    clock = [100.0]\n    monkeypatch.setattr(sensors_sim, "load_config", lambda: config)\n    monkeypatch.setattr(sensors_sim, "monotonic", lambda: clock[0])\n    return sensors_sim.SimulatedSensorSource(), clock\n\n\ndef _pressure_altitude(pressure):\n    return 145366.45 * (1.0 - (pressure / 101325.0) ** 0.190284)\n\n\ndef test_mountain_demo_is_strict_opt_in_and_stationary(monkeypatch):\n    monkeypatch.setenv("BLAKE_PFD_MOUNTAIN_DEMO", "1")\n    monkeypatch.delenv("BLAKE_PFD_SCENIC_DEMO", raising=False)\n    source, clock = _source(monkeypatch)\n    first = source.read()\n    clock[0] += 120.0\n    second = source.read()\n    assert (first.gps_lat_deg, first.gps_lon_deg) == (40.33, -105.53)\n    assert (second.gps_lat_deg, second.gps_lon_deg) == (40.33, -105.53)\n    assert first.gps_track_deg == 240.0\n    assert 14930.0 <= _pressure_altitude(second.static_pressure_pa) <= 15070.0\n\n\ndef test_mountain_demo_absent_preserves_standard_gps(monkeypatch):\n    monkeypatch.delenv("BLAKE_PFD_MOUNTAIN_DEMO", raising=False)\n    monkeypatch.delenv("BLAKE_PFD_SCENIC_DEMO", raising=False)\n    source, _ = _source(monkeypatch)\n    data = source.read()\n    assert (data.gps_lat_deg, data.gps_lon_deg) == (39.1031, -84.5120)\n\n\ndef test_mountain_mode_does_not_override_existing_cincinnati_without_opt_in(monkeypatch):\n    monkeypatch.delenv("BLAKE_PFD_MOUNTAIN_DEMO", raising=False)\n    monkeypatch.setenv("BLAKE_PFD_SCENIC_DEMO", "1")\n    source, _ = _source(monkeypatch)\n    data = source.read()\n    assert isclose(data.gps_lat_deg, 39.345, abs_tol=1e-7)\n    assert isclose(data.gps_lon_deg, -84.532, abs_tol=1e-7)\n\n\ndef test_v5_shading_is_opt_in(monkeypatch):\n    monkeypatch.delenv("BLAKE_PFD_V5_REAL_RELIEF", raising=False)\n    assert not BlakePfdDemo._v5_visuals_enabled()\n    monkeypatch.setenv("BLAKE_PFD_V5_REAL_RELIEF", "1")\n    assert BlakePfdDemo._v5_visuals_enabled()\n    monkeypatch.setenv("BLAKE_PFD_V5_REAL_RELIEF", "0")\n    assert not BlakePfdDemo._v5_visuals_enabled()\n\n\ndef test_true_camera_projection_respects_real_elevation_differences():\n    camera = SyntheticCamera()\n    orientation = camera.prepare_orientation(\n        heading_deg=240.0, pitch_deg=0.0, roll_deg=0.0\n    )\n    projection = camera.prepare_projection(width_px=1024, height_px=600)\n    # Two ground heights directly ahead at the same distance. The higher\n    # point must appear higher on screen; no vertical exaggeration in camera.\n    low = camera.world_to_camera_prepared(\n        north_ft=-5000.0, east_ft=-8660.2540378, up_ft=-6000.0,\n        orientation=orientation,\n    )\n    high = camera.world_to_camera_prepared(\n        north_ft=-5000.0, east_ft=-8660.2540378, up_ft=-1000.0,\n        orientation=orientation,\n    )\n    pl = camera.project_prepared(low, projection=projection)\n    ph = camera.project_prepared(high, projection=projection)\n    assert pl is not None and ph is not None\n    assert ph.y_px < pl.y_px\n    assert isclose(pl.x_px, ph.x_px, abs_tol=1e-6)\n'
LAUNCH_REL = "run_blake_pfd_scenic_v5.sh"
LAUNCH_SOURCE = '#!/usr/bin/env bash\n# V5 opt-in REAL TERRAIN comparison: Cincinnati moving route or Rocky Mountain static.\n# NOT FOR FLIGHT. No Docker rebuild; source files are read-only bind mounted.\nset -euo pipefail\ncd "$(dirname "$0")"\nMODE="${1:-cincinnati}"\nif [[ "$MODE" != "cincinnati" && "$MODE" != "mountain" ]]; then\n  echo "Usage: bash run_blake_pfd_scenic_v5.sh [cincinnati|mountain]" >&2\n  exit 2\nfi\nDATA="$HOME/.local/share/blake_pyefis"\nCFG="$DATA/pfd_config.srtm_sim.yaml"\nfor file in "$DATA/obstacles.sqlite" "$CFG" "$DATA/terrain/N39W085.hgt" "$DATA/terrain/N38W085.hgt" \\\n  src/pyefis/user/blake_pfd/pfd_demo.py src/pyefis/user/blake_pfd/sensors_sim.py \\\n  src/pyefis/user/blake_pfd/core/obstacle_projection.py; do\n  if [[ ! -f "$file" ]]; then\n    echo "MISSING REQUIRED FILE: $file" >&2\n    exit 1\n  fi\ndone\nif ! docker image inspect blake-pfd-cm5:latest >/dev/null 2>&1; then\n  echo "MISSING DOCKER IMAGE: blake-pfd-cm5:latest" >&2\n  exit 1\nfi\nSCENIC=1\nMOUNTAIN=0\nif [[ "$MODE" == "mountain" ]]; then\n  SCENIC=0\n  MOUNTAIN=1\n  # Uses ONLY actual Mapzen Skadi elevation data. Rejects missing/malformed\n  # tiles instead of displaying a fictional mountainous landscape.\n  python3 - "$DATA/terrain" <<\'PYTILE\'\nfrom pathlib import Path\nimport gzip\nimport os\nimport sys\nimport tempfile\nfrom urllib.request import urlopen\nroot = Path(sys.argv[1])\nroot.mkdir(parents=True, exist_ok=True)\ntile = root / \'N40W106.hgt\'\nallowed_sizes = {2 * 1201**2, 2 * 3601**2}\nif tile.is_file() and tile.stat().st_size in allowed_sizes:\n    print(\'PASS: Existing real Rocky Mountain SRTM tile:\', tile, flush=True)\nelse:\n    if tile.exists():\n        raise SystemExit(\'Invalid existing N40W106.hgt tile. Stopping without overwrite.\')\n    url = \'https://s3.amazonaws.com/elevation-tiles-prod/skadi/N40/N40W106.hgt.gz\'\n    print(\'Downloading real Rocky Mountain SRTM tile:\', url, flush=True)\n    with urlopen(url, timeout=90) as response:\n        compressed = response.read(40_000_001)\n    if len(compressed) > 40_000_000:\n        raise SystemExit(\'Terrain download exceeded 40 MB limit.\')\n    data = gzip.decompress(compressed)\n    if len(data) not in allowed_sizes:\n        raise SystemExit(\'Downloaded terrain tile has invalid dimensions.\')\n    fd, path = tempfile.mkstemp(prefix=\'.N40W106.\', dir=root)\n    try:\n        with os.fdopen(fd, \'wb\') as out:\n            out.write(data)\n        os.replace(path, tile)\n    finally:\n        if os.path.exists(path):\n            os.unlink(path)\n    print(\'PASS: Validated real SRTM tile:\', tile, flush=True)\nPYTILE\nfi\nprintf \'\\nRunning V5 %s REAL-TERRAIN scene (NOT FOR FLIGHT).\\n\' "$MODE"\nif [[ "$MODE" == "mountain" ]]; then\n  printf \'STATIC mountain camera scene; displayed KHAO route is unrelated.\\n\'\nfi\nprintf \'Open forwarded Codespaces port 6080. Ctrl+C stops this container.\\n\'\ndocker rm -f blake-pfd-test >/dev/null 2>&1 || true\nexec docker run --platform linux/arm64 --rm -it -p 6080:6080 \\\n  -e BLAKE_PFD_SCENIC_DEMO="$SCENIC" \\\n  -e BLAKE_PFD_MOUNTAIN_DEMO="$MOUNTAIN" \\\n  -e BLAKE_PFD_V4_SCENIC_VISUALS=1 \\\n  -e BLAKE_PFD_V5_REAL_RELIEF=1 \\\n  -e BLAKE_PFD_V5_CONTOURS="${BLAKE_PFD_V5_CONTOURS:-0}" \\\n  -v "$DATA:/root/.local/share/blake_pyefis:ro" \\\n  -v "$CFG:/app/src/pyefis/user/blake_pfd/pfd_config.yaml:ro" \\\n  -v "$PWD/src/pyefis/user/blake_pfd/pfd_demo.py:/app/src/pyefis/user/blake_pfd/pfd_demo.py:ro" \\\n  -v "$PWD/src/pyefis/user/blake_pfd/sensors_sim.py:/app/src/pyefis/user/blake_pfd/sensors_sim.py:ro" \\\n  -v "$PWD/src/pyefis/user/blake_pfd/core/obstacle_projection.py:/app/src/pyefis/user/blake_pfd/core/obstacle_projection.py:ro" \\\n  --name blake-pfd-test blake-pfd-cm5:latest bash -lc \\\n  \'Xvfb :99 -screen 0 1024x600x24 >/tmp/xvfb.log 2>&1 & sleep 2; x11vnc -display :99 -forever -shared -nopw -rfbport 5900 >/tmp/x11vnc.log 2>&1 & websockify --web=/usr/share/novnc/ 6080 localhost:5900 >/tmp/novnc.log 2>&1 & export DISPLAY=:99; exec /app/.venv/bin/python -m pyefis.user.blake_pfd.pfd_demo\'\n'


def _change_once(text, old, new, label):
    if text.count(old) != 1:
        raise RuntimeError(f"SAFETY STOP: {label} anchor absent/duplicated")
    return text.replace(old, new, 1)


def _plan(path, before_hash, after_hash, changes):
    if not path.is_file():
        raise RuntimeError(f"SAFETY STOP: missing {path}")
    old = path.read_bytes()
    current = sha256(old).hexdigest()
    if current not in (before_hash, after_hash):
        raise RuntimeError(f"SAFETY STOP: {path.name} differs from known V4/V3 revision; no files changed. Please upload your latest source.")
    if current == after_hash:
        return old, old
    updated = old.decode("utf-8")
    for old_span, new_span in changes:
        updated = _change_once(updated, old_span, new_span, path.name)
    new = updated.encode("utf-8")
    if sha256(new).hexdigest() != after_hash:
        raise RuntimeError("SAFETY STOP: unexpected patch result; no files changed")
    ast.parse(updated, filename=str(path))
    return old, new


def _atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main():
    pfd = ROOT / PFD_REL
    sim = ROOT / SIM_REL
    plans = [
        (pfd, *_plan(pfd, BEFORE_PFD, AFTER_PFD, PFD_REPLACEMENTS)),
        (sim, *_plan(sim, BEFORE_SIM, AFTER_SIM, SIM_REPLACEMENTS)),
    ]
    ast.parse(TEST_SOURCE, filename=TEST_REL)
    extras = [(ROOT / TEST_REL, TEST_SOURCE.encode()),
              (ROOT / LAUNCH_REL, LAUNCH_SOURCE.encode())]
    for path, expected in extras:
        if path.exists() and path.read_bytes() != expected:
            raise RuntimeError(f"SAFETY STOP: {path.name} exists with changed content")
    now = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    for path, old, new in plans:
        if old != new:
            backup = path.with_name(path.name + ".before_v5_" + now + ".bak")
            copy2(path, backup)
            print("BACKUP:", backup.relative_to(ROOT))
    created = []
    try:
        for path, old, new in plans:
            if old != new:
                _atomic_write(path, new)
        for path, expected in extras:
            if not path.exists():
                _atomic_write(path, expected)
                created.append(path)
        launch = ROOT / LAUNCH_REL
        launch.chmod(launch.stat().st_mode | 0o111)
    except Exception:
        for path, old, new in plans:
            if old != new:
                _atomic_write(path, old)
        for path in created:
            path.unlink(missing_ok=True)
        raise
    print("PASS: V5 natural hillshade and optional real Rocky Mountain SRTM comparison installed")
    print("PASS: Exact source hashes, Python syntax and opt-in scene validated")
    print("UNCHANGED: True terrain elevations, terrain geometry/projection, FAA threats, warning thresholds, sensor gates, hardware path")
    print("NEXT: Run V5 focused tests, then start with either cincinnati or mountain mode; no Docker rebuild")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print("ERROR:", e, file=sys.stderr)
        sys.exit(1)
