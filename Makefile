PYTHON ?= python3.11
export PYTHONPATH := src

.PHONY: setup migrate test
setup:
	$(PYTHON) -m pip install --no-index --find-links ./wheels --require-hashes -r requirements.lock.txt

migrate:
	$(PYTHON) -m gxp.db.migrations

test:
	$(PYTHON) -m pytest tests
