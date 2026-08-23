#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
from typing import Any
import tomllib

ROOT = Path(__file__).resolve().parents[1]
POLICY_FILE = ROOT / 'config' / 'library_policy.toml'


def load_policy() -> dict[str, Any]:
    with POLICY_FILE.open('rb') as f:
        return tomllib.load(f)


def symbol_dirs(policy: dict[str, Any] | None = None) -> list[Path]:
    policy = policy or load_policy()
    return [ROOT / 'symbols' / f'{name}.kicad_symdir' for name in policy['symbol_libraries']]


def footprint_dirs(policy: dict[str, Any] | None = None) -> list[Path]:
    policy = policy or load_policy()
    return [ROOT / 'footprints' / f'{name}.pretty' for name in policy['footprint_libraries']]


def model_dirs(policy: dict[str, Any] | None = None) -> list[Path]:
    policy = policy or load_policy()
    return [ROOT / '3dmodels' / f'{name}.3dshapes' for name in policy['model_libraries']]
