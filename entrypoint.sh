#!/bin/sh
# entrypoint.sh — downloads the whisper model to /models volume on first run,
# then exec's CMD (uvicorn) as PID 1.
# Source: Docker official ENTRYPOINT best practices
set -e

MODEL="${WHISPER_MODEL:-small}"

# Validate against supported model allowlist — fail fast on typos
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
    echo "Whisper model '${MODEL}' not found in volume. Downloading..."
    mkdir -p /models
    # --location follows HuggingFace redirects; --fail exits non-zero on HTTP error
    curl --location --fail --progress-bar \
         --output "${MODEL_FILE}" \
         "${MODEL_URL}" \
    || (
        echo "First attempt failed. Retrying in 30s (HuggingFace rate limit)..."
        sleep 30
        curl --location --fail --progress-bar \
             --output "${MODEL_FILE}" \
             "${MODEL_URL}"
    ) \
    || { echo "ERROR: Could not download model '${MODEL}'. Remove partial file and retry."; rm -f "${MODEL_FILE}"; exit 1; }
    echo "Model ready: ${MODEL_FILE}"
else
    echo "Whisper model '${MODEL}' found at ${MODEL_FILE} — skipping download."
fi

# exec replaces this shell with CMD so uvicorn becomes PID 1 and receives SIGTERM on docker stop
exec "$@"
