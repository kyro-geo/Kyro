# One image for the API and the worker: they share code and must run the same version of it.
# Build from the repository root: docker build -f infra/Dockerfile .
FROM public.ecr.aws/docker/library/python:3.12.16-slim-trixie AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.16 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Third-party packages first, so a code change does not download them again.
COPY pyproject.toml uv.lock .python-version ./
COPY apps/api/pyproject.toml apps/api/
COPY apps/worker/pyproject.toml apps/worker/
RUN uv sync --locked --no-dev --no-install-workspace
COPY apps apps
RUN uv sync --locked --no-dev --no-editable

FROM public.ecr.aws/docker/library/python:3.12.16-slim-trixie
RUN useradd --system --uid 10001 kyro && install -d -o kyro /models
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 FASTEMBED_CACHE_PATH=/models \
    HF_HOME=/models/hf HF_HUB_DISABLE_TELEMETRY=1
WORKDIR /app
USER kyro
CMD ["uvicorn", "kyro_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
