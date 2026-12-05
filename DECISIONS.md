# Offline assistant implementation decisions

## Phase 1

The assistant lives in `src/gxp` and uses a separate SQLite database. The existing retrieval experiments can therefore keep their own entry points, dependencies and data.

The phase 1 lock covers settings, tests and their transitive dependencies for Python 3.11. Each later phase adds its runtime packages when it introduces the code that uses them. Stage wheels on the same operating system and CPU architecture as the evaluation machine.

From the repository root, activate a Python 3.11 environment, run `sh scripts/vendor_wheels.sh` while online, then run `make setup migrate test` offline. Set `PYTHON=python` if the active interpreter uses that executable name. On Windows PowerShell, use the following equivalent commands inside the active environment:

```powershell
python -m pip download --only-binary=:all: --require-hashes -r requirements.lock.txt -d wheels
python -m pip install --no-index --find-links wheels --require-hashes -r requirements.lock.txt
$env:PYTHONPATH = "src"
python -m gxp.db.migrations
python -m pytest tests
```

Configuration reads `.env` from the working directory. Copy `.env.example` to set the database path, seed or context length. Startup forces offline Hugging Face and tokenizer flags. End-to-end egress testing belongs to phase 13.

Schema version 1 uses SQLite's user_version and a single write transaction for initialization. An unversioned database containing other tables is rejected to protect existing experiment data. Application sessions enable foreign keys and WAL. The audit table reserves fields for phase 2 chain verification.
