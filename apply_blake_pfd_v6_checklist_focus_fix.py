#!/usr/bin/env python3
"""Keep V6 scenic demos on the PFD instead of automatically switching to RUNUP.

Applies only to exact V6 source; creates a backup and a focused regression test.
No changes to actual checklist content, normal/hardware behavior, or safety alerts.
"""
from __future__ import annotations

import ast
import hashlib
import os
from pathlib import Path
import sys
import tempfile
from time import strftime

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / 'src/pyefis/user/blake_pfd/pfd_demo.py'
TEST = ROOT / 'tests/user/blake_pfd/test_v6_checklist_focus.py'
EXPECTED_V6 = '4788229035a6902a69b7214f8600178fadeafc82d26896ad7fab4c8fab1ef463'

OLD_METHOD_ANCHOR = '''    def register_pages(self) -> None:\n'''
NEW_METHOD = '''    def _automatic_checklist_popup_allowed(self) -> bool:
        """Disable only automatic checklist takeovers in V6 demo scenes.

        Manual navigation to the checklist and ordinary/hardware flight
        behavior remain unchanged. This is UI-only; no alert gate is altered.
        """
        return not (
            not self.use_hardware
            and os.environ.get("BLAKE_PFD_V6_VISUALS") == "1"
            and (
                os.environ.get("BLAKE_PFD_MOUNTAIN_DEMO") == "1"
                or os.environ.get("BLAKE_PFD_SCENIC_DEMO") == "1"
            )
        )

'''
OLD_POPUP = '''            if self.checklist_state.should_popup:
                self.page_manager.set_page(
                    "ENGINE_CHECKLIST"
                )
'''
NEW_POPUP = '''            if (
                self.checklist_state.should_popup
                and self._automatic_checklist_popup_allowed()
            ):
                self.page_manager.set_page(
                    "ENGINE_CHECKLIST"
                )
'''
TEST_CONTENT = '''"""V6 scenic PFD stays visible; real checklist behavior remains unchanged."""
import pytest
from types import SimpleNamespace
from pyefis.user.blake_pfd.pfd_demo import BlakePfdDemo


@pytest.mark.parametrize(
    "v6, mountain, scenic, hardware, allowed",
    [
        ("1", "1", "0", False, False),
        ("1", "0", "1", False, False),
        ("1", "0", "0", False, True),
        ("0", "1", "0", False, True),
        ("1", "1", "0", True, True),
        ("0", "0", "0", True, True),
    ],
)
def test_automatic_checklist_takes_over_only_outside_scenic_demo(
    monkeypatch, v6, mountain, scenic, hardware, allowed,
):
    monkeypatch.setenv("BLAKE_PFD_V6_VISUALS", v6)
    monkeypatch.setenv("BLAKE_PFD_MOUNTAIN_DEMO", mountain)
    monkeypatch.setenv("BLAKE_PFD_SCENIC_DEMO", scenic)
    widget_stub = SimpleNamespace(use_hardware=hardware)
    assert BlakePfdDemo._automatic_checklist_popup_allowed(widget_stub) is allowed
'''


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_write(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.blake_v6_focus_', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as handle:
            handle.write(data)
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main() -> None:
    if not TARGET.is_file():
        raise RuntimeError(f'Missing source: {TARGET.relative_to(ROOT)}')
    original = TARGET.read_bytes()
    source = original.decode('utf-8')
    changed = NEW_METHOD in source and NEW_POPUP in source
    if not changed and sha(original) != EXPECTED_V6:
        raise RuntimeError(
            'SAFETY STOP: pfd_demo.py does not match V6. '
            'Do not overwrite local changes; send this message back.'
        )
    if not changed:
        if source.count(OLD_METHOD_ANCHOR) != 1 or source.count(OLD_POPUP) != 1:
            raise RuntimeError('SAFETY STOP: cannot locate unique checklist switch')
        upgraded = source.replace(OLD_METHOD_ANCHOR, NEW_METHOD + OLD_METHOD_ANCHOR, 1)
        upgraded = upgraded.replace(OLD_POPUP, NEW_POPUP, 1)
        ast.parse(upgraded, filename=str(TARGET))
    else:
        upgraded = source
        if OLD_POPUP in source:
            raise RuntimeError('SAFETY STOP: duplicate checklist logic found')
        ast.parse(upgraded, filename=str(TARGET))

    expected_test = TEST_CONTENT.encode('utf-8')
    ast.parse(TEST_CONTENT, filename=str(TEST))
    if TEST.exists() and TEST.read_bytes() != expected_test:
        raise RuntimeError('SAFETY STOP: existing test differs; not overwriting')

    if not changed:
        backup = TARGET.with_name(TARGET.name + '.before_v6_checklist_' + strftime('%Y%m%d_%H%M%S') + '.bak')
        if backup.exists():
            raise RuntimeError('SAFETY STOP: backup path exists')
        backup.write_bytes(original)
        safe_write(TARGET, upgraded.encode('utf-8'))
        print('BACKUP:', backup.relative_to(ROOT))
        print('PASS: prevented repeated RUNUP popup only in V6 scenic simulations')
    else:
        print('PASS: V6 checklist focus correction already installed')
    if not TEST.exists():
        safe_write(TEST, expected_test)
        print('PASS: added focused checklist regression tests')
    print('UNCHANGED: hardware checklist behavior, manual pages, FAA/terrain warnings')
    print('NEXT: run focused tests and relaunch existing ARM64 container; no rebuild')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'INSTALL ERROR: {exc}', file=sys.stderr)
        sys.exit(1)
