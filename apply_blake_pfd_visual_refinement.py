#!/usr/bin/env python3
"""Guarded, visual-only refinements for Blake PFD (Oct 2026 snapshot).

Place in repository root and run: python apply_blake_pfd_visual_refinement.py
This changes src/pyefis/user/blake_pfd/pfd_demo.py only and saves a backup.
"""
from __future__ import annotations

import ast
from pathlib import Path
import sys

TARGET = Path("src/pyefis/user/blake_pfd/pfd_demo.py")
BACKUP = TARGET.with_name("pfd_demo.py.before_visual_refinement.bak")


def unique_replace(text: str, old: str, new: str, label: str) -> str:
    n = text.count(old)
    if n != 1:
        raise RuntimeError(f"{label}: expected exactly 1 match; found {n}. No changes written.")
    return text.replace(old, new, 1)


def edit_function(source: str, name: str, fn):
    tag = f"    def {name}("
    pos = source.find(tag)
    if pos < 0 or source.find(tag, pos + 1) >= 0:
        raise RuntimeError(f"Could not uniquely find {name}; no changes written")
    end = source.find("\n    def ", pos + len(tag))
    if end < 0:
        raise RuntimeError(f"Could not find end of {name}; no changes written")
    before = source[pos:end]
    after = fn(before)
    if before == after:
        raise RuntimeError(f"No changes made in {name}; no changes written")
    return source[:pos] + after + source[end:]


def hits(fn: str) -> str:
    fn = unique_replace(fn, "        for box in reversed(\n            state.boxes\n        ):",
                        "        # Fewer, smaller, low-opacity HITS gates keep the pitch ladder legible.\n        for box in reversed(\n            state.boxes[-4:]\n        ):", "HITS gate count")
    fn = unique_replace(fn, "                box.width_fraction\n                * width\n", "                box.width_fraction\n                * width * 0.62\n", "HITS width")
    fn = unique_replace(fn, "                box.height_fraction\n                * height\n", "                box.height_fraction\n                * height * 0.62\n", "HITS height")
    fn = unique_replace(fn, "                1.6\n                - box.depth_fraction\n                * 0.5", "                1.25\n                - box.depth_fraction\n                * 0.35", "HITS pen width")
    fn = unique_replace(fn, "                155\n                - box.depth_fraction\n                * 65", "                100\n                - box.depth_fraction\n                * 55", "HITS opacity")
    return fn


def right_panel(fn: str) -> str:
    return unique_replace(fn, "QBrush(QColor(8, 8, 10, 210))",
                          "QBrush(QColor(8, 12, 20, 255))", "opaque right panel")


def terrain(fn: str) -> str:
    # Keep the terrain source, terrain elevation, clearance, and warning color.
    head = fn[:fn.index("        # GLASS_PANEL_NO_BRUSH")]
    return head + '''        # A dedicated status row between engine gauges and the local map.
        # Do not turn fallback terrain into an operational terrain source.
        box_x, box_y, box_w, box_h = 10, 275, 160, 29
        if terrain_state.warning_level == "red":
            color = QColor(255, 40, 40)
        elif terrain_state.warning_level == "yellow" or not self.real_terrain_enabled:
            # A fallback source must not look like verified real terrain.
            color = QColor(255, 220, 0)
        else:
            color = QColor(0, 220, 130)

        painter.fillRect(box_x, box_y, box_w, box_h, QColor(4, 8, 14, 245))
        painter.setPen(QPen(color, 1))
        painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        painter.drawRect(box_x, box_y, box_w, box_h)

        source_label = "SRTM" if self.real_terrain_enabled else "FALLBACK"
        painter.setFont(QFont("Arial", 8, QFont.Weight.Bold))
        painter.setPen(color)
        painter.drawText(box_x + 5, box_y + 12, f"TERRAIN [{source_label}]")
        painter.setFont(QFont("Arial", 7, QFont.Weight.Bold))
        painter.setPen(QColor(240, 240, 240))
        painter.drawText(
            box_x + 5, box_y + 25,
            f"ELEV {terrain_state.terrain_elevation_ft:.0f} FT  CLR {terrain_state.clearance_ft:.0f} FT",
        )

'''


def obstacle(fn: str) -> str:
    # Keep the unavailable warning or highest-priority nearby obstacle.
    head = fn[:fn.index("        # GLASS_PANEL_NO_BRUSH")]
    return head + '''        # This row no longer covers the map or the terrain status.
        box_x, box_y, box_w, box_h = 10, 309, 160, 30
        if not obstacle_state.ok:
            color = QColor(255, 180, 0)
            title = "OBST DATA"
            detail = "UNAVAILABLE"
        elif not obstacle_state.nearby:
            return
        else:
            color = (
                QColor(255, 0, 0) if obstacle_state.warning
                else QColor(255, 220, 0)
            )
            obstacle = obstacle_state.nearby[0]
            title = "OBSTACLE"
            detail = (
                f"{obstacle.ident[:10]}  {obstacle.distance_nm:.1f}NM"
                f"  {obstacle.bearing_deg:.0f}°"
            )

        painter.fillRect(box_x, box_y, box_w, box_h, QColor(4, 8, 14, 245))
        painter.setPen(QPen(color, 1))
        if hasattr(painter, "setBrush"):
            painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        painter.drawRect(box_x, box_y, box_w, box_h)
        painter.setFont(QFont("Arial", 8, QFont.Weight.Bold))
        painter.setPen(color)
        painter.drawText(box_x + 5, box_y + 12, title)
        painter.setFont(QFont("Arial", 7, QFont.Weight.Bold))
        painter.drawText(box_x + 5, box_y + 26, detail)

'''


def map_panel(fn: str) -> str:
    fn = unique_replace(fn, "        box_y = 385\n        box_w = 170\n        box_h = 180",
                        "        box_y = 350\n        box_w = 170\n        box_h = 215", "map geometry")
    return fn


def small_overlay(fn: str) -> str:
    return unique_replace(fn, "            box_y = 385\n            box_w = 170\n            box_h = 180",
                          "            box_y = 350\n            box_w = 170\n            box_h = 215", "overlay map geometry")


def paint(fn: str) -> str:
    # IntersectClip never expands beyond the guarded flight viewport.
    target = '''            self.draw_hits_guidance(
                painter,
                layout.flight_view.width,
                layout.flight_view.height,
            )

            self.draw_flight_director('''
    replacement = '''            # Keep HITS outside the airspeed/altitude tapes and HSI.
            # The original validated navigation gate remains unchanged.
            painter.save()
            painter.setClipRect(
                QRectF(
                    100, 36,
                    max(0, layout.flight_view.width - 200),
                    max(0, layout.flight_view.height * 0.53),
                ),
                Qt.ClipOperation.IntersectClip,
            )
            self.draw_hits_guidance(
                painter,
                layout.flight_view.width,
                layout.flight_view.height,
            )
            painter.restore()

            self.draw_flight_director('''
    fn = unique_replace(fn, target, replacement, "HITS clipping")

    target = '''            self.draw_moving_map_overlay(
                painter,
                map_state,
                width,
                height,
            )'''
    replacement = '''            painter.save()
            painter.setClipRect(5, 350, 170, 215)
            self.draw_moving_map_overlay(
                painter,
                map_state,
                width,
                height,
            )
            painter.restore()'''
    fn = unique_replace(fn, target, replacement, "map clipping")

    target = '''            self.draw_weather_overlay(
                painter,
                weather_state,
                width,
                height,
            )'''
    replacement = '''            painter.save()
            painter.setClipRect(5, 372, 170, 193)
            self.draw_weather_overlay(
                painter,
                weather_state,
                width,
                height,
            )
            painter.restore()'''
    fn = unique_replace(fn, target, replacement, "weather clipping")

    target = '''            self.draw_traffic_overlay(
                painter,
                stratux_state,
                width,
                height,
            )'''
    replacement = '''            painter.save()
            painter.setClipRect(5, 372, 170, 193)
            self.draw_traffic_overlay(
                painter,
                stratux_state,
                width,
                height,
            )
            painter.restore()'''
    fn = unique_replace(fn, target, replacement, "traffic clipping")
    return fn


def main() -> int:
    if not TARGET.is_file():
        print(f"ERROR: Run this script from Blake-pyEfis root; missing {TARGET}")
        return 1

    original = TARGET.read_text(encoding="utf-8")
    if "# VISUAL_REFINEMENT_20261008" in original:
        print("Already applied: no changes needed")
        return 0

    try:
        updated = original
        for name, editor in (
            ("draw_hits_guidance", hits),
            ("draw_route_overlay", right_panel),
            ("draw_selected_airport_info", right_panel),
            ("draw_terrain_status_box", terrain),
            ("draw_obstacle_overlay", obstacle),
            ("draw_moving_map_overlay", map_panel),
            ("draw_traffic_overlay", small_overlay),
            ("draw_weather_overlay", small_overlay),
            ("paintEvent", paint),
        ):
            updated = edit_function(updated, name, editor)
        updated = updated.replace("    def draw_hits_guidance(",
                                  "    # VISUAL_REFINEMENT_20261008\n    def draw_hits_guidance(", 1)
        ast.parse(updated, filename=str(TARGET))
    except (RuntimeError, SyntaxError, ValueError) as exc:
        print(f"STOPPED without editing: {exc}")
        return 1

    if BACKUP.exists():
        print(f"STOPPED: existing backup {BACKUP} would be overwritten")
        return 1
    BACKUP.write_text(original, encoding="utf-8")
    TARGET.write_text(updated, encoding="utf-8")
    print("PASS: 9 guarded visual changes applied; updated Python syntax parses")
    print(f"PASS: original source backed up at {BACKUP}")
    print("UNCHANGED: sensor validity, navigation calculations, obstacle threat logic")
    print("NEXT: pytest -q tests/user/blake_pfd/test_data_bar_fail_closed.py tests/user/blake_pfd/test_obstacle_integration.py --tb=short --no-cov")
    return 0


if __name__ == "__main__":
    sys.exit(main())
