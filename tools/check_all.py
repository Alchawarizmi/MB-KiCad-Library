#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


def run(args: list[str]) -> None:
    print('\n==>', ' '.join(args), flush=True)
    cp = subprocess.run(args, cwd=ROOT)
    if cp.returncode != 0:
        raise subprocess.CalledProcessError(cp.returncode, args)


def main() -> int:
    ap = argparse.ArgumentParser(description='Run all MB KiCad library quality gates.')
    ap.add_argument('--require-kicad', action='store_true', help='fail if kicad-cli is unavailable')
    args = ap.parse_args()
    try:
        run([PYTHON, '-m', 'unittest', 'discover', '-v'])
        run([PYTHON, 'tools/generate_tables.py', '--check'])
        run([PYTHON, 'tools/generate_component_index.py', '--check'])
        run([PYTHON, 'tools/check_library.py'])
        cmd = [PYTHON, 'tools/validate_with_kicad.py']
        if args.require_kicad:
            cmd.append('--require-kicad')
        run(cmd)
    except subprocess.CalledProcessError as e:
        return e.returncode or 1
    print('\nAll configured checks passed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
