# CareerQuest API (FastAPI + scoring engine + poster rendering)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CAREERQUEST_DB=/app/data/runtime/careerquest.sqlite3

# fonts-noto-cjk: Chinese text on the result poster
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-noto-cjk curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY careerquest ./careerquest
COPY apps/__init__.py ./apps/__init__.py
COPY apps/api ./apps/api
RUN pip install --no-cache-dir uv \
    && uv pip install --system --no-cache -r pyproject.toml \
    && uv pip install --system --no-cache --no-deps -e .
COPY config.yaml ./
COPY data ./data
COPY prompts ./prompts
COPY templates ./templates
COPY assets ./assets

RUN useradd --create-home --uid 10001 app && mkdir -p /app/data/runtime && chown -R app /app/data/runtime
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fsS http://localhost:8000/api/health || exit 1
CMD ["uvicorn", "apps.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
