# Verification and release gate

A custom part is considered ready only after the following checks are complete.

## Symbol

- Manufacturer and exact MPN checked against the primary manufacturer source.
- Datasheet URL points to the primary manufacturer source where possible.
- Every pin number and pin name checked.
- Electrical pin types reviewed for ERC behavior.
- Multi-unit and stacked-pin behavior reviewed if applicable.
- Footprint field points to the intended package.

## Footprint

- Package dimensions checked against the datasheet/package drawing.
- Pad dimensions and pitch checked.
- Pin 1/orientation checked.
- Solder mask and paste behavior checked, especially exposed pads.
- Fab, silkscreen and courtyard reviewed.
- Mounting/NPTH features reviewed.
- Symbol pin numbers and footprint pad numbers match.

## Automated gates

`python -m unittest discover -v` exercises the parser and validator against valid and invalid fixtures without requiring KiCad.

`python tools/check_library.py` checks repository structure, required metadata, cross-platform names, public/private boundaries, Footprint syntax, internal file existence, pin/pad sets, footprint fields/layers and portable 3D references. Repeated pad numbers and footprint-only pad numbers are warnings because both can represent legitimate designs and still require review.

`python tools/validate_with_kicad.py` asks the installed KiCad CLI to parse and export all non-empty symbol/footprint libraries. It also parses the known-good unpacked symbol and footprint fixtures, so the native gate performs real work even before the first production component is added. This catches syntax/format problems using KiCad itself rather than a custom parser alone.

`python tools/generate_tables.py --check` and `python tools/generate_component_index.py --check` prevent generated registration/index files from drifting.

`python tools/check_all.py --require-kicad` runs the complete local gate. The CI workflow repeats it with the official KiCad 10 Docker image.

## What automation cannot certify

No script can prove that a land pattern is physically correct for a package simply because the file parses. Datasheet dimensions, pin-1 orientation, thermal-pad rules and manufacturing intent still require an engineering review.

## Definition of done

A component is complete only when all automated gates and CI pass, the symbol opens in KiCad, its internal footprint reference resolves, and the manual Symbol and Footprint lists above are fully reviewed. For third-party assets, the source and redistribution license must also be recorded. Warnings must be resolved or explicitly justified in the component review; they are not silent approval.
