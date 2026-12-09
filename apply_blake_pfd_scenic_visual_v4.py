#!/usr/bin/env python3
"""Guarded V4 scenic illustration installer for the Blake PFD development simulator.

One opt-in, reversible visual update. Keeps terrain and obstacle threat inputs,
coordinates, classified levels, thresholds and sensor gates unchanged.
Refuses unknown source revisions; no partial update of the five source files.
"""
from __future__ import annotations
import ast
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from shutil import copy2
import os
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
PFD_REL = "src/pyefis/user/blake_pfd/pfd_demo.py"
KNOWN_BEFORE = "f39e82037d456d50c36b62cb6c87fc57338f40b21996e27a5c03df4833891e7c"
KNOWN_AFTER = "423ae8a05cf880a6889b8181931967dca090b82d25bec5462caf24f1f2a8f4be"

REPLACEMENTS = [('import argparse\nimport sys\n', 'import argparse\nimport os\nimport sys\n'),
 ('    def draw_synthetic_terrain(\n',
  '    # BLAKE_SCENIC_TOPO_CONTOURS_V4\n'
  '    @staticmethod\n'
  '    def _v4_visuals_enabled() -> bool:\n'
  '        # Explicitly opt in; the hardware and standard PFD paths are unchanged.\n'
  '        return os.environ.get("BLAKE_PFD_V4_SCENIC_VISUALS") == "1"\n'
  '\n'
  '    @staticmethod\n'
  '    def _v4_contour_segments(a, b, c, *, interval_ft=100.0):\n'
  '        """Interpolated contour segments from TRUE triangulated ground elevations.\n'
  '\n'
  '        Returns (level_ft, point_a, point_b), with each point expressed\n'
  '        as (north_ft, east_ft, up_ft) in existing aircraft-relative space.\n'
  '        No terrain height, classification, or warning input is modified.\n'
  '        """\n'
  '        vertices = (a, b, c)\n'
  '        if not all(isfinite(v.elevation_ft) for v in vertices):\n'
  '            return ()\n'
  '        low = min(v.elevation_ft for v in vertices)\n'
  '        high = max(v.elevation_ft for v in vertices)\n'
  '        if high - low < 1.0 or not isfinite(interval_ft) or interval_ft <= 0.0:\n'
  '            return ()\n'
  '        first = int(low // interval_ft) + 1\n'
  '        last = int(high // interval_ft)\n'
  '        # An upper limit prevents unusually steep tiles from overloading\n'
  '        # the 20-Hz renderer; visual-only missing contours are acceptable.\n'
  '        if last - first > 6:\n'
  '            step = max(1, (last - first) // 6 + 1)\n'
  '        else:\n'
  '            step = 1\n'
  '        segments = []\n'
  '        for band in range(first, last + 1, step):\n'
  '            level = band * interval_ft\n'
  '            endpoints = []\n'
  '            for left, right in ((a, b), (b, c), (c, a)):\n'
  '                e0, e1 = left.elevation_ft, right.elevation_ft\n'
  '                if not (min(e0, e1) < level <= max(e0, e1)):\n'
  '                    continue\n'
  '                t = (level - e0) / (e1 - e0)\n'
  '                endpoints.append((\n'
  '                    left.north_ft + t * (right.north_ft - left.north_ft),\n'
  '                    left.east_ft + t * (right.east_ft - left.east_ft),\n'
  '                    left.up_ft + t * (right.up_ft - left.up_ft),\n'
  '                ))\n'
  '            if len(endpoints) == 2:\n'
  '                delta = sum((x - y) ** 2 for x, y in zip(*endpoints))\n'
  '                if delta > 0.01:\n'
  '                    segments.append((level, endpoints[0], endpoints[1]))\n'
  '        return tuple(segments)\n'
  '\n'
  '    @staticmethod\n'
  '    def _v4_non_threat_inside_scenic_view(x, y, width, height):\n'
  '        """Keep non-critical symbols off the left/right avionics panels."""\n'
  '        return (\n'
  '            width * 0.23 <= x <= width * 0.77\n'
  '            and height * 0.14 <= y <= height * 0.93\n'
  '        )\n'
  '\n'
  '    def draw_synthetic_terrain(\n'),
 ('        # Surface triangles are generated near-to-far.\n'
  '        # Paint in reverse order so farther terrain is\n',
  '        # Scenic-mode topographic contours use the SAME camera/real vertices.\n'
  '        # Precompute its orientation only once per frame; standard/hardware\n'
  '        # rendering never enters this optional branch.\n'
  '        v4_visuals = self._v4_visuals_enabled() and not getattr(\n'
  '            self, "use_hardware", False\n'
  '        )\n'
  '        topo_camera = self.synthetic_terrain_projection.camera\n'
  '        if v4_visuals:\n'
  '            topo_orientation = topo_camera.prepare_orientation(\n'
  '                heading_deg=pfd.heading_deg,\n'
  '                pitch_deg=pfd.pitch_deg,\n'
  '                roll_deg=pfd.roll_deg,\n'
  '            )\n'
  '            topo_projection = topo_camera.prepare_projection(\n'
  '                width_px=width, height_px=height,\n'
  '                near_plane_ft=self.synthetic_terrain_projection.near_plane_ft,\n'
  '            )\n'
  '            v4_visuals = topo_orientation is not None and topo_projection is not None\n'
  '\n'
  '        # Surface triangles are generated near-to-far.\n'
  '        # Paint in reverse order so farther terrain is\n'),
 ('            painter.drawConvexPolygon(\n'
  '                polygon\n'
  '            )\n'
  '\n'
  '        painter.restore()\n'
  '\n'
  '    @staticmethod\n'
  '    def _obstacle_mast_length_px',
  '            painter.drawConvexPolygon(\n'
  '                polygon\n'
  '            )\n'
  '\n'
  '            # BLAKE_SCENIC_TOPO_CONTOURS_V4\n'
  '            # True topographic contours: intersections are computed in\n'
  '            # three-dimensional world coordinates, then projected using\n'
  '            # the SAME camera as the terrain. Nothing is exaggerated.\n'
  '            # No contour is drawn over WARNING / CRITICAL hazard regions.\n'
  '            if v4_visuals and warning_level in ("NONE", "CAUTION"):\n'
  '                contour_color = (\n'
  '                    QColor(180, 210, 156, 126)\n'
  '                    if warning_level == "NONE"\n'
  '                    else QColor(244, 234, 133, 92)\n'
  '                )\n'
  '                painter.setBrush(Qt.BrushStyle.NoBrush)\n'
  '                painter.setPen(QPen(contour_color, 1.0))\n'
  '                for _level, start, end in self._v4_contour_segments(a, b, c):\n'
  '                    points = []\n'
  '                    for north_ft, east_ft, up_ft in (start, end):\n'
  '                        camera_point = topo_camera.world_to_camera_prepared(\n'
  '                            north_ft=north_ft, east_ft=east_ft, up_ft=up_ft,\n'
  '                            orientation=topo_orientation,\n'
  '                        )\n'
  '                        if camera_point is None:\n'
  '                            break\n'
  '                        screen = topo_camera.project_prepared(\n'
  '                            camera_point, projection=topo_projection,\n'
  '                        )\n'
  '                        if screen is None or not screen.visible:\n'
  '                            break\n'
  '                        points.append(QPointF(screen.x_px, screen.y_px))\n'
  '                    if len(points) == 2:\n'
  '                        painter.drawLine(points[0], points[1])\n'
  '\n'
  '        painter.restore()\n'
  '\n'
  '    @staticmethod\n'
  '    def _obstacle_mast_length_px'),
 ('        for obstacle in obstacles_to_draw:\n'
  '            x = obstacle.x_px\n'
  '            y = obstacle.y_px\n',
  '        for obstacle in obstacles_to_draw:\n'
  '            x = obstacle.x_px\n'
  '            y = obstacle.y_px\n'
  '            # BLAKE_SCENIC_TOPO_CONTOURS_V4\n'
  '            # Non-threat symbols remain in the database and projection,\n'
  '            # but the scenic view avoids painting them over avionics panels.\n'
  '            # RED threats remain unfiltered in both drawing passes.\n'
  '            if (\n'
  '                self._v4_visuals_enabled()\n'
  '                and not getattr(self, "use_hardware", False)\n'
  '                and not obstacle.threat\n'
  '                and not self._v4_non_threat_inside_scenic_view(\n'
  '                    x, y, width, height\n'
  '                )\n'
  '            ):\n'
  '                continue\n'),
 ('        for obj in scene.objects or []:\n            x, y = project_object_to_screen(',
  '        # BLAKE_SCENIC_TOPO_CONTOURS_V4: fewer, quieter DEMO-only gates.\n'
  '        v4_visuals = self._v4_visuals_enabled() and not getattr(\n'
  '            self, "use_hardware", False\n'
  '        )\n'
  '        visual_objects = scene.objects or []\n'
  '        if v4_visuals:\n'
  '            visual_objects = sorted(\n'
  '                visual_objects,\n'
  '                key=lambda candidate: getattr(\n'
  '                    candidate, "distance_nm", float("inf")\n'
  '                ),\n'
  '            )[:2]\n'
  '        for obj in visual_objects:\n'
  '            x, y = project_object_to_screen('),
 ('            box_w = int(54 * obj.size)\n            box_h = int(29 * obj.size)',
  '            box_w = int((36 if v4_visuals else 54) * obj.size)\n'
  '            box_h = int((20 if v4_visuals else 29) * obj.size)'),
 ('                QPen(QColor(65, 225, 110, 125), 1.5)',
  '                QPen(QColor(65, 225, 110, 80 if v4_visuals else 125), 1.5)'),
 ('            painter.setPen(QPen(QColor(95, 230, 130, 165), 1))',
  '            painter.setPen(QPen(QColor(95, 230, 130, 105 if v4_visuals else 165), 1))')]

TEST_FILE = "tests/user/blake_pfd/test_scenic_visual_v4.py"
TEST_SOURCE = '"""Opt-in V4 illustration rules. No terrain safety computations are modified."""\nfrom types import SimpleNamespace\n\nfrom pyefis.user.blake_pfd.pfd_demo import BlakePfdDemo\n\n\ndef _point(north, east, elevation):\n    return SimpleNamespace(\n        north_ft=float(north), east_ft=float(east),\n        up_ft=float(elevation - 2000), elevation_ft=float(elevation),\n    )\n\n\ndef test_v4_contours_are_interpolated_from_real_vertex_heights():\n    a = _point(0, 0, 550)\n    b = _point(1000, 0, 750)\n    c = _point(0, 1000, 550)\n    contours = BlakePfdDemo._v4_contour_segments(a, b, c)\n    assert [level for level, _, _ in contours] == [600.0, 700.0]\n    for level, start, end in contours:\n        assert abs(start[2] - (level - 2000)) < 1e-8\n        assert abs(end[2] - (level - 2000)) < 1e-8\n    assert contours[0][1][:2] == (250.0, 0.0)\n    assert contours[1][1][:2] == (750.0, 0.0)\n\n\ndef test_v4_contours_flat_landscape_has_no_fictitious_levels():\n    flat = _point(0, 0, 700)\n    assert BlakePfdDemo._v4_contour_segments(flat, flat, flat) == ()\n\n\ndef test_v4_scenic_mode_is_explicitly_opt_in(monkeypatch):\n    monkeypatch.delenv("BLAKE_PFD_V4_SCENIC_VISUALS", raising=False)\n    assert BlakePfdDemo._v4_visuals_enabled() is False\n    monkeypatch.setenv("BLAKE_PFD_V4_SCENIC_VISUALS", "1")\n    assert BlakePfdDemo._v4_visuals_enabled() is True\n    monkeypatch.setenv("BLAKE_PFD_V4_SCENIC_VISUALS", "0")\n    assert BlakePfdDemo._v4_visuals_enabled() is False\n\n\ndef test_v4_non_threats_stay_out_of_instrument_margins():\n    inside = BlakePfdDemo._v4_non_threat_inside_scenic_view\n    assert inside(500.0, 350.0, 1024, 600)\n    assert not inside(100.0, 350.0, 1024, 600)\n    assert not inside(920.0, 350.0, 1024, 600)\n    assert not inside(500.0, 30.0, 1024, 600)\n'
LAUNCH_FILE = "run_blake_pfd_scenic_v4.sh"
LAUNCH_SOURCE = '#!/usr/bin/env bash\n# Blake PFD optional V4 topographic visual simulator launcher. No Docker rebuild needed.\nset -euo pipefail\ncd "$(dirname "$0")"\nDATA="$HOME/.local/share/blake_pyefis"\nCFG="$DATA/pfd_config.srtm_sim.yaml"\nfor file in "$DATA/obstacles.sqlite" "$CFG" "$DATA/terrain/N39W085.hgt" "$DATA/terrain/N38W085.hgt" \\\n  src/pyefis/user/blake_pfd/pfd_demo.py src/pyefis/user/blake_pfd/sensors_sim.py \\\n  src/pyefis/user/blake_pfd/core/obstacle_projection.py; do\n  if [[ ! -f "$file" ]]; then\n    echo "MISSING REQUIRED FILE: $file" >&2\n    exit 1\n  fi\ndone\nif ! docker image inspect blake-pfd-cm5:latest >/dev/null 2>&1; then\n  echo "MISSING DOCKER IMAGE: blake-pfd-cm5:latest" >&2\n  exit 1\nfi\nprintf \'\\nRunning moving KHAO-to-KCVG V4 topographic visual demo (NOT FOR FLIGHT).\\n\'\nprintf \'Open forwarded Codespaces port 6080 after it starts.\\n\'\nprintf \'Route loops back to the start after about 12 minutes.\\n\'\ndocker rm -f blake-pfd-test >/dev/null 2>&1 || true\nexec docker run --platform linux/arm64 --rm -it -p 6080:6080 \\\n  -e BLAKE_PFD_SCENIC_DEMO=1 \\\n  -e BLAKE_PFD_V4_SCENIC_VISUALS=1 \\\n  -v "$DATA:/root/.local/share/blake_pyefis:ro" \\\n  -v "$CFG:/app/src/pyefis/user/blake_pfd/pfd_config.yaml:ro" \\\n  -v "$PWD/src/pyefis/user/blake_pfd/pfd_demo.py:/app/src/pyefis/user/blake_pfd/pfd_demo.py:ro" \\\n  -v "$PWD/src/pyefis/user/blake_pfd/sensors_sim.py:/app/src/pyefis/user/blake_pfd/sensors_sim.py:ro" \\\n  -v "$PWD/src/pyefis/user/blake_pfd/core/obstacle_projection.py:/app/src/pyefis/user/blake_pfd/core/obstacle_projection.py:ro" \\\n  --name blake-pfd-test blake-pfd-cm5:latest bash -lc \\\n  \'Xvfb :99 -screen 0 1024x600x24 >/tmp/xvfb.log 2>&1 & sleep 2; x11vnc -display :99 -forever -shared -nopw -rfbport 5900 >/tmp/x11vnc.log 2>&1 & websockify --web=/usr/share/novnc/ 6080 localhost:5900 >/tmp/novnc.log 2>&1 & export DISPLAY=:99; exec /app/.venv/bin/python -m pyefis.user.blake_pfd.pfd_demo\'\n'


def atomic_write(path: Path, content: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def main():
    target = ROOT / PFD_REL
    if not target.is_file():
        raise RuntimeError("Source file not found in Blake-pyEfis project")
    source = target.read_bytes()
    current_hash = sha256(source).hexdigest()
    if current_hash not in (KNOWN_BEFORE, KNOWN_AFTER):
        raise RuntimeError(
            "SAFETY STOP: PFD source differs from verified V3 + compatibility fix. "
            "No files changed. Please upload your latest pfd_demo.py."
        )
    current = source.decode("utf-8")
    if current_hash == KNOWN_AFTER:
        updated = current
    else:
        updated = current
        for old, new in REPLACEMENTS:
            if updated.count(old) != 1:
                raise RuntimeError("SAFETY STOP: V3 code anchor missing or duplicated")
            updated = updated.replace(old, new, 1)
        if sha256(updated.encode()).hexdigest() != KNOWN_AFTER:
            raise RuntimeError("SAFETY STOP: Unexpected patch result; no changes made")
    ast.parse(updated, filename=PFD_REL)
    ast.parse(TEST_SOURCE, filename=TEST_FILE)

    extras = ((TEST_FILE, TEST_SOURCE), (LAUNCH_FILE, LAUNCH_SOURCE))
    for rel, content in extras:
        path = ROOT / rel
        if path.exists() and path.read_text(encoding="utf-8") != content:
            raise RuntimeError(f"SAFETY STOP: {rel} exists with different content")

    backup = None
    if current_hash == KNOWN_BEFORE:
        now = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        backup = target.with_name(target.name + ".before_scenic_v4_" + now + ".bak")
        copy2(target, backup)
    created = []
    try:
        if current_hash == KNOWN_BEFORE:
            atomic_write(target, updated.encode())
        for rel, content in extras:
            path = ROOT / rel
            if not path.exists():
                atomic_write(path, content.encode())
                created.append(path)
        launcher = ROOT / LAUNCH_FILE
        launcher.chmod(launcher.stat().st_mode | 0o111)
    except Exception:
        for extra in created:
            extra.unlink(missing_ok=True)
        if current_hash == KNOWN_BEFORE:
            atomic_write(target, source)
        raise
    print("PASS: V4 optional true-elevation contours, non-threat panel declutter and quieter HITS installed")
    print("PASS: Guarded source hash and syntax; opt-in scenic launch only")
    print("UNCHANGED: terrain geometry, SRTM elevations, warning colors/thresholds, FAA obstacles, threat flags and hardware inputs")
    if backup:
        print("BACKUP:", backup.relative_to(ROOT))
    else:
        print("PASS: V4 source already installed (idempotent)")
    print("NEXT: Run targeted tests then launch V4 with file mounts; no Docker build")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(1)
