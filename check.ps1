$ErrorActionPreference = "Stop"
python tools/check_all.py --require-kicad
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
