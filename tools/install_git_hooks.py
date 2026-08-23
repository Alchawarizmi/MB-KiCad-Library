#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    probe = subprocess.run(
        ['git', 'rev-parse', '--show-toplevel'],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    if probe.returncode != 0:
        print('ERROR: this directory is not a valid Git working tree.')
        print('Run git init (or clone the repository) first, then rerun this command.')
        return 1
    try:
        git_root = Path(probe.stdout.strip()).resolve(strict=True)
    except (OSError, RuntimeError):
        print('ERROR: Git returned an invalid working-tree path.')
        return 1
    if git_root != ROOT.resolve():
        print(f'ERROR: Git working-tree root is {git_root}, expected {ROOT.resolve()}.')
        return 1
    cp = subprocess.run(['git', 'config', 'core.hooksPath', '.githooks'], cwd=ROOT)
    if cp.returncode:
        return cp.returncode
    print('Git hooks enabled from .githooks/')
    print('pre-commit: table + policy checks')
    print('pre-push: full checks; KiCad 10 CLI is required')
    return 0


if __name__ == '__main__':
    sys.exit(main())
