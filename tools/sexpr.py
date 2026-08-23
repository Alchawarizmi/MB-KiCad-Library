#!/usr/bin/env python3
"""Small S-expression reader for KiCad text files.

This is intentionally read-only. KiCad remains the authoritative parser;
`validate_with_kicad.py` performs the final syntax validation.
"""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TypeAlias


SExpr: TypeAlias = str | list['SExpr']


class SExprError(ValueError):
    pass


def tokenize(text: str) -> Iterator[str]:
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if c == ';':
            # Support line comments defensively, even though generated KiCad
            # files generally do not use them.
            while i < n and text[i] not in '\r\n':
                i += 1
            continue
        if c in '()':
            yield c
            i += 1
            continue
        if c == '"':
            i += 1
            out = []
            while i < n:
                c = text[i]
                if c == '"':
                    i += 1
                    break
                if c == '\\':
                    i += 1
                    if i >= n:
                        raise SExprError('unterminated escape sequence')
                    esc = text[i]
                    mapping = {'n': '\n', 'r': '\r', 't': '\t', '"': '"', '\\': '\\'}
                    # Keep unknown escapes intact so accidental Windows paths
                    # remain detectable by the policy validator.
                    out.append(mapping.get(esc, '\\' + esc))
                    i += 1
                    continue
                out.append(c)
                i += 1
            else:
                raise SExprError('unterminated string')
            yield ''.join(out)
            continue

        start = i
        while i < n and (not text[i].isspace()) and text[i] not in '()':
            i += 1
        yield text[start:i]


def parse(text: str) -> list[SExpr]:
    stack: list[list[SExpr]] = []
    roots: list[list[SExpr]] = []
    for token in tokenize(text):
        if token == '(':
            node = []
            if stack:
                stack[-1].append(node)
            else:
                roots.append(node)
            stack.append(node)
        elif token == ')':
            if not stack:
                raise SExprError('unexpected closing parenthesis')
            stack.pop()
        else:
            if not stack:
                raise SExprError(f'atom outside list: {token!r}')
            stack[-1].append(token)
    if stack:
        raise SExprError('unterminated list')
    if len(roots) != 1:
        raise SExprError(f'expected one root expression, found {len(roots)}')
    return roots[0]


def parse_file(path: Path) -> list[SExpr]:
    return parse(path.read_text(encoding='utf-8'))


def head(node: SExpr) -> str | None:
    return node[0] if isinstance(node, list) and node else None


def direct(node: SExpr, name: str) -> list[list[SExpr]]:
    if not isinstance(node, list):
        return []
    return [x for x in node if isinstance(x, list) and head(x) == name]


def walk(node: SExpr, name: str | None = None) -> Iterator[list[SExpr]]:
    if isinstance(node, list):
        if node and (name is None or head(node) == name):
            yield node
        for child in node:
            if isinstance(child, list):
                yield from walk(child, name)
