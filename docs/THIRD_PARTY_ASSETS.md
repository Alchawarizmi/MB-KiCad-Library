# Third-party assets

Do not assume that a vendor-provided symbol, footprint or 3D model may be redistributed merely because it is downloadable.

The repository-wide `LICENSE.md` does not relicense third-party material. An explicit asset record or adjacent license notice overrides the repository default for the affected files.

For every imported third-party asset:

- verify redistribution rights,
- keep attribution/license notices when required,
- prefer recreating the footprint from the mechanical drawing when redistribution terms are unclear,
- never commit customer/NDA assets to the public repository.

For every imported or adapted asset, add a durable record containing:

| Field | Required content |
| --- | --- |
| Asset | Repository path and type (symbol, footprint, or 3D model) |
| Source | Original filename/project and author or manufacturer |
| URL | Stable source or manufacturer URL |
| License | Exact license/redistribution terms and retained notice location |
| Derivation | Original versus derived work |
| Changes | Geometry, metadata, format, scale, orientation, or other modifications |
| Date | Import/review date in ISO `YYYY-MM-DD` format |

Record the entry in this file (or in a license notice stored next to a group of related assets) before merging. A commit message alone is not a sufficient long-term asset register.

## Asset register

No third-party assets are currently present.
