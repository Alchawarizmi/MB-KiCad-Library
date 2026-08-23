#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from common import ROOT, load_policy


def quote(s: str) -> str:
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def build_table(kind: str, prefix: str, policy: dict[str, Any]) -> str:
    if kind == 'sym':
        root_token = 'sym_lib_table'
        libs = policy['symbol_libraries']
        folder = 'symbols'
        suffix = '.kicad_symdir'
    else:
        root_token = 'fp_lib_table'
        libs = policy['footprint_libraries']
        folder = 'footprints'
        suffix = '.pretty'

    lines = [f'({root_token}', '\t(version 7)']
    for name, descr in libs.items():
        uri = f'{prefix}/{folder}/{name}{suffix}'
        lines.append(
            f'\t(lib (name {quote(name)}) (type "KiCad") (uri {quote(uri)}) '
            f'(options "") (descr {quote(descr)}))'
        )
    lines.append(')')
    return '\n'.join(lines) + '\n'


def build_parent_table(kind: str, uri: str) -> str:
    root_token = 'sym_lib_table' if kind == 'sym' else 'fp_lib_table'
    return (
        f'({root_token}\n'
        '\t(version 7)\n'
        f'\t(lib (name "MB-KiCad-Library") (type "Table") (uri {quote(uri)}) '
        '(options "") (descr "Frozen MB-KiCad-Library submodule table"))\n'
        ')\n'
    )


def expected_outputs(policy: dict[str, Any]) -> dict[Path, str]:
    var = policy['paths']['path_variable']
    submodule = policy['paths']['submodule_path'].strip('/')
    return {
        ROOT / 'sym-lib-table': build_table('sym', '${' + var + '}', policy),
        ROOT / 'fp-lib-table': build_table('fp', '${' + var + '}', policy),
        ROOT / 'integration' / 'project-tables' / 'sym-lib-table': build_table(
            'sym', '${KIPRJMOD}/' + submodule, policy
        ),
        ROOT / 'integration' / 'project-tables' / 'fp-lib-table': build_table(
            'fp', '${KIPRJMOD}/' + submodule, policy
        ),
        ROOT / 'integration' / 'project-parent-tables' / 'sym-lib-table.example': build_parent_table(
            'sym', '${KIPRJMOD}/' + submodule + '/integration/project-tables/sym-lib-table'
        ),
        ROOT / 'integration' / 'project-parent-tables' / 'fp-lib-table.example': build_parent_table(
            'fp', '${KIPRJMOD}/' + submodule + '/integration/project-tables/fp-lib-table'
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description='Generate deterministic KiCad library tables.')
    ap.add_argument('--check', action='store_true', help='fail if generated files are not up to date')
    args = ap.parse_args()

    policy = load_policy()
    failed = False
    for path, content in expected_outputs(policy).items():
        if args.check:
            actual = path.read_text(encoding='utf-8') if path.exists() else None
            if actual != content:
                print(f'ERROR: generated table is out of date: {path.relative_to(ROOT)}')
                failed = True
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding='utf-8')
            print(f'wrote {path.relative_to(ROOT)}')
    if failed:
        print('Run: python tools/generate_tables.py')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
