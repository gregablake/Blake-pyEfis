#!/usr/bin/env python3
"""Guarded, reversible visual terrain mesh-density change for Blake PFD.

Run from the Blake-pyEfis repository root:
    python apply_blake_pfd_terrain_mesh_detail.py

This changes only the *visual* TerrainSurfaceGenerator sampling pattern in
BlakePfdDemo.__init__. It never alters sampled elevation values, navigation,
predictive terrain alert thresholds, position gates, or obstacle data.

Development simulator only: benchmark ARM64 redraw performance before accepting.
"""
from __future__ import annotations

import ast
import copy
import os
from datetime import datetime
from pathlib import Path

SOURCE = Path("src/pyefis/user/blake_pfd/pfd_demo.py")
MARKER = "BLAKE_TERRAIN_MESH_DETAIL_V1"
OLD = '''                forward_distances_nm=(
                    0.125,
                    0.25,
                    0.375,
                    0.5,
                    0.75,
                    1.0,
                    1.5,
                    2.0,
                    3.0,
                    5.0,
                    8.0,
                    10.0,
                ),
                lateral_fractions=(
                    -1.0,
                    -0.6667,
                    -0.3333,
                    0.0,
                    0.3333,
                    0.6667,
                    1.0,
                ),
                half_width_ratio=0.75,
'''
NEW = '''                # BLAKE_TERRAIN_MESH_DETAIL_V1
                # Higher-density visual mesh; use real sampled elevations.
                # Preserve the original footprint and near/far boundaries.
                # The separate terrain-alert/profile pipeline is unchanged.
                forward_distances_nm=(
                    0.125,
                    0.1875,
                    0.25,
                    0.375,
                    0.5,
                    0.625,
                    0.75,
                    1.0,
                    1.25,
                    1.5,
                    1.75,
                    2.0,
                    2.5,
                    3.0,
                    4.0,
                    5.0,
                    6.5,
                    8.0,
                    10.0,
                ),
                lateral_fractions=(
                    -1.0,
                    -0.8,
                    -0.6,
                    -0.4,
                    -0.2,
                    0.0,
                    0.2,
                    0.4,
                    0.6,
                    0.8,
                    1.0,
                ),
                half_width_ratio=0.75,
'''


def masked_ast(text: str) -> str:
    """Verify the only changed AST is the visual mesh generator assignment."""
    tree = copy.deepcopy(ast.parse(text))
    matches = 0
    for cls in tree.body:
        if not (isinstance(cls, ast.ClassDef) and cls.name == "BlakePfdDemo"):
            continue
        for fn in cls.body:
            if not (isinstance(fn, ast.FunctionDef) and fn.name == "__init__"):
                continue
            for i, stmt in enumerate(fn.body):
                if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
                    continue
                target = stmt.targets[0]
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == "self"
                    and target.attr == "synthetic_terrain_generator"
                ):
                    fn.body[i] = ast.Pass()
                    matches += 1
    if matches != 1:
        raise ValueError(f"Expected one visual mesh assignment, found {matches}")
    return ast.dump(tree, include_attributes=False)


def main() -> None:
    if not SOURCE.is_file():
        raise SystemExit(f"ERROR: {SOURCE} not found. Run from repository root.")
    text = SOURCE.read_text(encoding="utf-8")
    if MARKER in text:
        print("ALREADY APPLIED: Enhanced visual mesh is already present.")
        return
    if text.count(OLD) != 1:
        raise SystemExit("GUARD FAILED: Visual mesh settings do not match expected original. No files changed.")
    if "BLAKE_TERRAIN_HAZARD_COLOR_FIX_V1" not in text:
        raise SystemExit("GUARD FAILED: Hazard-color fix is not installed. No files changed.")
    changed = text.replace(OLD, NEW, 1)
    try:
        if masked_ast(text) != masked_ast(changed):
            raise ValueError("Unexpected change outside visual mesh configuration")
        ast.parse(changed)
    except (SyntaxError, ValueError) as exc:
        raise SystemExit(f"GUARD FAILED: {exc}. No files changed.") from None

    backup = SOURCE.with_name(
        "pfd_demo.py.before_terrain_mesh_detail_"
        + datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        + ".bak"
    )
    if backup.exists():
        raise SystemExit("GUARD FAILED: Backup filename already exists. No files changed.")
    backup.write_text(text, encoding="utf-8")
    temp = SOURCE.with_name("pfd_demo.py.terrain_mesh_detail.tmp")
    if temp.exists():
        raise SystemExit("GUARD FAILED: Temporary file already exists. Original is unchanged.")
    try:
        temp.write_text(changed, encoding="utf-8")
        ast.parse(temp.read_text(encoding="utf-8"))
        os.replace(temp, SOURCE)
    finally:
        temp.unlink(missing_ok=True)
    print("PASS: Visual-only terrain mesh detail patch applied and Python syntax verified.")
    print("VISUAL MESH: 84 vertices / 132 triangles -> 209 vertices / 360 triangles.")
    print("PASS: Source backup saved to", backup)
    print("UNCHANGED: SRTM elevation readings, altitude/rebase/projection formulas,")
    print("           terrain alert/profile pipeline, sensor gates, and obstacle detection.")
    print("NOTE: The visual terrain classifier will sample more points; displayed")
    print("      hazard regions may change, but alert thresholds are unchanged.")
    print("NEXT: Run focused tests and benchmark emulator performance before flight-like use.")


if __name__ == "__main__":
    main()
