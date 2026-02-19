#!/usr/bin/env bash
set -euo pipefail

if [ $# -ne 1 ]; then
    echo "Usage: ./run.sh <youtube-url>" >&2
    exit 1
fi

URL="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Ensure output directory exists on host (prevents Docker creating it as root)
mkdir -p "${SCRIPT_DIR}/output"

docker run --rm \
    -v "${SCRIPT_DIR}/output:/output" \
    audio-to-lyrics-pdf \
    "$URL"
