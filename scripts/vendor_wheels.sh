#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
exec "${PYTHON:-python3.11}" -m pip download --require-hashes --only-binary=:all: -r requirements.lock.txt -d wheels
