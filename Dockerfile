ARG PYTHON_IMAGE=python:3.12.16-slim-trixie@sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b
ARG OFFLINE_RUNTIME_IMAGE=support-ai-ffmpeg-deps:7.1.5-deb13-linux-amd64
FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM ${PYTHON_IMAGE} AS build-source
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_HTTP_TIMEOUT=90 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock ./
COPY src ./src

FROM build-source AS build
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-editable --python /usr/local/bin/python

FROM build-source AS build-offline
COPY --from=part3a_uv_cache / /tmp/part3a-uv/
RUN UV_CACHE_DIR=/tmp/part3a-uv uv sync --offline --locked --no-dev --no-editable --python /usr/local/bin/python

FROM ${OFFLINE_RUNTIME_IMAGE} AS offline
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY --from=build-offline /app/.venv ./.venv
COPY alembic.ini ./
COPY migrations ./migrations
ENV PYTHONPATH=/app
USER support
CMD ["python", "-m", "support_ai", "--host", "0.0.0.0"]

FROM ${PYTHON_IMAGE} AS ffmpeg-deps
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
ARG FFMPEG_VERSION=7:7.1.5-0+deb13u1
ARG DEBIAN_SNAPSHOT=20261126T000000Z
RUN sed -i \
      "s|http://deb.debian.org/debian-security|https://snapshot.debian.org/archive/debian-security/${DEBIAN_SNAPSHOT}/|g; \
       s|http://deb.debian.org/debian|https://snapshot.debian.org/archive/debian/${DEBIAN_SNAPSHOT}/|g; \
       /^Signed-By:/a Check-Valid-Until: no" /etc/apt/sources.list.d/debian.sources \
    && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=12 update \
    && apt-get -o Acquire::Retries=2 -o Acquire::https::Timeout=12 install -y --no-install-recommends ffmpeg="${FFMPEG_VERSION}" \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 support && useradd -u 10001 -g support support

FROM ffmpeg-deps AS runtime
COPY --from=build /app/.venv ./.venv
COPY alembic.ini ./
COPY migrations ./migrations
ENV PYTHONPATH=/app
USER support
CMD ["python", "-m", "support_ai", "--host", "0.0.0.0"]
