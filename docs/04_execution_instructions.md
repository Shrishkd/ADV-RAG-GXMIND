# Offline execution

Use Python 3.11 in an activated environment, from the repository root. The Python modules under `src` must be on the import path. GNU Make sets this automatically. In PowerShell use `$env:PYTHONPATH="src"` and in a POSIX shell use `export PYTHONPATH=src`.

## Stage while connected

On a staging machine with the target operating system, x86-64 architecture and Python 3.11, run `sh scripts/vendor_wheels.sh`. On Windows PowerShell the equivalent is `python -m pip download --only-binary=:all: --require-hashes -r requirements.lock.txt -d wheels`. Install the staged wheels into the staging environment, then run `python scripts/stage_models.py` and `python scripts/stage_server.py`. Copy the checkout, wheels and models directories to the offline host. The server staging script checks the release archive and extracts the exact native files in `config/llama_runtime.json`. The default executable path is platform-specific. Use `GXP_LLAMA_SERVER` for an alternate location containing the same registered files. [llama.cpp b13004](https://github.com/ggml-org/llama.cpp/releases/tag/b13004)

## Initialize and run

```sh
python -m pip install --no-index --find-links wheels --require-hashes -r requirements.lock.txt
python scripts/verify_models.py
python scripts/seed_corpus.py
python -m gxp.review investigator investigator SOP-QA-004
python -m gxp.review reviewer reviewer SOP-QA-004
python -m uvicorn gxp.api.app:app --host 127.0.0.1 --port 8000
```

Each provisioning command prompts for the named user's password. Add more SOP numbers to grant access when creating an account. Open the desk at loopback port 8000 and sign in with the browser's local authentication prompt. The Make targets are `setup`, `seed`, `run`, `test`, `eval`, `sbom` and `verify-offline`. Stop the application before running the model-backed evaluation on a memory-constrained machine.

## Change control

Stage a new GGUF or encoder directory from approved media. Give the model a new immutable registry ID and record all file hashes, revision and licence in the registry selected by `GXP_REGISTRY_PATH`. Retain the previous registry and media for rollback. Run `python scripts/verify_models.py` against the new registry, repeat the evaluation and review the metrics and failure cases before promotion. A new embedding model ID selects a separate vector cache. Archive the report, SBOM and review decision with the release.

## Egress and audit checks

The recorded Linux run includes the image ID, source revision, live intake duration and passing test count. To generate a fresh receipt, run `python scripts/check_egress.py --docker --report docs/offline-verification.md`. For a staged Docker model volume, add `--model-volume VOLUME_NAME`. [Recorded offline verification](offline-verification.md)

Run `python scripts/check_egress.py` with staged assets for the Python socket guard and live pipeline check. For OS isolation, first build the staging image online with `docker build -f scripts/offline.Dockerfile -t gxp-offline:py311 scripts`. Stage Linux wheels using `scripts/vendor_wheels.sh` on Linux. Stage the Linux llama-server binary at `models/bin/llama-server` with its adjacent libraries and symbolic links. Run `make verify-offline` with a running Docker daemon. The command disallows image pulling and starts the verification container with networking disabled. A Windows wheelhouse requires restaging for Linux.

Run `python -m pytest tests/test_audit_chain.py` for clean-chain verification, direct SQL controls, rollback, concurrency and deliberate corruption of a temporary database.
