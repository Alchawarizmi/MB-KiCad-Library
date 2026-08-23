# Component rules

## Source hierarchy

Use this order of preference:

1. Correct official KiCad symbol/footprint.
2. MB symbol + official KiCad footprint.
3. Official KiCad symbol + MB footprint.
4. MB symbol + MB footprint.

Do not create an MB copy merely to rename a correct official KiCad item.

## Symbol naming

For a fully specified real component, use the manufacturer part number as the symbol name when the filesystem and KiCad naming rules allow it. The `MPN` property remains authoritative if a sanitized symbol name is required.

Required symbol properties:

- `Reference`
- `Value`
- `Footprint`
- `Datasheet`
- `Description`
- `Manufacturer`
- `MPN`

Supplier order codes (Mouser, DigiKey, Farnell, LCSC, etc.) do not belong in this core library. Keep procurement data in the BOM/ERP workflow.

The validator rejects these supplier-specific fields and rejects placeholder values such as `TBD`, `N/A`, or `~` in required properties.

Symbol filenames must match the stored symbol name exactly and must be safe on Windows and Linux. If an MPN contains a filesystem-forbidden character, use a documented sanitized symbol name while retaining the exact `MPN` property; the validator reports the difference for review.

## Footprints

- Prefer the manufacturer's recommended land pattern when available.
- If an official KiCad footprint matches exactly, reuse it.
- Custom footprint filenames must match the footprint name stored inside the file.
- Pad numbering must match the symbol pin numbering. Duplicate pad numbers are allowed when electrically intentional.
- Mechanical NPTH pads may have no pad number.
- Every custom footprint requires real Fab and Courtyard geometry plus non-empty Reference and Value fields.
- Duplicate numbered pads produce a review warning rather than a false error because split exposed pads and stacked pads can be legitimate.

## 3D models

3D models are optional. If a custom model is added, store it under the matching `3dmodels/MB_*.3dshapes` directory. Prefer STEP for mechanical exchange. Track the source and redistribution rights as described in `THIRD_PARTY_ASSETS.md`.

Use `${MB_KICAD_LIB}/3dmodels/...` for MB models and `${KICAD10_3DMODEL_DIR}/...` for stock KiCad models. Absolute paths, repository escapes, backslash-separated MB paths and missing referenced MB files fail policy validation.

## Public vs customer-specific content

The public MB library must contain only generic/publicly documented components. Customer names, NDA parts, private modules, unpublished connectors, internal mechanical data and confidential models stay in a customer-local library inside the customer repository.

Configured library nicknames always start with `MB_`. A source file placed in an undeclared library, a case-insensitive duplicate filename, or an asset path containing a configured customer/confidential marker fails the public-library gate.
