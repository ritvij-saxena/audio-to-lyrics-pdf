# ── BUILDER STAGE ──────────────────────────────────────────────────────────────
# Compiles whisper.cpp with static linking and downloads the medium model.
# Using python:3.11-slim (Debian Bookworm) to avoid Alpine musl libc issues.
FROM python:3.11-slim AS builder

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    cmake \
    build-essential \
    curl \
    wget \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

# Clone whisper.cpp
RUN git clone https://github.com/ggml-org/whisper.cpp.git .

# Build with static linking (CRITICAL: without -DBUILD_SHARED_LIBS=0 the binary
# is broken in the runtime stage due to missing libggml.so)
RUN cmake -B build -DBUILD_SHARED_LIBS=0 \
    && cmake --build build -j --config Release

# Download the ggml-small model with a single retry for HuggingFace rate limiting
RUN bash models/download-ggml-model.sh small \
    || (sleep 30 && bash models/download-ggml-model.sh small)


# ── RUNTIME STAGE ──────────────────────────────────────────────────────────────
# Clean python:3.11-slim image with only the compiled binary, model, and Python deps.
FROM python:3.11-slim AS runtime

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

# Copy whisper-cli binary from builder (binary was renamed in 2024; not ./main)
COPY --from=builder /build/build/bin/whisper-cli /usr/local/bin/whisper-cli

# Copy the baked-in model
COPY --from=builder /build/models/ggml-small.bin /models/ggml-small.bin

# Install Python dependencies (no version pin on yt-dlp — it updates to fix YouTube breakage)
RUN pip install --no-cache-dir yt-dlp fpdf2 "fastapi[standard]" sse-starlette uharfbuzz

# Copy application source (created in Plan 02)
COPY src/ /app/src/

WORKDIR /app

# Add src/ to PYTHONPATH so bare imports (e.g. 'from pipeline import run_pipeline')
# work both in the uvicorn web server path (src.web_server:app) and the CLI path
# (python src/main.py). Without this, uvicorn's module import context does not
# include /app/src and bare imports fail with ModuleNotFoundError.
ENV PYTHONPATH=/app/src

EXPOSE 8000

CMD ["uvicorn", "src.web_server:app", "--host", "0.0.0.0", "--port", "8000"]
