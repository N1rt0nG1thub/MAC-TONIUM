PYTHON ?= python3
PREFIX ?= $(HOME)/.local

.PHONY: install uninstall test doctor gui bundle-app clean

install:
	@bash scripts/install.sh

uninstall:
	@bash scripts/uninstall.sh

test:
	$(PYTHON) -m unittest discover -s tests -v

doctor:
	$(PYTHON) -m mac_tonium doctor

gui:
	$(PYTHON) -m mac_tonium gui

bundle-app:
	$(PYTHON) -m mac_tonium bundle-app --launcher --output dist/MAC-TONIUM.app

clean:
	rm -rf dist build *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} +
