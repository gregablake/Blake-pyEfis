#!/usr/bin/env python3
"""Install optional, simulator-only KHAO->KCVG visual demonstration scene.

Usage (from Blake-pyEfis repo root):
    python apply_blake_pfd_khao_scenic_demo.py

The normal simulator remains unchanged unless BLAKE_PFD_SCENIC_DEMO=1.
Hardware-mode sensor code and terrain/obstacle alert logic are untouched.
Coordinates are a static demo location southwest of KHAO, not a flight model.
"""
from __future__ import annotations

import ast
import os
from datetime import datetime
from pathlib import Path

SOURCE = Path('src/pyefis/user/blake_pfd/sensors_sim.py')
MARKER = 'BLAKE_PFD_KHAO_SCENIC_DEMO_V1'
OLD = '''        gps_lat_deg = 39.1031
        gps_lon_deg = -84.5120

        profile = self.config.simulation.profile
'''
NEW = '''        gps_lat_deg = 39.1031
        gps_lon_deg = -84.5120

        # BLAKE_PFD_KHAO_SCENIC_DEMO_V1
        # Opt-in DEMO ONLY: no actual aircraft movement is simulated.
        # A point southwest of KHAO, facing generally toward KCVG.
        # This only changes simulated sensor output. Real SRTM/FAA
        # positions and warning/clearance algorithms are untouched.
        if os.environ.get("BLAKE_PFD_SCENIC_DEMO") == "1":
            gps_lat_deg = 39.3450
            gps_lon_deg = -84.5320
            altitude_ft += 900.0  # 2100 +/- 80 ft MSL in level mode
            heading_deg = 200.0 + sin(elapsed_s * 0.12) * 8.0
            gps_track_deg = heading_deg

        profile = self.config.simulation.profile
'''


def main() -> None:
    if not SOURCE.is_file():
        raise SystemExit('STOP: Run in Blake-pyEfis repository root (sensors_sim.py missing).')
    original = SOURCE.read_text(encoding='utf-8')
    if MARKER in original:
        print('ALREADY INSTALLED: optional KHAO scene; no changes made.')
        return
    if original.count(OLD) != 1:
        raise SystemExit('STOP: Original simulated GPS block differs; no changes made.')
    if not original.startswith('from __future__ import annotations\n'):
        raise SystemExit('STOP: Unexpected source header; no changes made.')
    if '\nimport os\n' in original or '\nfrom os import' in original:
        raise SystemExit('STOP: Existing os import; inspect first, no changes made.')
    updated = original.replace(
        'from __future__ import annotations\n',
        'from __future__ import annotations\n\nimport os\n', 1,
    ).replace(OLD, NEW, 1)
    try:
        before_ast = ast.parse(original, filename=str(SOURCE))
        after_ast = ast.parse(updated, filename=str(SOURCE))
        # Source's top-level class/function definitions remain identical.
        def defs(tree):
            return [(type(n).__name__, n.name) for n in tree.body
                    if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))]
        assert defs(before_ast) == defs(after_ast)
        assert updated.count(MARKER) == 1
        assert updated.count('if os.environ.get("BLAKE_PFD_SCENIC_DEMO") == "1":') == 1
    except (SyntaxError, AssertionError) as exc:
        raise SystemExit(f'STOP: Validation failed: {exc}; no changes made.') from None
    backup = SOURCE.with_name(SOURCE.name + '.before_khao_scene_' +
                              datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.bak')
    temp = SOURCE.with_name(SOURCE.name + '.khao_scene.tmp')
    if temp.exists() or backup.exists():
        raise SystemExit('STOP: Backup or temporary path exists; no changes made.')
    backup.write_text(original, encoding='utf-8')
    try:
        temp.write_text(updated, encoding='utf-8')
        ast.parse(temp.read_text(encoding='utf-8'))
        os.replace(temp, SOURCE)
    finally:
        temp.unlink(missing_ok=True)
    print('PASS: Optional KHAO-area demo mode installed; syntax checked.')
    print('BACKUP:', backup)
    print('DEFAULT: Simulator unchanged unless BLAKE_PFD_SCENIC_DEMO=1.')
    print('DEMO: Static location 39.3450, -84.5320; heading 200 deg; ~2100 ft MSL.')
    print('UNCHANGED: Hardware sensors, SRTM/FAA source data, alert calculations, thresholds.')
    print('NEXT: Run simulator tests, then mount sensors_sim.py into Docker (no rebuild).')


if __name__ == '__main__':
    main()
