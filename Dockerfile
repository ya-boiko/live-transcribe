FROM python:3.14.0-slim AS build

WORKDIR /workspace

RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get -yq dist-upgrade && \
  DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends \
    gettext \
    curl \
    build-essential \
    libpq-dev

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
RUN uv sync --frozen --no-dev

FROM python:3.14.0-slim AS runtime

RUN apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get -yq dist-upgrade && \
  DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends \
    curl \
    libpq-dev

ENV PATH="/workspace/.venv/bin:$PATH"

COPY --from=build /workspace /workspace
WORKDIR /workspace

CMD [ "./entrypoint.sh" ]
