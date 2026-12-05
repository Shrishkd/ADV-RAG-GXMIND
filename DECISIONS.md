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

## Audit verification and corpus seeding

Audit writes share a transaction with the business change. Verification returns the earliest inconsistent sequence number. SQLite's sequence counter also reveals a truncated tail when that counter survives. An administrator with full database access could rebuild the chain and counter together. Independent verification of such a rewrite would require an externally retained checkpoint.

Run `make seed` after setup, or in PowerShell set `$env:PYTHONPATH = "src"` and run `python scripts/seed_corpus.py`. The command checks the published fixture bytes and imports the historical document versions and deviations in one audited transaction. Repeating the command skips matching records. To reproduce the source files in a separate directory, run `python scripts/seed_corpus.py --generate-only --data-dir storage/reproduced` with the same Python path.

Fixture user and deviation IDs use a reserved negative range. The seeding principal has a disabled password. Historical occurrence dates belong to the fixtures, while audit timestamps record the actual import. SOP-QA-004 section 5.2 changes its fictional notification window from 24 to 12 hours on 2025-04-01 and to 8 hours on 2026-02-01. Section chunking and retrieval indexes follow in phases 4 and 5.

## Dated retrieval and evaluation

Publication windows use inclusive start dates and exclusive end dates. Historical queries include a superseded revision during the interval in which it governed. A query restricted to today's effective status would lose that history. SQLite grants and the occurrence date determine the passages eligible for both search legs. On this training corpus, building the FAISS index from that subset guarantees that unauthorized passages never enter the index or reranker for the request.

Section windows count word and punctuation tokens. The inference server separately applies its model tokenizer and context limit. The local cross-encoder scores at most 20 candidates, and the draft receives at most five passages. Review pages recheck the current viewer's grants before showing a stored draft.

Ten fixed calibration cases select the evidence threshold. Forty different cases supply the reported end-to-end metrics. The extraction model's summary drives the live retrieval query. The report identifies the raw-query calibration difference and the synthetic source of the labels. Optional evaluation checkpoints hold real completed case outputs inside ignored storage so a CPU run can resume.

## Reproducible runtime

The model registry pins the upstream commit and all staged file hashes. A separate manifest pins the b13004 CPU server and adjacent libraries for Windows and Linux x86-64. Linux uses the CPU-only PyTorch distribution. Runtime setup reads the wheelhouse with the package index disabled. The container proof adds OS-level network isolation around the Python socket guard. Server warm-up is deferred to the first request to allow startup on memory-constrained machines.
