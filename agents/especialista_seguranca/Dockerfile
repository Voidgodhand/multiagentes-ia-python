# Agente: especialista_seguranca (porta 8001). Build a partir da raiz: docker build -f agents/especialista_seguranca/Dockerfile .
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Manifestos de todos os membros do workspace (necessários para o uv resolver o lock)
COPY pyproject.toml uv.lock ./
COPY agents/common/pyproject.toml agents/common/pyproject.toml
COPY agents/orquestrador/pyproject.toml agents/orquestrador/pyproject.toml
COPY agents/especialista_seguranca/pyproject.toml agents/especialista_seguranca/pyproject.toml
COPY agents/especialista_comercial/pyproject.toml agents/especialista_comercial/pyproject.toml
COPY tests_e2e/pyproject.toml tests_e2e/pyproject.toml
# Código: pacote comum + o próprio agente
COPY agents/common/src agents/common/src
COPY agents/especialista_seguranca agents/especialista_seguranca
RUN uv sync --frozen --no-dev --package especialista-seguranca

FROM python:3.12-slim
RUN useradd --system --uid 10001 app
WORKDIR /app
COPY --from=builder --chown=app:app /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PORT=8001
USER app
EXPOSE 8001
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=3)"
CMD ["sh", "-c", "uvicorn --factory especialista_seguranca.main:criar_app --host 0.0.0.0 --port ${PORT} --no-access-log"]
