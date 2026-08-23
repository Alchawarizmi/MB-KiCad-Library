#!/usr/bin/env python3
"""Prepare a safe intake/review record for a new MB component.

The helper intentionally does not hand-generate KiCad ECAD files. It validates
the intended metadata and tells the engineer where to save the symbol created
with KiCad itself.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any

from check_library import is_safe_item_name, valid_library_nickname
from common import ROOT, load_policy


@dataclass(frozen=True)
class ComponentDraft:
    library: str
    symbol_name: str
    manufacturer: str
    mpn: str
    datasheet: str
    description: str
    footprint: str


def symbol_path(draft: ComponentDraft, root: Path) -> Path:
    return root / 'symbols' / f'{draft.library}.kicad_symdir' / f'{draft.symbol_name}.kicad_sym'


def review_path(draft: ComponentDraft, root: Path) -> Path:
    return root / 'docs' / 'reviews' / draft.library / f'{draft.symbol_name}.md'


def validate_draft(
    draft: ComponentDraft,
    policy: dict[str, Any],
    root: Path,
    require_internal_footprint: bool = False,
) -> list[str]:
    errors: list[str] = []
    placeholders = {
        value.casefold() for value in policy['policy'].get('placeholder_values', ['~', 'n/a', 'tbd'])
    }
    if draft.library not in policy['symbol_libraries']:
        errors.append(f'unknown symbol library: {draft.library!r}')
    if not is_safe_item_name(draft.symbol_name):
        errors.append(f'symbol name is not cross-platform safe: {draft.symbol_name!r}')
    for label, value in (
        ('Manufacturer', draft.manufacturer),
        ('MPN', draft.mpn),
        ('Datasheet', draft.datasheet),
        ('Description', draft.description),
        ('Footprint', draft.footprint),
    ):
        if not value.strip():
            errors.append(f'{label} must not be empty')
        elif value.strip().casefold() in placeholders:
            errors.append(f'{label} must not use placeholder {value!r}')
    if draft.datasheet and not draft.datasheet.lower().startswith(('https://', 'http://')):
        errors.append('Datasheet must be an HTTP(S) manufacturer URL')

    if draft.footprint:
        if draft.footprint.count(':') != 1:
            errors.append('Footprint must use Library:Footprint syntax')
        else:
            library, name = draft.footprint.split(':', 1)
            if not valid_library_nickname(library):
                errors.append(f'invalid footprint library nickname: {library!r}')
            elif library.startswith('MB_') and library not in policy['footprint_libraries']:
                errors.append(f'unknown MB footprint library: {library!r}')
            if not is_safe_item_name(name):
                errors.append(f'invalid footprint name: {name!r}')
            if library in policy['footprint_libraries']:
                path = root / 'footprints' / f'{library}.pretty' / f'{name}.kicad_mod'
                if require_internal_footprint and not path.is_file():
                    errors.append(f'internal footprint does not exist yet: {path.relative_to(root)}')

    if symbol_path(draft, root).exists():
        errors.append(f'symbol already exists; refusing overwrite: {symbol_path(draft, root).relative_to(root)}')
    if review_path(draft, root).exists():
        errors.append(f'review already exists; refusing overwrite: {review_path(draft, root).relative_to(root)}')
    return errors


def markdown_value(value: str) -> str:
    return value.replace('|', '\\|').replace('\r', ' ').replace('\n', ' ')


def build_review(draft: ComponentDraft) -> str:
    rows = (
        ('Symbol library', draft.library),
        ('Symbol name', draft.symbol_name),
        ('Manufacturer', draft.manufacturer),
        ('MPN', draft.mpn),
        ('Datasheet', draft.datasheet),
        ('Description', draft.description),
        ('Footprint', draft.footprint),
    )
    lines = [
        f'# Component review: {draft.symbol_name}',
        '',
        'Status: Draft',
        '',
        '## Intended symbol properties',
        '',
        '| Field | Value |',
        '| --- | --- |',
    ]
    lines.extend(f'| {label} | {markdown_value(value)} |' for label, value in rows)
    lines.extend([
        '',
        '## Source selection',
        '',
        '- [ ] Official KiCad symbol library checked first.',
        '- [ ] Official KiCad footprint library checked first.',
        '- [ ] Primary manufacturer datasheet/source retained.',
        '',
        '## Symbol review',
        '',
        '- [ ] Pin numbers and pin names checked against the datasheet.',
        '- [ ] Electrical pin types reviewed for ERC behavior.',
        '- [ ] Multi-unit, stacked-pin, NC and alternate-pin behavior reviewed if applicable.',
        '- [ ] Pin 1 and symbol orientation checked.',
        '',
        '## Footprint review',
        '',
        '- [ ] Exact package variant and dimensions checked.',
        '- [ ] Pad size, pitch and numbering checked.',
        '- [ ] Pin 1/orientation checked.',
        '- [ ] Exposed pad, paste, mask and thermal-via rules checked if applicable.',
        '- [ ] Silkscreen, Fab and Courtyard reviewed.',
        '- [ ] Symbol pins and footprint pads mapped intentionally.',
        '',
        '## Release acceptance',
        '',
        '- [ ] `python tools/check_all.py --require-kicad` passes.',
        '- [ ] External asset source and license documented if applicable.',
        '- [ ] No customer, NDA or confidential content is included.',
        '',
    ])
    return '\n'.join(lines)


def prompt_value(label: str, current: str | None) -> str:
    if current is not None:
        return current
    if not sys.stdin.isatty():
        raise ValueError(f'--{label.lower().replace(" ", "-")} is required in non-interactive mode')
    return input(f'{label}: ').strip()


def main() -> int:
    policy = load_policy()
    parser = argparse.ArgumentParser(description='Prepare a non-destructive component intake/review checklist.')
    parser.add_argument('--library', choices=tuple(policy['symbol_libraries']))
    parser.add_argument('--symbol-name', help='filesystem-safe symbol name; defaults to exact MPN')
    parser.add_argument('--manufacturer')
    parser.add_argument('--mpn')
    parser.add_argument('--datasheet')
    parser.add_argument('--description')
    parser.add_argument('--footprint', help='KiCad Library:Footprint reference')
    parser.add_argument('--dry-run', action='store_true', help='validate and print paths without writing the review')
    args = parser.parse_args()

    try:
        library = prompt_value('Library', args.library)
        manufacturer = prompt_value('Manufacturer', args.manufacturer)
        mpn = prompt_value('MPN', args.mpn)
        datasheet = prompt_value('Datasheet', args.datasheet)
        description = prompt_value('Description', args.description)
        footprint = prompt_value('Footprint', args.footprint)
        symbol_name = args.symbol_name or mpn
    except ValueError as exc:
        parser.error(str(exc))

    draft = ComponentDraft(library, symbol_name, manufacturer, mpn, datasheet, description, footprint)
    errors = validate_draft(draft, policy, ROOT)
    if errors:
        for error in errors:
            print(f'ERROR: {error}')
        return 1

    destination = symbol_path(draft, ROOT)
    review = review_path(draft, ROOT)
    print(f'Symbol target: {destination.relative_to(ROOT)}')
    print('Create and save the symbol with KiCad; this helper does not generate ECAD syntax.')
    footprint_library, footprint_name = draft.footprint.split(':', 1)
    if footprint_library in policy['footprint_libraries']:
        footprint_path = ROOT / 'footprints' / f'{footprint_library}.pretty' / f'{footprint_name}.kicad_mod'
        if not footprint_path.is_file():
            print(f'Planned internal footprint (create with KiCad): {footprint_path.relative_to(ROOT)}')
    if args.dry_run:
        print(f'Review target: {review.relative_to(ROOT)} (dry run; not written)')
        return 0
    review.parent.mkdir(parents=True, exist_ok=True)
    review.write_text(build_review(draft), encoding='utf-8')
    print(f'Wrote review checklist: {review.relative_to(ROOT)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
