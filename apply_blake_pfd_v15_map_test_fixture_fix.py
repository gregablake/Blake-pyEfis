#!/usr/bin/env python3
"""Repair only the V15 MAP Qt-test aircraft fixture (not avionics code).

The full-page Qt test originally supplies a SimpleNamespace flight sample
without ground_speed_kt; the existing WarningManager correctly expects that
field. Set an explicit zero groundspeed in the test fixture.
"""
from __future__ import annotations

import ast
import hashlib
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REL = Path('tests/user/blake_pfd/test_v15_map_navigation.py')
EXPECTED_SHA256 = 'ee302cc6ddaba296eeded7751df5f89108fafb83ac2459003e8ad6a1600b7dc5'
OLD = '''    widget.pfd = SimpleNamespace(position_valid=True, latitude_deg=39.3,
                                 longitude_deg=-84.5, track_deg=200.0)
'''
NEW = '''    widget.pfd = SimpleNamespace(position_valid=True, latitude_deg=39.3,
                                 longitude_deg=-84.5, track_deg=200.0,
                                 ground_speed_kt=0.0)
'''


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main():
    target = ROOT / REL
    if target.is_symlink() or not target.is_file():
        raise RuntimeError(f'SAFETY STOP: missing or symlinked test fixture: {REL}')
    original = target.read_bytes()
    decoded = original.decode('utf-8')
    if NEW in decoded and OLD not in decoded:
        print('PASS: MAP Qt-test fixture is already corrected; nothing to change')
        return
    if sha(original) != EXPECTED_SHA256:
        raise RuntimeError('SAFETY STOP: test file has unexpected edits (SHA256=' + sha(original) + '); no changes made')
    if decoded.count(OLD) != 1:
        raise RuntimeError('SAFETY STOP: expected MAP fixture not found exactly once; no changes made')
    modified = decoded.replace(OLD, NEW, 1)
    ast.parse(modified, filename=str(REL))
    payload = modified.encode('utf-8')
    stamp = time.strftime('%Y%m%d_%H%M%S')
    backup = target.with_name(target.name + '.before_groundspeed_fixture_' + stamp + '.bak')
    with backup.open('xb') as f:
        f.write(original)
        f.flush()
        os.fsync(f.fileno())
    if sha(backup.read_bytes()) != EXPECTED_SHA256:
        raise RuntimeError('Backup verification failed; original file left intact')
    fd, temp = tempfile.mkstemp(prefix='.map_fixture_', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(temp, target.stat().st_mode & 0o777)
        os.replace(temp, target)
        if sha(target.read_bytes()) != sha(payload):
            raise RuntimeError('Post-install verification failure; restore from ' + str(backup))
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    print('BACKUP:', backup.relative_to(ROOT))
    print('PASS: MAP test-only ground_speed_kt=0.0 fixture corrected')
    print('UNCHANGED: PFD software, warning manager, terrain, obstacles, sensor checks')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('INSTALL STOPPED:', exc, file=sys.stderr)
        sys.exit(1)
