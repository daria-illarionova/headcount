# syntax=docker/dockerfile:1

# ---------- Stage 1: build the virtual environment and static files ----------
FROM python:3.15-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

# Dependencies first: rebuilt only when pyproject.toml or uv.lock change.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project --no-dev

# Then the code, which changes on almost every build.
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev


# The admin's CSS and JavaScript, collected at build time.
# Both values are placeholders: collecting files uses no secrets and no database.
RUN DJANGO_SECRET_KEY=collectstatic-only \
    DATABASE_URL=postgres://placeholder:placeholder@localhost:5432/placeholder \
    .venv/bin/python manage.py collectstatic --noinput


# ---------- Stage 2: the image that runs ----------
FROM python:3.15-slim

RUN groupadd --system app && useradd --system --gid app --no-create-home app

WORKDIR /app
COPY --from=builder --chown=app:app /app /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

USER app
EXPOSE 8000

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--access-logfile", "-"]