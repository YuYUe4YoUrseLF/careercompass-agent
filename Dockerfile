# CareerCompass API (FastAPI + scoring engine + poster rendering)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CAREERCOMPASS_DB=/app/data/runtime/careercompass.sqlite3

# fonts-noto-cjk: Chinese text on the result poster
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-noto-cjk curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY careercompass ./careercompass
COPY apps/__init__.py ./apps/__init__.py
COPY apps/api ./apps/api
# install exactly the versions pinned in uv.lock, then the project itself
RUN pip install --no-cache-dir uv \
    && uv export --frozen --no-dev --no-emit-project --no-hashes -o /tmp/requirements.txt \
    && uv pip install --system --no-cache -r /tmp/requirements.txt \
    && uv pip install --system --no-cache --no-deps -e . \
    && rm /tmp/requirements.txt
COPY config.yaml ./
COPY data ./data
COPY prompts ./prompts
COPY templates ./templates
COPY assets ./assets

RUN useradd --create-home --uid 10001 app && mkdir -p /app/data/runtime && chown -R app /app/data/runtime
USER app
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --start-period=5s --retries=3 CMD curl -fsS http://localhost:8000/api/health || exit 1
CMD ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
