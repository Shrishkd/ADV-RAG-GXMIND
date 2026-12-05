#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec "${PYTHON:-python3.11}" scripts/stage_models.py
