#!/usr/bin/env python3
"""Guarded compatibility fix for the Blake PFD V3 obstacle symbol renderer.

Addresses missing distance_nm / height_agl_ft in existing unit-test doubles.
Does not change obstacle threat criteria, source data, or camera projection.
Only patches pfd_demo.py from the verified V3 snapshot.
"""
from __future__ import annotations

import ast
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from shutil import copy2
import sys

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "src/pyefis/user/blake_pfd/pfd_demo.py"
EXPECTED_SHA = "e4cfe82a9c2d2f6293e1883627b2d47953e66a3d7c2a635ea1808ef9b0560b92"
MARKER = "# BLAKE_V3_OBSTACLE_OPTIONAL_GEOMETRY_FIX_V1"

OLD_HELPER = '''        base_y = getattr(obstacle, "base_y_px", None)
        if base_y is not None and isfinite(base_y):
            apparent_height = max(0.0, base_y - obstacle.y_px)
        else:
            # Fallback if base projects outside the visible camera area.
            # Approximate angular height in screen pixels, not safety data.
            range_ft = max(0.1, obstacle.distance_nm) * 6076.12
            apparent_height = 720.0 * obstacle.height_agl_ft / range_ft
        return max(6.0, min(32.0, apparent_height - symbol_radius))'''

NEW_HELPER = '''        # BLAKE_V3_OBSTACLE_OPTIONAL_GEOMETRY_FIX_V1
        # Production projections carry numeric distance/AGL; small test
        # doubles may not. Missing *display-only* dimensions use the
        # previous schematic mast size, never inferred flight-safety data.
        base_y = getattr(obstacle, "base_y_px", None)
        if base_y is not None and isfinite(base_y):
            apparent_height = max(0.0, base_y - obstacle.y_px)
        else:
            distance_nm = getattr(obstacle, "distance_nm", None)
            height_agl_ft = getattr(obstacle, "height_agl_ft", None)
            if distance_nm is None or height_agl_ft is None:
                return 15.0
            if not (
                isfinite(distance_nm)
                and isfinite(height_agl_ft)
                and distance_nm >= 0.0
                and height_agl_ft >= 0.0
            ):
                return 15.0
            # Fallback if base projects outside the visible camera area.
            # Approximate angular height in screen pixels, not safety data.
            range_ft = max(0.1, distance_nm) * 6076.12
            apparent_height = 720.0 * height_agl_ft / range_ft
        return max(6.0, min(32.0, apparent_height - symbol_radius))'''

OLD_RADIUS = 'else max(3.5, 6.0 - 0.36 * obstacle.distance_nm)'
NEW_RADIUS = 'else max(3.5, 6.0 - 0.36 * getattr(obstacle, "distance_nm", 0.0))'


def main() -> None:
    if not TARGET.is_file():
        raise RuntimeError(f"Missing PFD source: {TARGET}")
    source = TARGET.read_bytes()
    current_sha = sha256(source).hexdigest()
    text = source.decode("utf-8")
    if MARKER in text:
        if OLD_HELPER in text or OLD_RADIUS in text:
            raise RuntimeError("Partial/inconsistent fix detected; stopped safely")
        ast.parse(text, filename=str(TARGET))
        print("PASS: V3 optional-obstacle-geometry correction already installed; no changes")
        return
    if current_sha != EXPECTED_SHA:
        raise RuntimeError(
            "SAFETY STOP: PFD source differs from known V3 version. "
            "No changes made. Please share the current source if it was edited."
        )
    if text.count(OLD_HELPER) != 1 or text.count(OLD_RADIUS) != 1:
        raise RuntimeError("SAFETY STOP: Expected V3 source regions not found exactly once")
    updated = text.replace(OLD_HELPER, NEW_HELPER, 1).replace(OLD_RADIUS, NEW_RADIUS, 1)
    ast.parse(updated, filename=str(TARGET))
    original = TARGET.read_bytes()
    if original != source:
        raise RuntimeError("SAFETY STOP: Source changed during verification")
    backup = TARGET.with_name(
        TARGET.name + ".before_v3_obstacle_compat_"
        + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".bak"
    )
    copy2(TARGET, backup)
    try:
        TARGET.write_text(updated, encoding="utf-8")
    except Exception:
        TARGET.write_bytes(source)
        raise
    print("PASS: V3 obstacle-symbol compatibility fix applied; syntax valid")
    print("PASS: Existing test objects can omit display-only distance and AGL height")
    print("PASS: Real FAA obstacle values still determine projected mast appearance")
    print("UNCHANGED: Threat classification, obstacles, GPS, terrain warnings and camera projection")
    print("BACKUP:", backup.relative_to(ROOT))
    print("NEXT: Rerun targeted tests and launch without rebuilding Docker")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(1)
