#!/usr/bin/env python3
"""One-pass, guarded Blake PFD visual update (development simulator only).

Run from /workspaces/Blake-pyEfis, after previous terrain shading and mesh
patches are installed:
    python apply_blake_pfd_combined_visual_v2.py

Changes ONLY paint-time appearance: richer real-slope lighting on non-critical
terrain; symbolic obstruction-mast glyphs (NOT to height scale); slightly more
non-threat screen-space decluttering. Red obstacle threats are never removed.
SRTM height data, terrain geometry, alert classifications, FAA obstacle records,
projection, GPS/sensor gating, and all flight calculations are unchanged.

A new, non-overwriting backup is saved. Script is safe to re-run.
"""
from __future__ import annotations

import ast
import copy
import os
from datetime import datetime
from pathlib import Path

FILE = Path('src/pyefis/user/blake_pfd/pfd_demo.py')
MARKER = 'BLAKE_COMBINED_TERRAIN_TOWER_VISUAL_V2'


def replace_once(text: str, old: str, new: str, what: str) -> str:
    count = text.count(old)
    if count != 1:
        raise ValueError(f'{what}: expected exactly one matching block; found {count}')
    return text.replace(old, new, 1)


def modify_method(source: str, method: str, editor) -> str:
    tag = '    def ' + method + '('
    start = source.find(tag)
    if start == -1 or source.find(tag, start + 1) != -1:
        raise ValueError(f'Cannot locate a unique method {method}')
    end = source.find('\n    def ', start + len(tag))
    if end < 0:
        raise ValueError(f'Cannot locate end of method {method}')
    before = source[start:end]
    after = editor(before)
    if before == after:
        raise ValueError(f'No changes to {method}')
    return source[:start] + after + source[end:]


def terrain(fn: str) -> str:
    old = '''            brightness = (
                0.80
                + 0.24 * illumination
                + 0.15 * (relative_height - 0.5)
            )
            # Keep CAUTION, WARNING and CRITICAL colors unmistakable.
            if warning_level in ("WARNING", "CRITICAL"):
                brightness = max(0.88, brightness)
            brightness = max(0.78, min(1.13, brightness))
'''
    new = '''            # BLAKE_COMBINED_TERRAIN_TOWER_VISUAL_V2
            # More distinct light-facing slopes and actual elevation bands.
            # Visualization ONLY: no elevation, projection, or alert changes.
            # Strong WARNING/CRITICAL hazard colors remain exact below.
            brightness = (
                0.84
                + 0.49 * (illumination - 0.63)
                + 0.27 * (relative_height - 0.5)
            )
            brightness = max(0.61, min(1.24, brightness))
'''
    if 'BLAKE_TERRAIN_HAZARD_COLOR_FIX_V1' not in fn:
        raise ValueError('Exact hazard-color preservation block not detected')
    return replace_once(fn, old, new, 'terrain slope-lighting formula')


def obstacles(fn: str) -> str:
    fn = replace_once(
        fn,
        '        min_spacing_px = 24.0\n',
        '''        # Increase spacing ONLY for non-threat yellow obstacle glyphs.
        # Every RED threat is kept, projected, and drawn without filtering.
        min_spacing_px = 32.0
''',
        'yellow-only decluttering',
    )
    old = '''            painter.drawLine(
                QPointF(
                    x,
                    y + symbol_radius,
                ),
                QPointF(
                    x,
                    y + symbol_radius + 8.0,
                ),
            )
'''
    new = '''            # Schematic obstruction mast below the preserved FAA marker.
            # Fixed-size symbol, NOT a to-scale model of obstacle height.
            # Obstacle position and threat calculations are unchanged.
            mast_top = y + symbol_radius
            mast_base = mast_top + 15.0
            painter.drawLine(QPointF(x, mast_top), QPointF(x - 5.0, mast_base))
            painter.drawLine(QPointF(x, mast_top), QPointF(x + 5.0, mast_base))
            painter.drawLine(QPointF(x - 2.5, mast_top + 7.5),
                             QPointF(x + 2.5, mast_top + 7.5))
            painter.drawLine(QPointF(x - 5.0, mast_base),
                             QPointF(x + 5.0, mast_base))
'''
    return replace_once(fn, old, new, 'obstacle mast glyph')


def priority(fn: str) -> str:
    old = '''                painter.drawLine(
                    QPointF(x, y + r),
                    QPointF(x, y + r + 8.0),
                )
'''
    new = '''                # Repaint RED mast symbols above other display panels,
                # retaining the original high-priority red diamond.
                mast_top = y + r
                mast_base = mast_top + 15.0
                painter.drawLine(QPointF(x, mast_top),
                                 QPointF(x - 5.0, mast_base))
                painter.drawLine(QPointF(x, mast_top),
                                 QPointF(x + 5.0, mast_base))
                painter.drawLine(QPointF(x - 2.5, mast_top + 7.5),
                                 QPointF(x + 2.5, mast_top + 7.5))
                painter.drawLine(QPointF(x - 5.0, mast_base),
                                 QPointF(x + 5.0, mast_base))
'''
    return replace_once(fn, old, new, 'red-priority mast glyph')


def ast_without_visuals(code: str) -> str:
    tree = copy.deepcopy(ast.parse(code))
    allowed = {
        'draw_synthetic_terrain',
        'draw_synthetic_obstacles',
        'draw_priority_obstacle_threats',
    }
    removed = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == 'BlakePfdDemo':
            for i, child in enumerate(node.body):
                if isinstance(child, ast.FunctionDef) and child.name in allowed:
                    removed.add(child.name)
                    node.body[i] = ast.Pass()
    if removed != allowed:
        raise ValueError(f'Missing expected visual methods: {allowed - removed}')
    return ast.dump(tree, include_attributes=False)


def main() -> None:
    if not FILE.is_file():
        raise SystemExit('STOP: Run from Blake-pyEfis repository root; PFD source not found.')
    original = FILE.read_text(encoding='utf-8')
    if MARKER in original:
        print('ALREADY APPLIED: Combined visual v2 update is installed; no changes made.')
        return
    for required in (
        'BLAKE_TERRAIN_VISUAL_SHADING_V1',
        'BLAKE_TERRAIN_HAZARD_COLOR_FIX_V1',
        'BLAKE_TERRAIN_MESH_DETAIL_V1',
    ):
        if required not in original:
            raise SystemExit(f'STOP: Expected previous update {required} is missing. No files changed.')
    try:
        updated = original
        for method, editor in (
            ('draw_synthetic_terrain', terrain),
            ('draw_synthetic_obstacles', obstacles),
            ('draw_priority_obstacle_threats', priority),
        ):
            updated = modify_method(updated, method, editor)
        ast.parse(updated, filename=str(FILE))
        if ast_without_visuals(original) != ast_without_visuals(updated):
            raise ValueError('Unexpected changes outside approved paint-time methods')
        if MARKER not in updated:
            raise ValueError('Visual update marker missing')
        if updated.count('if warning_level in ("WARNING", "CRITICAL"):\n                shaded_color = base_color') != 1:
            raise ValueError('Exact WARNING/CRITICAL color preservation changed')
    except (SyntaxError, ValueError) as exc:
        raise SystemExit(f'STOP: Guard failed: {exc}. No files changed.') from None

    backup = FILE.with_name(
        'pfd_demo.py.before_combined_visual_v2_'
        + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.bak'
    )
    temporary = FILE.with_name('pfd_demo.py.combined_visual_v2.tmp')
    if backup.exists() or temporary.exists():
        raise SystemExit('STOP: Backup or temporary path already exists. No files changed.')
    backup.write_text(original, encoding='utf-8')
    try:
        temporary.write_text(updated, encoding='utf-8')
        ast.parse(temporary.read_text(encoding='utf-8'))
        os.replace(temporary, FILE)
    finally:
        temporary.unlink(missing_ok=True)

    print('PASS: Combined terrain + obstruction-symbol visual update installed.')
    print('PASS: Python syntax and source-change scope validated.')
    print('PASS: Backup:', backup)
    print('TERRAIN: Stronger real-slope hill shading; exact red/orange warnings retained.')
    print('OBSTACLES: Schematic mast + original diamond; every red threat retained.')
    print('DECLUTTER: Only non-threat yellow symbols spaced farther apart.')
    print('UNCHANGED: Terrain elevations, geometry, GPS gating, alert thresholds,')
    print('           FAA database, obstacle projections, and alarm logic.')
    print('NEXT: Run tests and build ARM64 image only if they pass.')


if __name__ == '__main__':
    main()
