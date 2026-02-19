#!/usr/bin/env bash
set -euo pipefail

if [ $# -ne 1 ]; then
    echo "Usage: ./run.sh <youtube-url>" >&2
    exit 1
fi

URL="$1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Output to ~/Downloads so the PDF is immediately accessible
OUTPUT_DIR="${HOME}/Downloads"
mkdir -p "${OUTPUT_DIR}"

docker run --rm \
    -v "${OUTPUT_DIR}:/output" \
    audio-to-lyrics-pdf \
    "$URL"
