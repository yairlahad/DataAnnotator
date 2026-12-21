# DataAnnotator image: Python and the pinned libraries only. The code is mounted at run time (run.sh),
# so code changes need no rebuild; run.sh rebuilds by itself when pyproject.toml or uv.lock change.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH=/opt/venv/bin:$PATH \
    HF_HOME=/cache/huggingface

WORKDIR /deps
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-cache --extra gpu && chmod -R a+rX /opt/venv
