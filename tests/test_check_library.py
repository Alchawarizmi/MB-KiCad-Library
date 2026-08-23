from __future__ import annotations

from pathlib import Path
import sys
import unittest
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests' / 'fixtures'
VALID_ROOT = FIXTURES / 'valid'
INVALID_ROOT = FIXTURES / 'invalid'
sys.path.insert(0, str(ROOT / 'tools'))

from check_library import Reporter, check_footprint, check_symbol, validate_repository  # noqa: E402
from generate_component_index import collect_components, render_json, render_markdown  # noqa: E402


def test_policy() -> dict[str, Any]:
    return {
        'paths': {'path_variable': 'MB_KICAD_LIB'},
        'policy': {
            'required_symbol_properties': [
                'Reference', 'Value', 'Footprint', 'Datasheet', 'Description', 'Manufacturer', 'MPN',
            ],
            'warn_if_symbol_name_differs_from_mpn': True,
            'require_internal_pin_pad_match': True,
            'require_symbol_file_name_match': True,
            'require_footprint_file_name_match': True,
            'require_footprint_courtyard': True,
            'require_footprint_fab': True,
            'require_footprint_reference_value': True,
            'allowed_stock_3d_variables': ['KICAD10_3DMODEL_DIR'],
            'public_asset_denied_terms': ['customer', 'confidential', 'nda'],
            'forbidden_supplier_properties': ['LCSC', 'DigiKey', 'Mouser', 'Farnell'],
            'placeholder_values': ['~', '-', 'n/a', 'tbd', 'todo'],
        },
        'symbol_libraries': {'MB_Test': 'Test symbols'},
        'footprint_libraries': {'MB_Test': 'Test footprints'},
        'model_libraries': {'MB_Test': 'Test models'},
    }


def messages(reporter: Reporter) -> str:
    return '\n'.join(message for _, message in reporter.errors + reporter.warnings)


class LibraryValidatorTests(unittest.TestCase):
    def test_valid_repository_fixture(self) -> None:
        reporter = validate_repository(test_policy(), VALID_ROOT)
        self.assertEqual(reporter.errors, [])
        self.assertEqual(reporter.warnings, [])

    def assert_symbol_error(self, filename: str, expected: str, root: Path = INVALID_ROOT) -> None:
        reporter = Reporter()
        check_symbol(INVALID_ROOT / 'symbols' / filename, test_policy(), reporter, root)
        self.assertIn(expected, messages(reporter))

    def test_missing_required_metadata(self) -> None:
        self.assert_symbol_error('missing_mpn.kicad_sym', "required property 'MPN'")
        self.assert_symbol_error('missing_manufacturer.kicad_sym', "required property 'Manufacturer'")
        self.assert_symbol_error('missing_datasheet.kicad_sym', "required property 'Datasheet'")

    def test_invalid_mb_nickname(self) -> None:
        self.assert_symbol_error('bad_nickname.kicad_sym', 'unknown MB footprint library nickname')

    def test_supplier_fields_and_placeholders_are_rejected(self) -> None:
        self.assert_symbol_error('supplier_field.kicad_sym', 'supplier-specific property')
        self.assert_symbol_error('placeholder_mpn.kicad_sym', 'contains placeholder')

    def test_missing_internal_footprint(self) -> None:
        self.assert_symbol_error('missing_footprint.kicad_sym', 'internal footprint does not exist')

    def test_symbol_pin_without_pad(self) -> None:
        self.assert_symbol_error('pin_without_pad.kicad_sym', 'symbol pin(s) absent', VALID_ROOT)

    def test_absolute_windows_and_linux_paths(self) -> None:
        self.assert_symbol_error('windows_path.kicad_sym', 'must not contain a path')
        self.assert_symbol_error('linux_path.kicad_sym', 'must not contain a path')

    def test_symbol_filename_must_match(self) -> None:
        self.assert_symbol_error('wrong-file-name.kicad_sym', 'does not match symbol name')

    def test_missing_3d_model(self) -> None:
        reporter = Reporter()
        check_footprint(
            INVALID_ROOT / 'footprints' / 'MISSINGMODEL.kicad_mod',
            test_policy(),
            reporter,
            VALID_ROOT,
        )
        self.assertIn('3D model does not exist', messages(reporter))

    def test_fab_requires_real_geometry(self) -> None:
        reporter = Reporter()
        check_footprint(
            INVALID_ROOT / 'footprints' / 'NO_FAB.kicad_mod',
            test_policy(),
            reporter,
            INVALID_ROOT,
        )
        self.assertIn('no F.Fab or B.Fab geometry', messages(reporter))

    def test_component_index_from_valid_fixture(self) -> None:
        components = collect_components(VALID_ROOT, test_policy())
        self.assertEqual(len(components), 1)
        self.assertEqual(components[0].mpn, 'VALID123')
        self.assertIn('| MB_Test | VALID123 |', render_markdown(components))
        self.assertIn('"source": "symbols/MB_Test.kicad_symdir/VALID123.kicad_sym"', render_json(components))


if __name__ == '__main__':
    unittest.main()
