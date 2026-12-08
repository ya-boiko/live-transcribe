FROM ghcr.io/astral-sh/uv:0.9.18-python3.14-bookworm-slim
WORKDIR /srv/live-transcribe
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache
COPY app ./app
USER 65534:65534
CMD [".venv/bin/uvicorn", "--factory", "app.main:create_app", "--host", "0.0.0.0", "--port", "8000", "--ws-max-size", "3200", "--ws-max-queue", "4"]
