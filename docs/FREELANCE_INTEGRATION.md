# Freelance/customer project integration

## Standard project layout

Use one fixed submodule location in every professional project:

```text
Customer_Project/
├── Project.kicad_pro
├── Project.kicad_sch
├── Project.kicad_pcb
├── sym-lib-table
├── fp-lib-table
└── lib/
    └── MB-KiCad-Library/   # Git submodule
```

Add the submodule:

```bash
git submodule add <MB-KiCad-Library-Git-URL> lib/MB-KiCad-Library
```

## Bind the frozen library without overwriting project libraries

Do **not** replace an existing customer `sym-lib-table` or `fp-lib-table`. Add the MB table as a nested **Table** entry in the **Project Specific Libraries** tab instead:

- Symbols: `${KIPRJMOD}/lib/MB-KiCad-Library/integration/project-tables/sym-lib-table`
- Footprints: `${KIPRJMOD}/lib/MB-KiCad-Library/integration/project-tables/fp-lib-table`

In KiCad 10: **Preferences -> Manage Symbol Libraries / Manage Footprint Libraries -> Project Specific Libraries -> Add existing table (Table type)**.

For a completely new project with no project-local library entries yet, `integration/project-parent-tables/*.example` contains minimal top-level tables that demonstrate the required nested-table entry. Rename/copy them only when you are sure no existing project table would be overwritten.

The nested MB tables use `${KIPRJMOD}/lib/MB-KiCad-Library/...`, so they resolve the exact submodule revision recorded by Git. The child libraries retain the normal `MB_*` nicknames. If a central MB library is also installed globally, the project-specific `MB_*` entries take precedence.

KiCad 10 documents both behaviors directly: nested tables load their child libraries as if listed in the top-level table, and project-specific nicknames override matching global nicknames. See the official [KiCad 10 symbol-library documentation](https://docs.kicad.org/10.0/en/eeschema/eeschema.html#managing_symbol_libraries) and [footprint-library documentation](https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#managing_footprint_libraries).

Clone a customer project with:

```bash
git clone --recurse-submodules <customer-project-url>
```

## Updating the library baseline

Do not blindly run `git submodule update --remote` on a released design. Update intentionally:

1. Move the submodule to the desired tested MB library commit/tag.
2. Review schematic symbol changes.
3. Review footprint changes.
4. Run ERC/DRC on the customer project.
5. Compare manufacturing outputs when the PCB is already released.
6. Commit the new submodule pointer as a controlled design change.

## Customer-local parts

Customer-specific or NDA content stays outside the public MB library. Put it in a project-local library and reference it with `${KIPRJMOD}`. Those project-local libraries can coexist with the nested MB table.

## 3D-model note

Custom MB footprints may use the `MB_KICAD_LIB` path variable for 3D models. For a fully frozen automated release, set the environment variable `MB_KICAD_LIB` to the submodule path during the release/export job. KiCad allows system environment variables to override the corresponding configured KiCad path variable.

## Automated customer-project ERC/DRC

A ready GitHub Actions template is provided at `integration/customer-ci/kicad-project-ci.yml`. Copy it to `.github/workflows/kicad-project-ci.yml` in a customer project. It checks out submodules, points `MB_KICAD_LIB` at the frozen submodule, runs schematic ERC, PCB DRC, schematic/PCB parity, and refills zones for the DRC run without saving the board. Warnings and errors make the CI job fail.

The flags are part of the [KiCad 10 CLI](https://docs.kicad.org/10.0/en/cli/cli.html): `--exit-code-violations` turns findings into a failing status, `--schematic-parity` compares PCB and schematic, and `--refill-zones` refills only for the check unless `--save-board` is also supplied.
