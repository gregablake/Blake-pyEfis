#!/usr/bin/env python3
"""Guarded visual-only terrain shading update for Blake PFD.

Run in the Blake-pyEfis repository root:
    python apply_blake_pfd_terrain_shading.py

This patch changes only paint-time triangle shading in pfd_demo.py.
It does not modify the terrain sampling, projection, warning classification,
alert thresholds, GPS validity checks, or obstacle detection code.
"""

from __future__ import annotations

import ast
import os
from pathlib import Path

SOURCE = Path('src/pyefis/user/blake_pfd/pfd_demo.py')
BACKUP = SOURCE.with_name('pfd_demo.py.before_terrain_shading.bak')
MARKER = 'BLAKE_TERRAIN_VISUAL_SHADING_V1'

OLD_SETUP = '''        terrain_pen = QPen(
            QColor(
                35,
                35,
                35,
            ),
            1,
        )
'''
NEW_SETUP = '''        # BLAKE_TERRAIN_VISUAL_SHADING_V1
        # Visual enhancement only: retain real SRTM geometry and
        # all terrain warning classifications without alteration.
        # Normalize elevation within the *currently displayed* mesh;
        # this changes color brightness, never terrain height.
        terrain_elevations = tuple(
            vertex.elevation_ft
            for vertex in rebased_surface.vertices
        )
        minimum_terrain_elevation = min(terrain_elevations)
        terrain_elevation_span = max(
            1.0,
            max(terrain_elevations) - minimum_terrain_elevation,
        )
'''

OLD_PEN = '''        painter.setPen(
            terrain_pen
        )
'''
NEW_PEN = '''        # Do not draw a dark wireframe over the terrain. The pen is
        # instead set to each triangle's own shaded fill color below,
        # slightly covering anti-aliased gaps between mesh faces.
'''

OLD_PAINT = '''            painter.setBrush(
                brush
            )

            painter.drawConvexPolygon(
                polygon
            )
'''
NEW_PAINT = '''            # Compute a light-facing normal from the true rebased
            # triangle geometry. Exaggeration is applied to *light*
            # contrast only; vertex heights remain unmodified.
            source_triangle = rebased_surface.triangles[index]
            a = rebased_surface.vertices[source_triangle.first_index]
            b = rebased_surface.vertices[source_triangle.second_index]
            c = rebased_surface.vertices[source_triangle.third_index]

            ab_east = b.east_ft - a.east_ft
            ab_north = b.north_ft - a.north_ft
            ab_up = b.up_ft - a.up_ft
            ac_east = c.east_ft - a.east_ft
            ac_north = c.north_ft - a.north_ft
            ac_up = c.up_ft - a.up_ft

            normal_east = ab_north * ac_up - ab_up * ac_north
            normal_north = ab_up * ac_east - ab_east * ac_up
            normal_up = ab_east * ac_north - ab_north * ac_east
            if normal_up < 0.0:
                normal_east = -normal_east
                normal_north = -normal_north
                normal_up = -normal_up

            # Amplifying lighting response slightly helps gentle
            # terrain read clearly without inventing elevations.
            light_east = 3.0 * normal_east
            light_north = 3.0 * normal_north
            light_up = normal_up
            normal_magnitude = (
                light_east * light_east
                + light_north * light_north
                + light_up * light_up
            ) ** 0.5
            if normal_magnitude > 0.0:
                illumination = (
                    light_east * 0.53
                    + light_north * 0.31
                    + light_up * 0.79
                ) / normal_magnitude
            else:
                illumination = 0.79

            mean_elevation = (
                a.elevation_ft + b.elevation_ft + c.elevation_ft
            ) / 3.0
            relative_height = (
                (mean_elevation - minimum_terrain_elevation)
                / terrain_elevation_span
            )
            brightness = (
                0.80
                + 0.24 * illumination
                + 0.15 * (relative_height - 0.5)
            )
            # Keep CAUTION, WARNING and CRITICAL colors unmistakable.
            if warning_level in ("WARNING", "CRITICAL"):
                brightness = max(0.88, brightness)
            brightness = max(0.78, min(1.13, brightness))

            base_color = brush.color()
            shaded_color = QColor(
                min(255, max(0, round(base_color.red() * brightness))),
                min(255, max(0, round(base_color.green() * brightness))),
                min(255, max(0, round(base_color.blue() * brightness))),
            )
            painter.setPen(QPen(shaded_color, 0.8))
            painter.setBrush(QBrush(shaded_color))

            painter.drawConvexPolygon(
                polygon
            )
'''


def apply() -> None:
    if not SOURCE.is_file():
        raise SystemExit(f'ERROR: Source file not found: {SOURCE} (run from repository root)')

    original = SOURCE.read_text(encoding='utf-8')
    if MARKER in original:
        print('ALREADY APPLIED: Terrain shading patch is present; no files changed.')
        return

    patches = (
        ('terrain setup', OLD_SETUP, NEW_SETUP),
        ('wireframe pen', OLD_PEN, NEW_PEN),
        ('triangle paint', OLD_PAINT, NEW_PAINT),
    )
    modified = original
    for label, before, after in patches:
        count = modified.count(before)
        if count != 1:
            raise SystemExit(
                f'GUARD FAILED: Expected one {label} code block; found {count}. '
                'No files changed.'
            )
        modified = modified.replace(before, after, 1)

    before_tree = ast.parse(original, filename=str(SOURCE))
    after_tree = ast.parse(modified, filename=str(SOURCE))

    # Confirm that only draw_synthetic_terrain changed structurally.
    def without_terrain_draw(tree: ast.AST) -> str:
        import copy
        tree = copy.deepcopy(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == 'BlakePfdDemo':
                for index, item in enumerate(node.body):
                    if isinstance(item, ast.FunctionDef) and item.name == 'draw_synthetic_terrain':
                        node.body[index] = ast.Pass()
        return ast.dump(tree, include_attributes=False)

    if without_terrain_draw(before_tree) != without_terrain_draw(after_tree):
        raise SystemExit('GUARD FAILED: Unexpected change outside terrain drawing; no files changed.')

    if BACKUP.exists():
        raise SystemExit(f'GUARD FAILED: Backup already exists: {BACKUP}. No files changed.')

    # Backup is created before installing the checked file.
    BACKUP.write_text(original, encoding='utf-8')
    temporary = SOURCE.with_name('pfd_demo.py.terrain_shading.tmp')
    try:
        temporary.write_text(modified, encoding='utf-8')
        ast.parse(temporary.read_text(encoding='utf-8'), filename=str(temporary))
        os.replace(temporary, SOURCE)
    finally:
        temporary.unlink(missing_ok=True)

    print('PASS: Guarded real-terrain visual shading applied; Python syntax valid.')
    print(f'PASS: Original source backed up to {BACKUP}')
    print('UNCHANGED: Actual terrain heights, mesh geometry, hazard classifications,')
    print('           warning thresholds, sensor-validity gates, and obstacles.')
    print('NEXT: Run focused tests before rebuilding the ARM64 emulator.')


if __name__ == '__main__':
    apply()
