# BALKADU API image. Build from the repository root (the migration runner reads ../database):
#   docker build -f backend/Dockerfile -t balkadu-api .
#
# The same image runs three things, chosen by the command:
#   (default)                                         the API on $PORT (8000 if unset)
#   python -m balkadu.platform.migrate --dsn <dsn>    apply database/migrations (forward-only)
#   python -m balkadu.platform.maintenance            the nightly job (exit 0 ok, 1 failed deletions, 2 crash)

FROM python:3.12-slim-bookworm AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1
RUN pip install --no-cache-dir uv==0.13.10
WORKDIR /app/backend
# Dependencies first, so a code change doesn't reinstall them.
COPY backend/pyproject.toml backend/uv.lock backend/README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/balkadu ./balkadu
RUN uv sync --frozen --no-dev

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PATH="/app/backend/.venv/bin:$PATH"
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app
# Laid out as in the repository: the migration runner finds ../database/migrations.
COPY --from=build /app/backend /app/backend
COPY database /app/database
WORKDIR /app/backend
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT','8000'), timeout=4)"
# The app reads X-Forwarded-For itself (BALKADU_TRUSTED_PROXY_HOPS), so uvicorn must not.
CMD ["sh", "-c", "exec uvicorn balkadu.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000} --no-proxy-headers"]
