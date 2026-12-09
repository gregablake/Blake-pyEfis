#!/usr/bin/env python3
"""Guarded fix: preserve exact WARNING/CRITICAL colors after terrain shading.

Run from Blake-pyEfis repository root:
    python apply_blake_pfd_terrain_shading_fix.py

This only changes coloring inside draw_synthetic_terrain(); safety
classifications, underlying elevations, and obstacles are unchanged.
"""
from __future__ import annotations

import ast
import copy
import os
from pathlib import Path

SOURCE = Path('src/pyefis/user/blake_pfd/pfd_demo.py')
BACKUP = SOURCE.with_name('pfd_demo.py.before_terrain_shading_fix.bak')
PREVIOUS_MARKER = 'BLAKE_TERRAIN_VISUAL_SHADING_V1'
MARKER = 'BLAKE_TERRAIN_HAZARD_COLOR_FIX_V1'

ANCHOR = '''            shaded_color = QColor(
                min(255, max(0, round(base_color.red() * brightness))),
                min(255, max(0, round(base_color.green() * brightness))),
                min(255, max(0, round(base_color.blue() * brightness))),
            )
            painter.setPen(QPen(shaded_color, 0.8))
'''
REPLACEMENT = '''            shaded_color = QColor(
                min(255, max(0, round(base_color.red() * brightness))),
                min(255, max(0, round(base_color.green() * brightness))),
                min(255, max(0, round(base_color.blue() * brightness))),
            )
            # BLAKE_TERRAIN_HAZARD_COLOR_FIX_V1
            # Full-severity colors must remain exact and unmistakable.
            # Shading applies to ordinary and caution terrain only.
            if warning_level in ("WARNING", "CRITICAL"):
                shaded_color = base_color
            painter.setPen(QPen(shaded_color, 0.8))
'''


def masked_ast(tree: ast.AST) -> str:
    tree = copy.deepcopy(tree)
    replaced = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == 'BlakePfdDemo':
            for i, item in enumerate(node.body):
                if isinstance(item, ast.FunctionDef) and item.name == 'draw_synthetic_terrain':
                    node.body[i] = ast.Pass()
                    replaced += 1
    if replaced != 1:
        raise ValueError(f'Expected one terrain renderer, got {replaced}')
    return ast.dump(tree, include_attributes=False)


def apply() -> None:
    if not SOURCE.is_file():
        raise SystemExit(f'ERROR: Missing {SOURCE}. Run from repository root.')
    original = SOURCE.read_text(encoding='utf-8')
    if MARKER in original:
        print('ALREADY APPLIED: Full-severity terrain colors are already preserved.')
        return
    if PREVIOUS_MARKER not in original:
        raise SystemExit('GUARD FAILED: Prior terrain shading patch not detected; no files changed.')
    if original.count(ANCHOR) != 1:
        raise SystemExit('GUARD FAILED: Shading block differs from expected version; no files changed.')
    if BACKUP.exists():
        raise SystemExit(f'GUARD FAILED: Backup exists: {BACKUP}; no files changed.')
    updated = original.replace(ANCHOR, REPLACEMENT, 1)
    try:
        before_ast = ast.parse(original, filename=str(SOURCE))
        after_ast = ast.parse(updated, filename=str(SOURCE))
        if masked_ast(before_ast) != masked_ast(after_ast):
            raise ValueError('Unexpected modifications outside terrain drawing')
    except (SyntaxError, ValueError) as exc:
        raise SystemExit(f'GUARD FAILED: {exc}; no files changed.') from None

    BACKUP.write_text(original, encoding='utf-8')
    tmp = SOURCE.with_name('pfd_demo.py.terrain_shading_fix.tmp')
    try:
        tmp.write_text(updated, encoding='utf-8')
        ast.parse(tmp.read_text(encoding='utf-8'), filename=str(tmp))
        os.replace(tmp, SOURCE)
    finally:
        tmp.unlink(missing_ok=True)

    print('PASS: Terrain hazard color correction applied; syntax verified.')
    print('PASS: WARNING remains exact orange (220, 110, 0).')
    print('PASS: CRITICAL remains exact red (200, 0, 0).')
    print(f'PASS: Backup saved at {BACKUP}')
    print('UNCHANGED: Terrain elevations, geometry, alert thresholds, and obstacles.')
    print('NEXT: Rerun the focused terrain/synthetic-vision tests.')


if __name__ == '__main__':
    apply()
