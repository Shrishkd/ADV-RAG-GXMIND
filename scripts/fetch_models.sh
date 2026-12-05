#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
"${PYTHON:-python3.11}" scripts/stage_models.py
exec "${PYTHON:-python3.11}" scripts/stage_server.py
