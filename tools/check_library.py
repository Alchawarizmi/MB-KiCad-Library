#!/usr/bin/env python3
"""Fast, dependency-free policy checks for MB KiCad library sources.

KiCad remains the authoritative format parser. This module deliberately checks
only stable structural facts that can be explained without reimplementing
KiCad's complete file semantics.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import subprocess
import sys
from typing import Any

from common import ROOT, load_policy
from sexpr import SExpr, SExprError, direct, head, parse_file, walk


INVALID_ITEM_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
VALID_NICKNAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.+\-]*$')
SENSITIVE_PROPERTY_NAMES = {'client', 'customer', 'confidential', 'nda'}
MODEL_EXTENSIONS = {'.step', '.stp', '.wrl', '.igs', '.iges'}
FOOTPRINT_GRAPHICS = {'fp_arc', 'fp_circle', 'fp_curve', 'fp_line', 'fp_poly', 'fp_rect'}


class Reporter:
    def __init__(self) -> None:
        self.errors: list[tuple[str, str]] = []
        self.warnings: list[tuple[str, str]] = []

    def error(self, path: Path | str, msg: str) -> None:
        self.errors.append((str(path), msg))

    def warn(self, path: Path | str, msg: str) -> None:
        self.warnings.append((str(path), msg))

    def print(self) -> None:
        for path, msg in self.errors:
            print(f'ERROR: {path}: {msg}')
        for path, msg in self.warnings:
            print(f'WARN:  {path}: {msg}')
        print(f'check_library: {len(self.errors)} error(s), {len(self.warnings)} warning(s)')


def rel(path: Path, root: Path = ROOT) -> Path:
    try:
        return path.relative_to(root)
    except ValueError:
        return path


def property_nodes(symbol_node: SExpr) -> list[list[SExpr]]:
    return direct(symbol_node, 'property')


def property_map(symbol_node: SExpr) -> dict[str, str]:
    props: dict[str, str] = {}
    for prop in property_nodes(symbol_node):
        if len(prop) >= 3 and isinstance(prop[1], str) and isinstance(prop[2], str):
            props[prop[1]] = prop[2]
    return props


def child_value(node: SExpr, key: str) -> str | None:
    for child in direct(node, key):
        if len(child) >= 2 and isinstance(child[1], str):
            return child[1]
    return None


def collect_symbol_pins(symbol_node: SExpr) -> set[str]:
    pins: set[str] = set()
    for pin in walk(symbol_node, 'pin'):
        number = child_value(pin, 'number')
        if number not in (None, '', '~'):
            pins.add(number)
    return pins


def collect_footprint_pads(fp_root: SExpr) -> set[str]:
    pads: set[str] = set()
    for pad in walk(fp_root, 'pad'):
        if len(pad) >= 2 and isinstance(pad[1], str) and pad[1] not in ('', '~'):
            pads.add(pad[1])
    return pads


def is_absolute_path(value: str) -> bool:
    return (
        PurePosixPath(value).is_absolute()
        or PureWindowsPath(value).is_absolute()
        or value.startswith('\\\\')
        or value.lower().startswith('file:')
    )


def is_safe_item_name(value: str) -> bool:
    return (
        bool(value)
        and value not in {'.', '..'}
        and not value.startswith('.')
        and not value.endswith(('.', ' '))
        and INVALID_ITEM_CHARS.search(value) is None
    )


def valid_library_nickname(value: str) -> bool:
    return VALID_NICKNAME.fullmatch(value) is not None


def local_footprint_path(ref: str, policy: dict[str, Any], root: Path = ROOT) -> Path | None:
    if ':' not in ref:
        return None
    library, name = ref.split(':', 1)
    if library not in policy['footprint_libraries']:
        return None
    return root / 'footprints' / f'{library}.pretty' / f'{name}.kicad_mod'


def check_property_duplicates(
    path: Path,
    symbol: SExpr,
    policy: dict[str, Any],
    reporter: Reporter,
    root: Path,
) -> None:
    counts: dict[str, int] = defaultdict(int)
    supplier_properties = {
        name.casefold() for name in policy['policy'].get('forbidden_supplier_properties', [])
    }
    for prop in property_nodes(symbol):
        if len(prop) >= 2 and isinstance(prop[1], str):
            counts[prop[1]] += 1
    for name, count in counts.items():
        if count > 1:
            reporter.error(rel(path, root), f'duplicate symbol property {name!r}')
        if name.casefold() in SENSITIVE_PROPERTY_NAMES:
            reporter.error(
                rel(path, root),
                f'customer/confidential property {name!r} is not allowed in the public library',
            )
        if name.casefold() in supplier_properties:
            reporter.error(
                rel(path, root),
                f'supplier-specific property {name!r} does not belong in the technical library',
            )


def check_footprint_reference(
    path: Path,
    ref: str,
    policy: dict[str, Any],
    reporter: Reporter,
    root: Path,
) -> Path | None:
    if is_absolute_path(ref) or ref.startswith('${'):
        reporter.error(rel(path, root), f'Footprint property must not contain a path: {ref!r}')
        return None
    if ref.count(':') != 1:
        reporter.error(rel(path, root), f'Footprint property must be Library:Footprint, got {ref!r}')
        return None
    library, name = ref.split(':', 1)
    if not valid_library_nickname(library):
        reporter.error(rel(path, root), f'invalid footprint library nickname: {library!r}')
        return None
    if library.startswith('MB_') and library not in policy['footprint_libraries']:
        reporter.error(rel(path, root), f'unknown MB footprint library nickname: {library!r}')
        return None
    if not is_safe_item_name(name):
        reporter.error(rel(path, root), f'invalid footprint name in property: {name!r}')
        return None
    return local_footprint_path(ref, policy, root)


def check_symbol(
    path: Path,
    policy: dict[str, Any],
    reporter: Reporter,
    root: Path = ROOT,
) -> None:
    try:
        parsed = parse_file(path)
    except (OSError, UnicodeError, SExprError) as exc:
        reporter.error(rel(path, root), f'cannot parse S-expression: {exc}')
        return

    if head(parsed) != 'kicad_symbol_lib':
        reporter.error(rel(path, root), 'root token is not kicad_symbol_lib')
        return

    top_symbols = direct(parsed, 'symbol')
    if len(top_symbols) != 1:
        reporter.error(
            rel(path, root),
            f'unpacked symbol file must contain exactly one top-level symbol, found {len(top_symbols)}',
        )
        return

    symbol = top_symbols[0]
    if len(symbol) < 2 or not isinstance(symbol[1], str):
        reporter.error(rel(path, root), 'top-level symbol has no valid name')
        return
    name = symbol[1]
    if not is_safe_item_name(name):
        reporter.error(rel(path, root), f'invalid or non-portable symbol name: {name!r}')
    if policy['policy'].get('require_symbol_file_name_match', True) and path.stem != name:
        reporter.error(rel(path, root), f'filename {path.stem!r} does not match symbol name {name!r}')

    check_property_duplicates(path, symbol, policy, reporter, root)
    props = property_map(symbol)
    placeholders = {
        value.casefold() for value in policy['policy'].get('placeholder_values', ['~', 'n/a', 'tbd'])
    }
    for field in policy['policy']['required_symbol_properties']:
        value = props.get(field, '').strip()
        if not value:
            reporter.error(rel(path, root), f'missing or empty required property {field!r}')
        elif value.casefold() in placeholders:
            reporter.error(rel(path, root), f'required property {field!r} contains placeholder {value!r}')

    mpn = props.get('MPN', '')
    if mpn and policy['policy'].get('warn_if_symbol_name_differs_from_mpn', True) and name != mpn:
        reporter.warn(rel(path, root), f'symbol name {name!r} differs from MPN {mpn!r}; verify this is intentional')

    datasheet = props.get('Datasheet', '').strip()
    if datasheet:
        if is_absolute_path(datasheet):
            reporter.error(rel(path, root), f'Datasheet must not use a local path: {datasheet!r}')
        elif not datasheet.lower().startswith(('https://', 'http://')):
            reporter.warn(rel(path, root), f'Datasheet is not an HTTP(S) URL: {datasheet!r}')

    footprint_ref = props.get('Footprint', '').strip()
    fp_path = check_footprint_reference(path, footprint_ref, policy, reporter, root) if footprint_ref else None
    if fp_path is None:
        return
    if not fp_path.is_file():
        reporter.error(rel(path, root), f'internal footprint does not exist: {footprint_ref}')
        return
    if not policy['policy'].get('require_internal_pin_pad_match', True):
        return

    try:
        fp_root = parse_file(fp_path)
    except (OSError, UnicodeError, SExprError) as exc:
        reporter.error(rel(fp_path, root), f'cannot parse referenced footprint: {exc}')
        return
    if head(fp_root) != 'footprint':
        reporter.error(rel(fp_path, root), 'referenced file root token is not footprint')
        return

    pins = collect_symbol_pins(symbol)
    pads = collect_footprint_pads(fp_root)
    if pins:
        missing = sorted(pins - pads, key=str)
        extra = sorted(pads - pins, key=str)
        if missing:
            reporter.error(rel(path, root), f'symbol pin(s) absent from {footprint_ref}: {", ".join(missing)}')
        if extra:
            reporter.warn(rel(fp_path, root), f'numbered footprint pad(s) absent from symbol {name}: {", ".join(extra)}')
    elif not direct(symbol, 'extends'):
        reporter.warn(rel(path, root), 'no symbol pins found; pin/pad mapping was not checked')


def has_graphic_on_layer(fp_root: SExpr, layer_names: set[str]) -> bool:
    for node in walk(fp_root):
        if head(node) not in FOOTPRINT_GRAPHICS:
            continue
        for layer in direct(node, 'layer'):
            if len(layer) >= 2 and isinstance(layer[1], str) and layer[1] in layer_names:
                return True
    return False


def footprint_text_fields(fp_root: SExpr) -> dict[str, str]:
    fields: dict[str, str] = {}
    for prop in direct(fp_root, 'property'):
        if len(prop) >= 3 and isinstance(prop[1], str) and isinstance(prop[2], str):
            if prop[1] in {'Reference', 'Value'}:
                fields[prop[1]] = prop[2]
    for text_node in direct(fp_root, 'fp_text'):
        if len(text_node) >= 3 and isinstance(text_node[1], str) and isinstance(text_node[2], str):
            key = text_node[1].casefold()
            if key == 'reference':
                fields.setdefault('Reference', text_node[2])
            elif key == 'value':
                fields.setdefault('Value', text_node[2])
    return fields


def resolve_repo_model_path(
    source_path: Path,
    model_path: str,
    policy: dict[str, Any],
    reporter: Reporter,
    root: Path,
) -> None:
    if is_absolute_path(model_path):
        reporter.error(rel(source_path, root), f'absolute 3D model path is forbidden: {model_path}')
        return
    variable = policy['paths']['path_variable']
    prefix = '${' + variable + '}/'
    if model_path.startswith(prefix):
        relative_text = model_path[len(prefix):]
        if '\\' in relative_text:
            reporter.error(rel(source_path, root), f'3D model path must use forward slashes: {model_path}')
            return
        candidate = (root / PurePosixPath(relative_text)).resolve()
        try:
            candidate.relative_to(root.resolve())
        except ValueError:
            reporter.error(rel(source_path, root), f'3D model path escapes the repository: {model_path}')
            return
        if not candidate.is_file():
            reporter.error(rel(source_path, root), f'3D model does not exist: {model_path}')
        return

    allowed = policy['policy'].get('allowed_stock_3d_variables', ['KICAD10_3DMODEL_DIR'])
    if any(model_path.startswith('${' + variable_name + '}/') for variable_name in allowed):
        return
    if model_path.startswith('${'):
        reporter.warn(rel(source_path, root), f'3D model uses non-standard path variable: {model_path}')
    else:
        reporter.error(rel(source_path, root), f'3D model path is not portable by MB policy: {model_path}')


def check_footprint(
    path: Path,
    policy: dict[str, Any],
    reporter: Reporter,
    root: Path = ROOT,
) -> None:
    try:
        fp_root = parse_file(path)
    except (OSError, UnicodeError, SExprError) as exc:
        reporter.error(rel(path, root), f'cannot parse S-expression: {exc}')
        return

    if head(fp_root) != 'footprint':
        reporter.error(rel(path, root), 'root token is not footprint')
        return
    if len(fp_root) < 2 or not isinstance(fp_root[1], str):
        reporter.error(rel(path, root), 'footprint has no valid name')
        return

    name = fp_root[1]
    if not is_safe_item_name(name):
        reporter.error(rel(path, root), f'invalid or non-portable footprint name: {name!r}')
    if policy['policy'].get('require_footprint_file_name_match', True) and path.stem != name:
        reporter.error(rel(path, root), f'filename {path.stem!r} does not match footprint name {name!r}')

    pads = collect_footprint_pads(fp_root)
    pad_counts: dict[str, int] = defaultdict(int)
    for pad in walk(fp_root, 'pad'):
        if len(pad) >= 2 and isinstance(pad[1], str) and pad[1] not in ('', '~'):
            pad_counts[pad[1]] += 1
    duplicate_pad_numbers = sorted(number for number, count in pad_counts.items() if count > 1)
    if duplicate_pad_numbers:
        reporter.warn(
            rel(path, root),
            'duplicate numbered pad(s) require intentional electrical review: '
            + ', '.join(duplicate_pad_numbers),
        )
    library_name = path.parent.name.removesuffix('.pretty')
    if not pads and library_name != 'MB_Mechanical':
        reporter.error(rel(path, root), 'non-mechanical footprint has no numbered pads')
    for pad in walk(fp_root, 'pad'):
        if len(pad) < 2 or not isinstance(pad[1], str):
            reporter.error(rel(path, root), 'pad entry has no valid pad number')
        elif pad[1] != pad[1].strip():
            reporter.error(rel(path, root), f'pad number has leading/trailing whitespace: {pad[1]!r}')

    if policy['policy'].get('require_footprint_courtyard', True) and not has_graphic_on_layer(
        fp_root, {'F.CrtYd', 'B.CrtYd'},
    ):
        reporter.error(rel(path, root), 'footprint has no F.CrtYd or B.CrtYd geometry')
    if policy['policy'].get('require_footprint_fab', True) and not has_graphic_on_layer(
        fp_root, {'F.Fab', 'B.Fab'},
    ):
        reporter.error(rel(path, root), 'footprint has no F.Fab or B.Fab geometry')

    if policy['policy'].get('require_footprint_reference_value', True):
        fields = footprint_text_fields(fp_root)
        if not fields.get('Reference', '').strip():
            reporter.error(rel(path, root), 'footprint has no non-empty Reference field')
        elif fields['Reference'] != 'REF**':
            reporter.warn(rel(path, root), f'unusual footprint Reference field: {fields["Reference"]!r}')
        if not fields.get('Value', '').strip():
            reporter.error(rel(path, root), 'footprint has no non-empty Value field')
        elif fields['Value'] != name:
            reporter.warn(rel(path, root), f'footprint Value {fields["Value"]!r} differs from footprint name {name!r}')

    for model in walk(fp_root, 'model'):
        if len(model) < 2 or not isinstance(model[1], str) or not model[1]:
            reporter.error(rel(path, root), '3D model entry has no path')
            continue
        resolve_repo_model_path(path, model[1], policy, reporter, root)


def discover_files(root: Path, changed_only: bool) -> tuple[list[Path], list[Path]]:
    all_symbols = sorted((root / 'symbols').rglob('*.kicad_sym'))
    all_footprints = sorted((root / 'footprints').rglob('*.kicad_mod'))
    if not changed_only:
        return all_symbols, all_footprints

    try:
        output = subprocess.check_output(
            ['git', 'diff', '--cached', '--name-only', '--diff-filter=ACMR'],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return all_symbols, all_footprints

    names = {line.strip() for line in output.splitlines() if line.strip()}
    if not names or any(name.startswith('config/') or name.endswith('lib-table') for name in names):
        return all_symbols, all_footprints

    symbols = [path for path in all_symbols if path.relative_to(root).as_posix() in names]
    footprints = [path for path in all_footprints if path.relative_to(root).as_posix() in names]
    if footprints:
        return all_symbols, footprints
    return symbols, footprints


def check_casefold_duplicates(paths: list[Path], reporter: Reporter, root: Path) -> None:
    by_parent_and_name: dict[tuple[Path, str], list[Path]] = defaultdict(list)
    for path in paths:
        by_parent_and_name[(path.parent, path.stem.casefold())].append(path)
    for duplicates in by_parent_and_name.values():
        if len(duplicates) > 1:
            rendered = ', '.join(str(rel(path, root)) for path in duplicates)
            reporter.error(rel(duplicates[0].parent, root), f'case-insensitive duplicate item names: {rendered}')


def check_duplicate_symbol_identities(paths: list[Path], reporter: Reporter, root: Path) -> None:
    names: dict[str, list[Path]] = defaultdict(list)
    identities: dict[tuple[str, str], list[Path]] = defaultdict(list)
    for path in paths:
        try:
            parsed = parse_file(path)
        except (OSError, UnicodeError, SExprError):
            continue
        symbols = direct(parsed, 'symbol')
        if len(symbols) != 1 or len(symbols[0]) < 2 or not isinstance(symbols[0][1], str):
            continue
        symbol = symbols[0]
        names[symbol[1].casefold()].append(path)
        props = property_map(symbol)
        manufacturer = props.get('Manufacturer', '').strip().casefold()
        mpn = props.get('MPN', '').strip().casefold()
        if manufacturer and mpn:
            identities[(manufacturer, mpn)].append(path)

    for label, grouped in (('symbol name', names), ('Manufacturer + MPN', identities)):
        for duplicates in grouped.values():
            if len(duplicates) > 1:
                rendered = ', '.join(str(rel(path, root)) for path in duplicates)
                reporter.error(rel(duplicates[0], root), f'duplicate {label} across libraries: {rendered}')


def contains_denied_path_term(path: Path, denied_terms: set[str]) -> str | None:
    for part in path.parts:
        tokens = {token for token in re.split(r'[^a-z0-9]+', part.casefold()) if token}
        match = tokens.intersection(denied_terms)
        if match:
            return sorted(match)[0]
    return None


def check_structure(policy: dict[str, Any], reporter: Reporter, root: Path = ROOT) -> None:
    for folder in ('symbols', 'footprints', '3dmodels'):
        if not (root / folder).is_dir():
            reporter.error(folder, 'required source directory is missing')

    configured: tuple[tuple[str, str, str], ...] = (
        ('symbol_libraries', 'symbols', '.kicad_symdir'),
        ('footprint_libraries', 'footprints', '.pretty'),
        ('model_libraries', '3dmodels', '.3dshapes'),
    )
    for policy_key, folder, suffix in configured:
        names = policy.get(policy_key, {})
        for name in names:
            if not name.startswith('MB_') or not valid_library_nickname(name):
                reporter.error('config/library_policy.toml', f'invalid configured MB library nickname: {name!r}')
            path = root / folder / f'{name}{suffix}'
            if not path.is_dir():
                reporter.error(rel(path, root), f'configured {folder} library directory is missing')

        base = root / folder
        known = {f'{name}{suffix}' for name in names}
        if base.is_dir():
            for directory in base.glob(f'*{suffix}'):
                if directory.name not in known:
                    has_sources = any(child.is_file() and child.name != '.gitkeep' for child in directory.rglob('*'))
                    message = f'{folder} library exists but is not declared in config/library_policy.toml'
                    (reporter.error if has_sources else reporter.warn)(rel(directory, root), message)

    symbol_files = sorted((root / 'symbols').rglob('*.kicad_sym')) if (root / 'symbols').is_dir() else []
    footprint_files = sorted((root / 'footprints').rglob('*.kicad_mod')) if (root / 'footprints').is_dir() else []
    known_symbols = {f'{name}.kicad_symdir' for name in policy['symbol_libraries']}
    known_footprints = {f'{name}.pretty' for name in policy['footprint_libraries']}
    for path in symbol_files:
        if path.parent.parent != root / 'symbols' or path.parent.name not in known_symbols:
            reporter.error(rel(path, root), 'symbol source is outside a configured .kicad_symdir library')
        if not is_safe_item_name(path.stem):
            reporter.error(rel(path, root), 'symbol filename is not cross-platform safe')
    for path in footprint_files:
        if path.parent.parent != root / 'footprints' or path.parent.name not in known_footprints:
            reporter.error(rel(path, root), 'footprint source is outside a configured .pretty library')
        if not is_safe_item_name(path.stem):
            reporter.error(rel(path, root), 'footprint filename is not cross-platform safe')

    check_casefold_duplicates(symbol_files, reporter, root)
    check_casefold_duplicates(footprint_files, reporter, root)
    check_duplicate_symbol_identities(symbol_files, reporter, root)

    denied_terms = {term.casefold() for term in policy['policy'].get('public_asset_denied_terms', [])}
    for folder in ('symbols', 'footprints', '3dmodels'):
        base = root / folder
        if not base.is_dir():
            continue
        for path in base.rglob('*'):
            if path.name == '.gitkeep':
                continue
            denied = contains_denied_path_term(path.relative_to(base), denied_terms)
            if denied:
                reporter.error(rel(path, root), f'public asset path contains denied term {denied!r}')

    model_base = root / '3dmodels'
    if model_base.is_dir():
        for path in model_base.rglob('*'):
            if path.is_file() and path.name != '.gitkeep' and path.suffix.casefold() not in MODEL_EXTENSIONS:
                reporter.warn(rel(path, root), f'unusual 3D asset extension: {path.suffix or "<none>"}')


def check_automation(policy: dict[str, Any], reporter: Reporter, root: Path = ROOT) -> None:
    # Test fixtures intentionally omit repository automation. A real checkout
    # is identified by its policy file and must keep every CI template aligned.
    if not (root / 'config' / 'library_policy.toml').is_file():
        return
    expected_image = policy['toolchain']['kicad_ci_image']
    workflows = (
        root / '.github' / 'workflows' / 'library-ci.yml',
        root / '.github' / 'workflows' / 'build-release.yml',
        root / 'integration' / 'customer-ci' / 'kicad-project-ci.yml',
    )
    for path in workflows:
        if not path.is_file():
            reporter.error(rel(path, root), 'required KiCad CI workflow/template is missing')
            continue
        content = path.read_text(encoding='utf-8')
        if 'kicad/kicad:latest' in content:
            reporter.error(rel(path, root), 'CI must not use the moving kicad/kicad:latest tag')
        if expected_image not in content:
            reporter.error(
                rel(path, root),
                f'CI image does not match config/library_policy.toml: expected {expected_image}',
            )


def validate_repository(
    policy: dict[str, Any],
    root: Path = ROOT,
    changed_only: bool = False,
) -> Reporter:
    reporter = Reporter()
    check_structure(policy, reporter, root)
    check_automation(policy, reporter, root)
    symbols, footprints = discover_files(root, changed_only)
    for path in symbols:
        check_symbol(path, policy, reporter, root)
    for path in footprints:
        check_footprint(path, policy, reporter, root)
    return reporter


def main() -> int:
    parser = argparse.ArgumentParser(description='Check MB KiCad library policy and internal consistency.')
    parser.add_argument('--changed', action='store_true', help='check staged changed files where safe')
    parser.add_argument('--warnings-as-errors', action='store_true')
    args = parser.parse_args()

    reporter = validate_repository(load_policy(), ROOT, args.changed)
    reporter.print()
    if reporter.errors or (args.warnings_as_errors and reporter.warnings):
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
