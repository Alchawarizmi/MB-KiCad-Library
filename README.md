# MB-KiCad-Library

A version-controlled KiCad 10 library for qualified custom symbols, footprints and optional 3D models.

## Design goals

- Use official KiCad libraries whenever an existing symbol or footprint is correct.
- Add only missing, corrected or deliberately qualified parts to `MB_*` libraries.
- Keep one symbol per file using KiCad 10 unpacked symbol libraries (`.kicad_symdir`).
- Keep footprints in normal `.pretty` libraries.
- Make library tables deterministic and generated from one policy file.
- Fail early on missing metadata, broken internal footprint references and symbol/pad-number mismatches.
- Validate every push with the real KiCad CLI.
- Support both a central development clone and a frozen Git submodule in customer projects.

## Requirements

- KiCad 10.x
- Python 3.11 or newer
- Git
- GitHub Actions uses the official `kicad/kicad:10.0` container for the authoritative CI parser checks.

## First setup

1. Clone this repository to any stable location.
2. In KiCad, open **Preferences -> Configure Paths** and define:

   `MB_KICAD_LIB = <absolute path to this repository>`

3. Add this repository's `sym-lib-table` and `fp-lib-table` as nested **Table** libraries in KiCad.
4. Install the repository Git hooks:

   `python tools/install_git_hooks.py`

5. Run the complete local validation. Add `--require-kicad` for the same
   mandatory KiCad gate used before push:

   `python tools/check_all.py --require-kicad`

## Adding a new part

1. Select the exact manufacturer part and primary datasheet.
2. Search the official KiCad symbol and footprint libraries first. Do not duplicate a correct stock item.
3. Optionally run `python tools/new_component.py` to validate the intended metadata and create a review checklist. The helper never hand-generates ECAD files or overwrites an existing item.
4. Create the missing symbol in the appropriate `symbols/MB_*.kicad_symdir` library with KiCad. Use the exact manufacturer part number as its name when practical.
5. Fill `Manufacturer`, `MPN`, `Datasheet`, `Description`, and `Footprint` in addition to KiCad's standard properties.
6. Reuse an official footprint when it exactly matches. Otherwise create a geometrically named footprint in the appropriate `footprints/MB_*.pretty` library.
7. Optionally add a licensed 3D model under the matching `3dmodels/MB_*.3dshapes` directory and document its origin.
8. Run `python tools/generate_component_index.py` and `python tools/check_all.py --require-kicad`.
9. Complete the manual datasheet/package/pinout review in `docs/VERIFICATION.md` (or the generated per-part review).
10. Commit and push. Hooks and CI repeat the critical checks.

See `docs/COMPONENT_RULES.md` and `docs/VERIFICATION.md` for the acceptance criteria. After the first GitHub push, apply the repository controls in `docs/GITHUB_SETUP.md` so the required CI gate cannot be bypassed accidentally.

## Freelance/customer projects

Use this repository as a Git submodule at the fixed path:

`lib/MB-KiCad-Library`

Then add the files in `integration/project-tables/` as nested **project-specific Table libraries**. Do not overwrite existing customer library tables. The nested tables use `${KIPRJMOD}` and therefore point to the exact submodule commit recorded by the customer project. Minimal parent-table examples are in `integration/project-parent-tables/`.

See `docs/FREELANCE_INTEGRATION.md`.

## Automation

- `tools/generate_tables.py`: deterministic global and project-specific library tables.
- `tools/generate_component_index.py`: deterministic Markdown index and optional JSON export from symbol properties.
- `tools/new_component.py`: non-destructive metadata intake and engineering-review checklist helper.
- `tools/check_library.py`: metadata, structure, safe names/paths, public-content boundaries, local footprint references, pin/pad mapping, Fab/Courtyard and 3D checks.
- `tools/validate_with_kicad.py`: parses/exports every non-empty symbol and footprint library using `kicad-cli`.
- `tools/check_all.py`: one-command unit, generated-file, policy and KiCad-native gate.
- `.githooks/pre-commit`: fast policy check before a commit is created.
- `.githooks/pre-push`: full KiCad validation before a push.
- `.github/workflows/library-ci.yml`: mandatory CI integrity gate plus an advisory upstream KLC check.
- `.github/workflows/build-release.yml`: after a license is chosen, builds a deterministic distributable ZIP plus SHA-256 checksum and publishes a GitHub release on SemVer tags.
- `.github/dependabot.yml`: proposes updates for GitHub Actions dependencies.
- `integration/customer-ci/kicad-project-ci.yml`: reusable customer-project ERC/DRC/parity CI template.

## Licensing

Except for separately identified third-party material, the complete repository is licensed under `CC-BY-SA-4.0` with the KiCad library exception in `LICENSE.md`. Merely using the library in an electronic design does not require that design or its generated files to use the repository license or carry repository attribution. Redistribution of the library itself remains subject to attribution and ShareAlike.

Do not copy third-party symbols, footprints, or 3D models into this repository unless their license permits redistribution. Record all such material in `docs/THIRD_PARTY_ASSETS.md`; third-party material retains its own license.
