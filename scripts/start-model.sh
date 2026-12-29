#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
: "${LLM_PATH:?请设置本地 Qwen 目录}"
: "${BGE_PATH:?请设置本地 BGE 目录}"
export HF_HUB_OFFLINE=1 ANONYMIZED_TELEMETRY=False
exec python -B gateway.py
