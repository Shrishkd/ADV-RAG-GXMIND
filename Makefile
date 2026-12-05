PYTHON ?= python3.11
export PYTHONPATH := src

.PHONY: setup migrate seed test
setup:
	$(PYTHON) -m pip install --no-index --find-links ./wheels --require-hashes -r requirements.lock.txt

migrate:
	$(PYTHON) -m gxp.db.migrations

seed:
	$(PYTHON) scripts/seed_corpus.py

test:
	$(PYTHON) -m pytest tests
