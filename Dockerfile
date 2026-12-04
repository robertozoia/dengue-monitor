# syntax=docker/dockerfile:1.7
#
# Two images from one file:
#   --target pipeline   Python pipeline + headless Chromium (fetch, scrape, build data)
#   --target web        nginx serving the built dashboard
#
# See docker-compose.yml for how they share data.

########################  pipeline  ########################
FROM python:3.13-slim-bookworm AS pipeline

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependencies first (cached layer), then Chromium and its system libraries.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project
# Playwright's bundled Node needs libatomic1 (missing from slim images on arm64)
# before it can install Chromium's own dependencies. The scraper runs headless,
# so the smaller chromium-headless-shell is enough (--only-shell).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*

COPY pipeline ./pipeline
COPY docker/pipeline-loop.sh /usr/local/bin/pipeline-loop
RUN chmod +x /usr/local/bin/pipeline-loop

# data/ and site/public/data/ are expected as bind mounts (see compose file);
# the committed copies are baked in so the image also works standalone.
COPY data ./data
COPY site/public/data ./site/public/data

# Default: one full update (fetch CSV if changed, scrape Sala if new cutoff, build).
CMD ["python", "-m", "pipeline.run"]

########################  web build  ########################
FROM node:22-alpine AS web-build
WORKDIR /site
COPY site/package.json site/package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY site/ ./
RUN npm run build

########################  web  ########################
FROM nginx:1.27-alpine AS web
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=web-build /site/dist /usr/share/nginx/html
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s CMD wget -qO- http://127.0.0.1/data/meta.json >/dev/null || exit 1
