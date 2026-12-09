#!/usr/bin/env python3
"""Guarded, one-line V15 cadence fix for Blake PFD development simulator.

Keeps actual slow paint events measurable while resetting measured cadence after
long pause/resume gaps. Does not touch terrain, obstacle or warning algorithms.
This is not flight-qualified software.
"""
from __future__ import annotations

import ast
import hashlib
import os
from pathlib import Path
import tempfile
import time

ROOT = Path(__file__).resolve().parent
REL = Path('src/pyefis/user/blake_pfd/pfd_demo.py')
V15_SHA256 = '6a4694754af03f939851b019c65751e2435b8b1502d8325e4af64b3808bcb498'
PATCHED_SHA256 = 'e966fb3701c18a84eb6b4f37e2a9cbe9588132a19d2f2f4c2c1b111ea4d0eac2'
OLD = '0.015 <= frame_interval <= 60.0'
NEW = '0.015 <= frame_interval <= 5.0'

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def main():
    path = ROOT / REL
    if path.is_symlink() or not path.is_file():
        raise SystemExit('SAFETY STOP: expected source is missing or is a symlink: ' + str(REL))
    raw = path.read_bytes()
    # A previous successful run is harmless.
    if sha(raw) == PATCHED_SHA256:
        print('PASS: V15 cadence fix already present; no files changed')
        return
    if sha(raw) != V15_SHA256:
        raise SystemExit('SAFETY STOP: source differs from expected V15; no files changed. SHA256=' + sha(raw))
    before = raw.decode('utf-8')
    if before.count(OLD) != 1:
        raise SystemExit('SAFETY STOP: expected cadence condition missing/duplicated; no files changed')
    # Guard that the specific replacement is in the intended paint-cadence routine.
    start = before.index('    def _v14_record_paint(')
    end = before.index('\n    @staticmethod', start)
    if OLD not in before[start:end]:
        raise SystemExit('SAFETY STOP: cadence condition not found in expected method')
    after = before.replace(OLD, NEW, 1)
    ast.parse(after, filename=str(REL))
    result = after.encode('utf-8')
    if len(result) != len(raw) - len(OLD) + len(NEW) or sha(result) != PATCHED_SHA256:
        raise SystemExit('SAFETY STOP: unexpected patch content or size')
    stamp = time.strftime('%Y%m%d_%H%M%S')
    backup = path.with_name(path.name + '.before_v15_cadence_fix_' + stamp + '.bak')
    # Exclusive backups; no silent overwrite.
    with backup.open('xb') as fh:
        fh.write(raw)
        fh.flush()
        os.fsync(fh.fileno())
    if sha(backup.read_bytes()) != V15_SHA256:
        raise SystemExit('SAFETY STOP: backup verification failed; source unchanged')
    fd, tmp = tempfile.mkstemp(prefix='.v15_cadence_', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as fh:
            fh.write(result)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp, path.stat().st_mode & 0o777)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    if sha(path.read_bytes()) != sha(result):
        raise SystemExit('ERROR: post-install integrity check failed; restore from backup: ' + str(backup))
    print('PASS: V15 paint-cadence pause/resume fix installed')
    print('BACKUP:', backup.relative_to(ROOT))
    print('UNCHANGED: terrain/obstacle algorithms, warning thresholds, GPS freshness checks')
    print('NEXT: bash test_and_launch_v15.sh cincinnati-fast')

if __name__ == '__main__':
    main()
