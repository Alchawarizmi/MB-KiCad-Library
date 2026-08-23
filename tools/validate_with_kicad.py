#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from common import ROOT, load_policy, symbol_dirs, footprint_dirs


def find_kicad_cli() -> str | None:
    override = os.environ.get('KICAD_CLI')
    if override and Path(override).is_file():
        return str(Path(override))
    found = shutil.which('kicad-cli')
    if found:
        return found
    if os.name == 'nt':
        bases = [os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)')]
        candidates = []
        for base in filter(None, bases):
            candidates += [
                Path(base) / 'KiCad' / '10.0' / 'bin' / 'kicad-cli.exe',
                Path(base) / 'KiCad' / '10.0' / 'kicad-cli.exe',
            ]
        for p in candidates:
            if p.is_file():
                return str(p)
    return None


def nonempty_symbol_dirs(policy: dict[str, Any]) -> list[Path]:
    out: list[Path] = []
    for d in symbol_dirs(policy):
        if any(d.glob('*.kicad_sym')):
            out.append(d)
    return out


def nonempty_footprint_dirs(policy: dict[str, Any]) -> list[Path]:
    out: list[Path] = []
    for d in footprint_dirs(policy):
        if any(d.glob('*.kicad_mod')):
            out.append(d)
    return out


def native_smoke_symbol_dirs() -> list[Path]:
    fixture_root = ROOT / 'tests' / 'fixtures' / 'valid' / 'symbols'
    return sorted(path for path in fixture_root.glob('*.kicad_symdir') if any(path.glob('*.kicad_sym')))


def native_smoke_footprint_dirs() -> list[Path]:
    fixture_root = ROOT / 'tests' / 'fixtures' / 'valid' / 'footprints'
    return sorted(path for path in fixture_root.glob('*.pretty') if any(path.glob('*.kicad_mod')))


def isolated_kicad_environment(home: Path) -> dict[str, str]:
    """Return a deterministic writable user environment for KiCad CLI."""
    home.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env['HOME'] = str(home)
    env['XDG_CONFIG_HOME'] = str(home / '.config')
    env['XDG_CACHE_HOME'] = str(home / '.cache')
    env['XDG_DATA_HOME'] = str(home / '.local' / 'share')
    if os.name == 'nt':
        env['APPDATA'] = str(home / 'AppData' / 'Roaming')
        env['LOCALAPPDATA'] = str(home / 'AppData' / 'Local')
    return env


def run(cmd: list[str], env: dict[str, str]) -> None:
    print('+', ' '.join(str(x) for x in cmd), flush=True)
    cp = subprocess.run(cmd, cwd=ROOT, env=env)
    if cp.returncode != 0:
        raise subprocess.CalledProcessError(cp.returncode, cmd)


def main() -> int:
    ap = argparse.ArgumentParser(description='Validate libraries with the real KiCad CLI parser/exporters.')
    ap.add_argument('--require-kicad', action='store_true', help='fail if kicad-cli cannot be located')
    args = ap.parse_args()

    cli = find_kicad_cli()
    if not cli:
        msg = 'kicad-cli not found. Set KICAD_CLI or add KiCad 10 to PATH.'
        if args.require_kicad:
            print('ERROR:', msg)
            return 2
        print('WARN:', msg, 'Skipping KiCad-native parse validation.')
        return 0

    policy = load_policy()
    print('KiCad CLI:', cli, flush=True)
    try:
        with tempfile.TemporaryDirectory(prefix='mb-kicad-validate-') as td:
            temp = Path(td)
            env = isolated_kicad_environment(temp / 'home')
            ver = subprocess.run(
                [cli, 'version', '--format', 'plain'],
                cwd=ROOT, env=env, text=True, capture_output=True
            )
            if ver.returncode != 0:
                print(ver.stdout, end='')
                print(ver.stderr, end='', file=sys.stderr)
                return ver.returncode
            version = ver.stdout.strip()
            print('KiCad version:', version, flush=True)
            expected_major = str(policy['toolchain']['kicad_major']) + '.'
            if not version.startswith(expected_major):
                print(f'ERROR: expected KiCad major {policy["toolchain"]["kicad_major"]}, got {version}')
                return 2
            symbol_inputs = nonempty_symbol_dirs(policy) + native_smoke_symbol_dirs()
            footprint_inputs = nonempty_footprint_dirs(policy) + native_smoke_footprint_dirs()
            for index, d in enumerate(symbol_inputs):
                # `sym upgrade` explicitly supports unpacked .kicad_symdir
                # input. Writing a forced packed copy to a temporary file
                # makes KiCad parse every symbol without touching the source.
                out = temp / f'{index}-{d.name.replace(".kicad_symdir", "")}.kicad_sym'
                run([cli, 'sym', 'upgrade', '--force', '--output', str(out), str(d)], env)
            for index, d in enumerate(footprint_inputs):
                out = temp / f'fp-{index}-{d.name}'
                out.mkdir(parents=True, exist_ok=True)
                # Exporting all layers makes KiCad parse every footprint and
                # avoids coupling this validator to layer-name aliases.
                run([
                    cli, 'fp', 'export', 'svg', '--black-and-white',
                    '--output', str(out), str(d)
                ], env)
    except subprocess.CalledProcessError as e:
        print(f'ERROR: kicad-cli validation failed with exit code {e.returncode}')
        return e.returncode or 1

    print('KiCad-native validation passed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
