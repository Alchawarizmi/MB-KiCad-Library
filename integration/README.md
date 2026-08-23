# Integration assets

- `project-tables/`: child tables that expose all MB libraries from the fixed customer-project submodule path.
- `project-parent-tables/`: minimal examples showing how a project-specific top-level table includes the MB child table as a nested `Table` entry.
- `customer-ci/`: GitHub Actions template for ERC/DRC/parity checks of a customer project using the frozen submodule.

Prefer adding the child table through KiCad's **Project Specific Libraries** UI. Never overwrite an existing customer table just to add the MB library.

Copy `customer-ci/kicad-project-ci.yml` into a customer repository's `.github/workflows/` directory. Keep the submodule at `lib/MB-KiCad-Library`, or update both the table paths and `MB_KICAD_LIB` environment value intentionally. The template requires exactly one root-level `.kicad_pro` with matching schematic and PCB filenames.
