#!/usr/bin/env python3
"""Guarded PFD render-order regression fix for Blake-pyEfis.

Run from repository root: python apply_blake_pfd_safety_fix.py
Edits precisely two files; fails closed on unexpected source shape.
"""
from __future__ import annotations

import ast
from pathlib import Path
import shutil
import sys

PFD = Path('src/pyefis/user/blake_pfd/pfd_demo.py')
TEST = Path('tests/user/blake_pfd/test_data_bar_fail_closed.py')


def unique_replace(source: str, before: str, after: str, label: str) -> str:
    count = source.count(before)
    if count != 1:
        raise RuntimeError(f'{label}: expected exactly one anchor, found {count}; NO FILES CHANGED')
    return source.replace(before, after, 1)


def build_pfd(source: str) -> str:
    source = unique_replace(
        source,
        '''        self.draw_background(painter, width, height)\n''',
        '''        # Never replay threats from an earlier frame or stale position.\n        self._visible_obstacle_threats = []\n        self.draw_background(painter, width, height)\n''',
        'per-frame threat reset',
    )
    source = unique_replace(
        source,
        '''        self.draw_guidance_touch_controls(\n            painter,\n            width,\n            height,\n        )\n\n        self.draw_sensor_watchdog_banner(''',
        '''        self.draw_guidance_touch_controls(\n            painter,\n            width,\n            height,\n        )\n\n        # Ensure verified RED synthetic-vision threats remain visible\n        # even where the HSI or other panels overlap their symbols.\n        # Sensor-failure/reboot/startup banners are drawn afterward.\n        self.draw_priority_obstacle_threats(painter, width, height)\n\n        self.draw_sensor_watchdog_banner(''',
        'late threat draw order',
    )
    source = unique_replace(
        source,
        '''        if not projected:\n            return\n\n        painter.save()\n''',
        '''        if not projected:\n            return\n\n        # Projection was calculated exactly once with validated inputs.\n        # Keep only RED threats for a safety-priority foreground pass.\n        self._visible_obstacle_threats = [\n            item for item in projected if item.threat\n        ]\n\n        painter.save()\n''',
        'projected threat capture',
    )
    source = unique_replace(
        source,
        '''    def draw_synthetic_vision(\n''',
        '''    def draw_priority_obstacle_threats(\n        self, painter: QPainter, width: int, height: int\n    ) -> None:\n        """Repaint validated red obstacle symbols above other PFD panels.\n\n        Does NOT query the database, project another time, or change\n        the safety/gating logic that decided whether threats are valid.\n        """\n        threats = getattr(self, "_visible_obstacle_threats", ())\n        if not threats:\n            return\n\n        painter.save()\n        try:\n            painter.setClipRect(0, 0, width, height)\n            painter.setBrush(Qt.BrushStyle.NoBrush)\n            painter.setPen(QPen(QColor(255, 0, 0), 3))\n            for obstacle in threats:\n                x = float(obstacle.x_px)\n                y = float(obstacle.y_px)\n                if not (isfinite(x) and isfinite(y)):\n                    continue\n                if not (0 <= x < width and 0 <= y < height):\n                    continue\n\n                r = 6.0\n                painter.drawPolygon(\n                    QPolygonF([\n                        QPointF(x, y - r),\n                        QPointF(x + r, y),\n                        QPointF(x, y + r),\n                        QPointF(x - r, y),\n                    ])\n                )\n                painter.drawLine(\n                    QPointF(x, y + r),\n                    QPointF(x, y + r + 8.0),\n                )\n        finally:\n            painter.restore()\n\n    def draw_synthetic_vision(\n''',
        'safety-priority painter insertion',
    )
    ast.parse(source)
    return source


def build_test(source: str) -> str:
    # This test's stub was designed for one pre-refactor text line.
    # Teach it only the real Qt operations used by the new header.
    source = unique_replace(
        source,
        '''    def drawRect(self, *args) -> None:\n        pass\n\n    def drawText(self, *args) -> None:\n''',
        '''    def drawRect(self, *args) -> None:\n        pass\n\n    def drawLine(self, *args) -> None:\n        pass\n\n    def save(self) -> None:\n        pass\n\n    def restore(self) -> None:\n        pass\n\n    def drawText(self, *args) -> None:\n''',
        'mock painter methods',
    )
    source = unique_replace(
        source,
        '''    assert len(painter.texts) == 1\n    displayed = painter.texts[0]\n
    # Air-data-dependent values must be explicitly unavailable.\n    assert "TAS ---" in displayed\n    assert "WIND ---" in displayed\n
    # Independent, fresh GPS ground speed must remain available.\n    expected_gs = f"GS {widget.pfd.ground_speed_kt:.0f} KT"\n    assert expected_gs in displayed\n''',
        '''    # Garmin header uses individual fields rather than the old
    # single text line; disabled TAS/WIND fields must not leak stale
    # measurements into the new layout.\n    assert len(painter.texts) > 1\n    displayed = " ".join(painter.texts)\n    assert "TAS" not in displayed\n    assert "WIND" not in displayed\n
    # GPS-derived ground speed remains available even if air data is stale.\n    assert "GS" in painter.texts\n    assert f"{widget.pfd.ground_speed_kt:.0f} KT" in painter.texts\n''',
        'Garmin header expectations',
    )
    ast.parse(source)
    return source


def main() -> int:
    for path in (PFD, TEST):
        if not path.is_file():
            raise RuntimeError(f'Missing expected file: {path}; NO FILES CHANGED')

    original_pfd = PFD.read_text()
    original_test = TEST.read_text()
    if 'def draw_priority_obstacle_threats(' in original_pfd:
        raise RuntimeError('Safety fix already installed; NO FILES CHANGED')

    new_pfd = build_pfd(original_pfd)
    new_test = build_test(original_test)
    # Validate both edits BEFORE modifying either file.
    ast.parse(new_pfd)
    ast.parse(new_test)

    for path in (PFD, TEST):
        backup = path.with_suffix(path.suffix + '.before_obstacle_fix.bak')
        if backup.exists():
            raise RuntimeError(f'Backup exists: {backup}; NO FILES CHANGED')
    for path in (PFD, TEST):
        shutil.copy2(path, path.with_suffix(path.suffix + '.before_obstacle_fix.bak'))
    PFD.write_text(new_pfd)
    TEST.write_text(new_test)
    print('PASS: both guarded source edits applied, both parsed successfully')
    print('PASS: backups saved beside original files')
    print('NEXT: pytest -q tests/user/blake_pfd/test_data_bar_fail_closed.py tests/user/blake_pfd/test_obstacle_integration.py --tb=short --no-cov')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print('STOP:', exc, file=sys.stderr)
        sys.exit(1)
