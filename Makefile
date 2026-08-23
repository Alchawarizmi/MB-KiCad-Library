PYTHON ?= python3

.PHONY: check check-strict test tables index hooks release

check:
	$(PYTHON) tools/check_all.py

check-strict:
	$(PYTHON) tools/check_all.py --require-kicad

test:
	$(PYTHON) -m unittest discover -v

tables:
	$(PYTHON) tools/generate_tables.py

index:
	$(PYTHON) tools/generate_component_index.py

hooks:
	$(PYTHON) tools/install_git_hooks.py

release:
	$(PYTHON) tools/build_release.py --output dist
