PYTHON ?= python3

.PHONY: test lint format

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

lint:
	$(PYTHON) -m ruff check src tests scripts freecad
	$(PYTHON) -m ruff format --check src tests scripts freecad

format:
	$(PYTHON) -m ruff format src tests scripts freecad
