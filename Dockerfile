# syntax=docker/dockerfile:1.7
# One image for every backend: RAG_BACKEND selects local, bedrock, vertex or databricks.
# Base images are pinned by digest; Dependabot moves the tag and digest together.

FROM ghcr.io/astral-sh/uv:0.13@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb AS uv

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project --extra aws --extra gcp --extra databricks
COPY README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable --extra aws --extra gcp --extra databricks

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS runtime
LABEL org.opencontainers.image.source="https://github.com/MuhFawad1/multicloud-rag" \
      org.opencontainers.image.description="Policy RAG service with Bedrock, Vertex AI and Databricks retrieval behind llm-gateway" \
      org.opencontainers.image.licenses="MIT"
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/* \
 && groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app
COPY --from=build /app/.venv /app/.venv
COPY corpus /app/corpus
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 RAG_CORPUS_DIR=/app/corpus
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz')"]
CMD ["uvicorn", "multicloud_rag.api:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
