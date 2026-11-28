#!/bin/sh
set -eu

repo=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
exec env -i PATH=/usr/bin:/bin HOME="$HOME" LANG=C.UTF-8 HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_TELEMETRY=1 \
    "$repo/.venv/bin/python" -I -m support_ai.local_ml.supervisor "$@"
