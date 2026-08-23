from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

from new_component import ComponentDraft, build_review, review_path, validate_draft  # noqa: E402
from build_release import license_files, safe_output_root  # noqa: E402
from build_release import write_reproducible_zip  # noqa: E402
from tests.test_check_library import test_policy  # noqa: E402


class NewComponentTests(unittest.TestCase):
    def draft(self) -> ComponentDraft:
        return ComponentDraft(
            library='MB_Test',
            symbol_name='NEW123',
            manufacturer='Example Semiconductor',
            mpn='NEW123',
            datasheet='https://example.com/NEW123.pdf',
            description='New test component',
            footprint='Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
        )

    def test_build_review_contains_metadata_and_checks(self) -> None:
        review = build_review(self.draft())
        self.assertIn('| MPN | NEW123 |', review)
        self.assertIn('Pin numbers and pin names', review)

    def test_valid_external_footprint_draft(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.assertEqual(validate_draft(self.draft(), test_policy(), root), [])

    def test_refuses_existing_review(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            path = review_path(self.draft(), root)
            path.parent.mkdir(parents=True)
            path.write_text('existing', encoding='utf-8')
            errors = validate_draft(self.draft(), test_policy(), root)
            self.assertTrue(any('refusing overwrite' in error for error in errors))

    def test_rejects_missing_internal_footprint(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            draft = replace(self.draft(), footprint='MB_Test:Missing')
            errors = validate_draft(
                draft,
                test_policy(),
                Path(temp_dir),
                require_internal_footprint=True,
            )
            self.assertTrue(any('does not exist yet' in error for error in errors))

    def test_release_requires_explicit_license(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.assertEqual(license_files(root), [])
            (root / 'LICENSE').write_text('chosen license', encoding='utf-8')
            self.assertEqual(license_files(root), [root / 'LICENSE'])

    def test_release_output_stays_inside_repository(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            self.assertEqual(safe_output_root('dist', root), root / 'dist')
            with self.assertRaises(ValueError):
                safe_output_root('..', root)

    def test_release_zip_is_reproducible(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / 'Package'
            source.mkdir()
            (source / 'data.txt').write_text('deterministic\n', encoding='utf-8')
            first = root / 'first.zip'
            second = root / 'second.zip'
            write_reproducible_zip(source, first)
            write_reproducible_zip(source, second)
            self.assertEqual(first.read_bytes(), second.read_bytes())


if __name__ == '__main__':
    unittest.main()
