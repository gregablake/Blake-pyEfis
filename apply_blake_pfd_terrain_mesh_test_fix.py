#!/usr/bin/env python3
"""Guarded update of Blake PFD's visual terrain mesh configuration smoke test.

Run in the Blake-pyEfis repository root:
    python apply_blake_pfd_terrain_mesh_test_fix.py

Only updates expectations in tests/user/blake_pfd/test_pfd_demo_smoke.py.
It does not alter any production code or reduce test coverage.
"""
from __future__ import annotations

import ast
import copy
import os
from datetime import datetime
from pathlib import Path

TEST_FILE = Path("tests/user/blake_pfd/test_pfd_demo_smoke.py")
PFD_FILE = Path("src/pyefis/user/blake_pfd/pfd_demo.py")
NAME = "test_synthetic_terrain_uses_nearfield_biased_mesh"
MARKER = "BLAKE_TERRAIN_MESH_TEST_V2"
OLD_FORWARD = '''        ) == (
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
        )'''
OLD_LATERAL = '''        ) == (
            -1.0,
            -0.6667,
            -0.3333,
            0.0,
            0.3333,
            0.6667,
            1.0,
        )'''
FORWARD = (
    0.125, 0.1875, 0.25, 0.375, 0.5, 0.625, 0.75, 1.0,
    1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0, 5.0, 6.5, 8.0, 10.0,
)
LATERAL = (-1.0, -0.8, -0.6, -0.4, -0.2, 0.0, 0.2, 0.4, 0.6, 0.8, 1.0)


def rendered_tuple(numbers: tuple[float, ...]) -> str:
    return "        ) == (\n" + "".join(f"            {value},\n" for value in numbers) + "        )"


def masked_ast(text: str) -> str:
    """Fail unless the named smoke test is the only function that changes."""
    root = copy.deepcopy(ast.parse(text))
    matches = 0
    for index, item in enumerate(root.body):
        if isinstance(item, ast.FunctionDef) and item.name == NAME:
            root.body[index] = ast.Pass()
            matches += 1
    if matches != 1:
        raise ValueError(f"Expected exactly one {NAME} function; found {matches}")
    return ast.dump(root, include_attributes=False)


def get_actual_mesh() -> tuple[tuple[float, ...], tuple[float, ...], float]:
    source = PFD_FILE.read_text(encoding="utf-8")
    if "BLAKE_TERRAIN_MESH_DETAIL_V1" not in source:
        raise ValueError("The mesh upgrade is not present in the production PFD")
    tree = ast.parse(source)
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef) or cls.name != "BlakePfdDemo":
            continue
        for method in cls.body:
            if not isinstance(method, ast.FunctionDef) or method.name != "__init__":
                continue
            for stmt in method.body:
                if not isinstance(stmt, ast.Assign) or len(stmt.targets) != 1:
                    continue
                target = stmt.targets[0]
                if (isinstance(target, ast.Attribute) and target.attr == "synthetic_terrain_generator"
                        and isinstance(target.value, ast.Name) and target.value.id == "self"):
                    if not isinstance(stmt.value, ast.Call):
                        raise ValueError("Unexpected production terrain generator structure")
                    args = {kw.arg: ast.literal_eval(kw.value) for kw in stmt.value.keywords
                            if kw.arg in ("forward_distances_nm", "lateral_fractions", "half_width_ratio")}
                    return (tuple(args["forward_distances_nm"]), tuple(args["lateral_fractions"]),
                            float(args["half_width_ratio"]))
    raise ValueError("Unable to locate Blake PFD terrain generator")


def main() -> None:
    if not TEST_FILE.is_file() or not PFD_FILE.is_file():
        raise SystemExit("ERROR: Run from the Blake-pyEfis repository root; files not found.")
    original = TEST_FILE.read_text(encoding="utf-8")
    if MARKER in original:
        print("ALREADY APPLIED: Terrain mesh smoke test is already updated.")
        return

    try:
        actual_forward, actual_lateral, actual_width = get_actual_mesh()
        if (actual_forward, actual_lateral, actual_width) != (FORWARD, LATERAL, 0.75):
            raise ValueError("Production terrain mesh differs from expected 19x11 settings")
        start = original.index(f"def {NAME}(")
        next_def = original.find("\ndef ", start + 1)
        end = len(original) if next_def < 0 else next_def
        section = original[start:end]
        if section.count(OLD_FORWARD) != 1 or section.count(OLD_LATERAL) != 1:
            raise ValueError("Old test assertions do not match the expected original; no changes made")

        updated_section = section.replace(OLD_FORWARD, rendered_tuple(FORWARD), 1)
        updated_section = updated_section.replace(OLD_LATERAL, rendered_tuple(LATERAL), 1)
        location = "    try:\n"
        if updated_section.count(location) != 1:
            raise ValueError("Unexpected test structure; no changes made")
        updated_section = updated_section.replace(
            location,
            "    # BLAKE_TERRAIN_MESH_TEST_V2\n"
            "    # Verify the denser visual mesh's exact near/far and lateral pattern.\n"
            "    try:\n",
            1,
        )
        # Preserve the existing explicit tuple comparisons and add a footprint check.
        position = "\n    finally:\n"
        if updated_section.count(position) != 1:
            raise ValueError("Test cleanup section did not match expected structure")
        updated_section = updated_section.replace(
            position,
            "\n        # 19 rows x 11 columns -> 209 vertices and 360 triangles.\n"
            "        generator = widget.synthetic_terrain_generator\n"
            "        assert generator.half_width_ratio == 0.75\n"
            "        assert len(generator.forward_distances_nm) * len(generator.lateral_fractions) == 209\n"
            "        assert (len(generator.forward_distances_nm) - 1) * (len(generator.lateral_fractions) - 1) * 2 == 360\n"
            + position,
            1,
        )
        updated = original[:start] + updated_section + original[end:]
        ast.parse(updated)
        if masked_ast(original) != masked_ast(updated):
            raise ValueError("Unexpected change outside the selected smoke test")
    except (SyntaxError, ValueError) as exc:
        raise SystemExit(f"GUARD FAILED: {exc}. No files changed.") from None

    backup = TEST_FILE.with_name(
        TEST_FILE.name + ".before_mesh_expectations_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".bak"
    )
    temp = TEST_FILE.with_name(TEST_FILE.name + ".mesh_expectations.tmp")
    if temp.exists() or backup.exists():
        raise SystemExit("GUARD FAILED: Temporary or backup filename already exists. No files changed.")
    backup.write_text(original, encoding="utf-8")
    try:
        temp.write_text(updated, encoding="utf-8")
        ast.parse(temp.read_text(encoding="utf-8"))
        os.replace(temp, TEST_FILE)
    finally:
        temp.unlink(missing_ok=True)

    print("PASS: Updated only the terrain mesh smoke test; Python syntax verified.")
    print("EXPECTED: 19 forward distances x 11 lateral fractions = 209 vertices / 360 triangles.")
    print("PASS: Verified the production mesh exactly matches updated test expectations.")
    print("PASS: Backup saved to", backup)
    print("UNCHANGED: All production source, terrain elevations, alerts, and obstacles.")
    print("NEXT: Rerun the focused terrain/synthetic-vision tests.")


if __name__ == "__main__":
    main()
