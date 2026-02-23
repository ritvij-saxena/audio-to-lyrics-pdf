#!/bin/sh
# entrypoint.sh — prepares transcription models (worker mode only), then
# exec's CMD as PID 1.  The API role skips model setup entirely.
set -e

ROLE="${ROLE:-worker}"

if [ "$ROLE" = "api" ]; then
    echo "API mode — skipping model setup."
    exec "$@"
fi

# ── Worker mode: ensure both transcription models are ready ────────────────

# whisper.cpp model (English / auto-detect)
MODEL="${WHISPER_MODEL:-large-v3-turbo}"
case "$MODEL" in
  small|medium|large-v3-turbo) ;;
  *)
    echo "ERROR: WHISPER_MODEL='${MODEL}' is not supported."
    echo "Valid values: small, medium, large-v3-turbo"
    exit 1
    ;;
esac

MODEL_FILE="/models/ggml-${MODEL}.bin"
MODEL_URL="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-${MODEL}.bin"

if [ ! -f "${MODEL_FILE}" ]; then
    echo "Downloading whisper model '${MODEL}'..."
    mkdir -p /models
    curl --location --fail --progress-bar \
         --output "${MODEL_FILE}" "${MODEL_URL}" \
    || (
        echo "First attempt failed. Retrying in 30s..."
        sleep 30
        curl --location --fail --progress-bar \
             --output "${MODEL_FILE}" "${MODEL_URL}"
    ) \
    || { echo "ERROR: Could not download '${MODEL}'."; rm -f "${MODEL_FILE}"; exit 1; }
    echo "Model ready: ${MODEL_FILE}"
else
    echo "Whisper model '${MODEL}' found — skipping download."
fi

exec "$@"
