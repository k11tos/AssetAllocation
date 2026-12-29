FROM python:3.14-alpine AS build

WORKDIR /py_app
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never

COPY pyproject.toml uv.lock README.md ./
# Install locked runtime dependencies. The TA-Lib wheel bundles the C library,
# and Peewee is installed from its locked source distribution.
RUN uv sync --locked --no-dev --no-install-project

COPY strategies ./strategies/
COPY services ./services/
COPY utils ./utils/
COPY *.py ./
# Install the editable app and its entry points after the locked dependencies.
RUN uv pip install --python /opt/venv/bin/python --no-deps -e .

FROM python:3.14-alpine

WORKDIR /py_app
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN adduser -D -s /bin/sh app
COPY --from=build /opt/venv /opt/venv
COPY --chown=app:app . .
RUN chown app:app /py_app
USER app

ENTRYPOINT ["python"]
CMD ["main.py"]
