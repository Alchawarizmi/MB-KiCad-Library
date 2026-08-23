from __future__ import annotations

from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from sexpr import SExprError, head, parse, tokenize  # noqa: E402


class SExprTests(unittest.TestCase):
    def test_parse_nested_expression(self) -> None:
        parsed = parse('(root (child "value") atom)')
        self.assertEqual(head(parsed), 'root')
        self.assertEqual(parsed[1], ['child', 'value'])

    def test_quoted_escapes_and_comments(self) -> None:
        tokens = list(tokenize('(root "line\\ntext" ; comment\n "C:\\Users\\part")'))
        self.assertIn('line\ntext', tokens)
        self.assertIn('C:\\Users\\part', tokens)

    def test_rejects_unbalanced_input(self) -> None:
        with self.assertRaises(SExprError):
            parse('(root (child)')

    def test_rejects_multiple_roots(self) -> None:
        with self.assertRaises(SExprError):
            parse('(one)(two)')


if __name__ == '__main__':
    unittest.main()
