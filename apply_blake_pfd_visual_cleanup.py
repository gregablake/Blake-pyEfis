#!/usr/bin/env python3
"""Guarded second-pass VISUAL-ONLY clean-up for Blake PFD.

Place this script at repository ROOT, alongside pyproject.toml, then run:
    python apply_blake_pfd_visual_cleanup.py

Requires the Oct-8 visual refinement already applied. Changes only
src/pyefis/user/blake_pfd/pfd_demo.py. Saves a timestamp-independent
non-overwriting backup. Safe to re-run: reports already-applied.
"""
from __future__ import annotations

import ast
from pathlib import Path
import sys

TARGET = Path("src/pyefis/user/blake_pfd/pfd_demo.py")
BACKUP = TARGET.with_name("pfd_demo.py.before_visual_cleanup.bak")
MARKER = "# VISUAL_CLEANUP_20261009"


def one(src: str, old: str, new: str, label: str) -> str:
    n = src.count(old)
    if n != 1:
        raise RuntimeError(f"{label}: expected one match, found {n}; nothing written")
    return src.replace(old, new, 1)


def function(src: str, name: str, updater) -> str:
    tag = f"    def {name}("
    start = src.find(tag)
    if start < 0 or src.find(tag, start + 1) != -1:
        raise RuntimeError(f"Cannot uniquely locate {name}; nothing written")
    end = src.find("\n    def ", start + 1)
    if end < 0:
        raise RuntimeError(f"Cannot locate end of {name}; nothing written")
    before = src[start:end]
    after = updater(before)
    if before == after:
        raise RuntimeError(f"No changes in {name}; nothing written")
    return src[:start] + after + src[end:]


def hits(s: str) -> str:
    s = one(s, "state.boxes[-4:]", "state.boxes[-3:]", "HITS gate count")
    s = one(s, "* width * 0.62", "* width * 0.50", "HITS gate width")
    s = one(s, "* height * 0.62", "* height * 0.50", "HITS gate height")
    s = one(s, "                100\n                - box.depth_fraction\n                * 55",
            "                84\n                - box.depth_fraction\n                * 44", "HITS opacity")
    return s


def flight_director(s: str) -> str:
    s = one(s, "horizontal_bar_half_width = 55.0", "horizontal_bar_half_width = 40.0", "flight director half-width")
    s = one(s, "vertical_bar_half_height = 42.0", "vertical_bar_half_height = 32.0", "flight director half-height")
    s = one(s, "center_gap = 12.0", "center_gap = 13.0", "flight director center gap")
    s = one(s, "                6,\n            )\n        )", "                3,\n            )\n        )", "flight director pen thickness")
    return s


def map_panel(s: str) -> str:
    # Keep map dots, geometry and airport hit-test marker positions unchanged.
    s = one(s, '                "Arial",\n                7,\n                QFont.Weight.Bold,',
            '                "Arial",\n                8,\n                QFont.Weight.Bold,', "map tabs larger font")
    s = one(s, "                        45,\n                        45,\n                        50,\n                        235,",
            "                        20,\n                        65,\n                        88,\n                        255,", "selected map tab background")
    s = one(s, "                        12,\n                        12,\n                        15,\n                        220,",
            "                        12,\n                        24,\n                        36,\n                        250,", "unselected map tab background")
    # Keep important highlights/selectable symbols and declutter *labels only*.
    s = one(s, "        for airport in map_state.airports:",
            "        # Label declutter affects text only: every airport marker is still drawn.\n"
            "        placed_airport_labels: list[tuple[int, int]] = []\n"
            "        for airport in map_state.airports:", "airport declutter state")
    s = one(s, """            painter.drawText(
                airport_x + 6,
                airport_y,
                airport.ident,
            )""", """            # Labels near ownship or previous labels are omitted to keep
            # the 170px inset legible; selected/touched labels always show.
            label_priority = is_selected or is_touch_selected
            away_from_ownship = (
                abs(airport_x - center_x) > 20
                or abs(airport_y - center_y) > 20
            )
            not_colliding = all(
                abs(airport_x - px) >= 29
                or abs(airport_y - py) >= 13
                for px, py in placed_airport_labels
            )
            if label_priority or (away_from_ownship and not_colliding):
                painter.drawText(
                    airport_x + 6,
                    airport_y,
                    airport.ident,
                )
                placed_airport_labels.append((airport_x, airport_y))""", "airport text-only declutter")
    return s


def weather(s: str) -> str:
    # Align precipitation sampling with moving-map/traffic plotting (below tabs).
    s = one(s, """            center_y = (
                box_y
                + box_h / 2.0
            )""", """            center_y = (
                plot_y
                + plot_h / 2.0
            )""", "weather map center")
    s = one(s, """                    box_w,
                    box_h,
                )
                * 0.42""", """                    box_w,
                    plot_h,
                )
                * 0.42""", "weather map radius")
    return s


def paint(s: str) -> str:
    early = """        if declutter_level <= 0 and features.show_route:
            self.draw_route_overlay(painter, width, height)

        if declutter_level <= 0 and features.show_airport_info:
            self.draw_selected_airport_info(painter, width, height)

"""
    s = one(s, early, "", "move right-panel compositing")
    anchor = """        # Ensure verified RED synthetic-vision threats remain visible
        # even where the HSI or other panels overlap their symbols.
"""
    late = """        # VISUAL_CLEANUP_20261009: Paint opaque right information panels
        # AFTER the other noncritical graphic overlays. This prevents
        # later geometry/labels from bleeding through those panels.
        # Validated obstacle threats and safety banners remain ABOVE them.
        if declutter_level <= 0 and (features.show_route or features.show_airport_info):
            painter.fillRect(width - 6, 48, 6, 275, QColor(8, 12, 20, 255))
        if declutter_level <= 0 and features.show_route:
            self.draw_route_overlay(painter, width, height)
        if declutter_level <= 0 and features.show_airport_info:
            self.draw_selected_airport_info(painter, width, height)

"""
    return one(s, anchor, late + anchor, "right-panel final layering")


def main() -> int:
    if not TARGET.is_file():
        print(f"STOP: run from repository root; missing {TARGET}")
        return 1
    original = TARGET.read_text(encoding="utf-8")
    if MARKER in original:
        print("ALREADY APPLIED: no changes made")
        return 0
    if "# Fewer, smaller, low-opacity HITS gates" not in original:
        print("STOP: the previous visual refinement was not found; no changes made")
        return 1
    if BACKUP.exists():
        print(f"STOP: would overwrite existing backup {BACKUP}; no changes made")
        return 1
    try:
        updated = original
        for name, editor in (
            ("draw_hits_guidance", hits),
            ("draw_flight_director", flight_director),
            ("draw_moving_map_overlay", map_panel),
            ("draw_weather_overlay", weather),
            ("paintEvent", paint),
        ):
            updated = function(updated, name, editor)
        ast.parse(updated, filename=str(TARGET))
    except (RuntimeError, SyntaxError, ValueError) as exc:
        print(f"STOP: {exc}")
        return 1

    BACKUP.write_text(original, encoding="utf-8")
    TARGET.write_text(updated, encoding="utf-8")
    print("PASS: five guarded visual cleanups applied; Python syntax valid")
    print(f"PASS: backup saved to {BACKUP}")
    print("UNCHANGED: sensor-validity gates, navigation calculations, traffic and obstacle safety logic")
    print("NEXT: run focused integration tests before rebuilding")
    return 0


if __name__ == "__main__":
    sys.exit(main())
