#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from common import ROOT, load_policy
from generate_component_index import collect_components, render_json
from generate_tables import build_table, quote
from validate_with_kicad import find_kicad_cli, isolated_kicad_environment


LICENSE_NAMES = ('LICENSE', 'LICENSE.txt', 'LICENSE.md', 'COPYING')


def license_files(root: Path) -> list[Path]:
    return [
        root / name
        for name in LICENSE_NAMES
        if (root / name).is_file() and (root / name).stat().st_size > 0
    ]


def safe_output_root(value: str, root: Path = ROOT) -> Path:
    path = Path(value)
    resolved = (path if path.is_absolute() else root / path).resolve()
    try:
        relative = resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError('release output must stay inside the repository') from exc
    if not relative.parts:
        raise ValueError('release output must not be the repository root')
    return resolved


def source_revision(root: Path) -> str:
    github_sha = os.environ.get('GITHUB_SHA', '').strip()
    if github_sha:
        return github_sha
    result = subprocess.run(
        ['git', 'rev-parse', '--verify', 'HEAD'],
        cwd=root,
        text=True,
        capture_output=True,
    )
    return result.stdout.strip() if result.returncode == 0 else 'unknown'


def write_reproducible_zip(source: Path, destination: Path) -> None:
    if destination.exists():
        destination.unlink()
    timestamp = (1980, 1, 1, 0, 0, 0)
    with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(source.rglob('*'), key=lambda item: item.as_posix()):
            if not path.is_file() or path.name == '.gitkeep':
                continue
            name = (Path(source.name) / path.relative_to(source)).as_posix()
            info = zipfile.ZipInfo(name, timestamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def release_symbol_table(package: Path, policy: dict[str, Any]) -> str:
    variable = policy['paths']['path_variable']
    prefix = '${' + variable + '}'
    lines = ['(sym_lib_table', '\t(version 7)']
    for name, description in policy['symbol_libraries'].items():
        if (package / 'symbols' / f'{name}.kicad_sym').exists():
            uri = f'{prefix}/symbols/{name}.kicad_sym'
            lines.append(
                f'\t(lib (name {quote(name)}) (type "KiCad") (uri {quote(uri)}) '
                f'(options "") (descr {quote(description)}))'
            )
    lines.append(')')
    return '\n'.join(lines) + '\n'


def main() -> int:
    ap = argparse.ArgumentParser(description='Build a distributable MB KiCad library ZIP with packed symbols.')
    ap.add_argument('--output', default='dist')
    args = ap.parse_args()
    cli = find_kicad_cli()
    if not cli:
        print('ERROR: kicad-cli is required to build packed release libraries.')
        return 2

    licenses = license_files(ROOT)
    if not licenses:
        print('ERROR: release blocked because no LICENSE file exists.')
        print('Resolve docs/LICENSE_DECISION.md before publishing distributable artifacts.')
        return 2
    try:
        out_root = safe_output_root(args.output)
    except ValueError as exc:
        print(f'ERROR: {exc}')
        return 2

    policy = load_policy()
    out_root.mkdir(parents=True, exist_ok=True)
    package = out_root / 'MB-KiCad-Library'
    if package.exists():
        shutil.rmtree(package)
    (package / 'symbols').mkdir(parents=True)
    shutil.copytree(ROOT / 'footprints', package / 'footprints')
    shutil.copytree(ROOT / '3dmodels', package / '3dmodels')

    with tempfile.TemporaryDirectory(prefix='mb-kicad-release-') as temp_dir:
        env = isolated_kicad_environment(Path(temp_dir) / 'home')
        ver = subprocess.run(
            [cli, 'version', '--format', 'plain'],
            cwd=ROOT,
            env=env,
            text=True,
            capture_output=True,
        )
        if ver.returncode != 0:
            print(ver.stderr, file=sys.stderr)
            return ver.returncode
        kicad_version = ver.stdout.strip()
        if not kicad_version.startswith(str(policy['toolchain']['kicad_major']) + '.'):
            print(f'ERROR: release requires KiCad {policy["toolchain"]["kicad_major"]}.x, got {kicad_version}')
            return 2

        for name in policy['symbol_libraries']:
            src = ROOT / 'symbols' / f'{name}.kicad_symdir'
            files = list(src.glob('*.kicad_sym'))
            if not files:
                continue
            dest = package / 'symbols' / f'{name}.kicad_sym'
            cp = subprocess.run(
                [cli, 'sym', 'upgrade', '--force', '--output', str(dest), str(src)],
                cwd=ROOT,
                env=env,
            )
            if cp.returncode:
                return cp.returncode

    # Release tables point at the package root through MB_KICAD_LIB.
    var = policy['paths']['path_variable']
    prefix = '${' + var + '}'
    (package / 'sym-lib-table').write_text(release_symbol_table(package, policy), encoding='utf-8')
    (package / 'fp-lib-table').write_text(build_table('fp', prefix, policy), encoding='utf-8')
    shutil.copy2(ROOT / 'README.md', package / 'README.md')
    shutil.copy2(ROOT / 'docs' / 'COMPONENT_INDEX.md', package / 'COMPONENT_INDEX.md')
    shutil.copy2(ROOT / 'docs' / 'THIRD_PARTY_ASSETS.md', package / 'THIRD_PARTY_ASSETS.md')
    for license_path in licenses:
        shutil.copy2(license_path, package / license_path.name)
    (package / 'COMPONENT_INDEX.json').write_text(
        render_json(collect_components(ROOT, policy)),
        encoding='utf-8',
    )
    (package / 'TOOLCHAIN.txt').write_text(
        f'KiCad={kicad_version}\n'
        'LibrarySourceFormat=KiCad10-unpacked\n'
        'ReleaseSymbolFormat=packed\n'
        f'SourceRevision={source_revision(ROOT)}\n',
        encoding='utf-8'
    )

    zip_path = out_root / 'MB-KiCad-Library-KiCad10.zip'
    write_reproducible_zip(package, zip_path)
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    checksum_path = out_root / 'SHA256SUMS.txt'
    checksum_path.write_text(f'{digest}  {zip_path.name}\n', encoding='utf-8')
    print(zip_path)
    print(checksum_path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
