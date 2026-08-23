# Contributing

1. Prefer an official KiCad library item when it is correct.
2. Add or modify one qualified component per commit where practical.
3. If useful, start with `python tools/new_component.py`; it creates a review record but never ECAD source.
4. Regenerate `docs/COMPONENT_INDEX.md` with `python tools/generate_component_index.py`.
5. Complete the verification checklist in `docs/VERIFICATION.md`.
6. Run `python tools/check_all.py --require-kicad`.
7. Do not commit customer-confidential data or third-party assets without redistribution rights.
8. CI must pass before merging.

By contributing material, you confirm that you have the right to submit it and agree that it is licensed under `LICENSE.md`. Separately licensed third-party material must be clearly identified and documented before submission.
