# License decision

Decision date: 2026-08-23

## Decision

Except for separately identified third-party material, the complete repository
uses the Creative Commons Attribution-ShareAlike 4.0 International Public
License (`CC-BY-SA-4.0`) with the KiCad library exception stated in
`../LICENSE.md`.

The scope deliberately includes symbols, footprints, original 3D models,
metadata, documentation, checklists, Python tools, Git hooks, workflows, and
integration templates. All of these files are versioned and released together
under one repository commit and one SemVer tag; they do not have independent
versions or separate license schemes.

## Rationale

- The license follows the established licensing model of the official KiCad
  libraries.
- The exception keeps commercial, closed, tutorial, and customer electronic
  designs independent from the library license.
- Direct redistribution of the library, including modified library
  collections, retains attribution and ShareAlike obligations.
- One repository-wide license keeps contribution, release, and customer usage
  understandable without a per-directory license matrix.
- Small helper scripts are ancillary to the library. Their separate licensing
  was judged to add more maintenance cost than practical reuse benefit.

## Third-party material

The repository-wide license only covers material that contributors are
authorized to license. Third-party assets retain their original licenses and
must be recorded in `THIRD_PARTY_ASSETS.md` or an adjacent license notice.

## Release effect

`tools/build_release.py` requires a non-empty root license file and copies it
into release artifacts. With this decision recorded in `LICENSE.md`, the
license gate is satisfied.
