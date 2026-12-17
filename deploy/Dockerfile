# Этап 1: сайт MkDocs из labs/*.md (+ labs.json для API).
FROM python:3.13-slim AS docs
WORKDIR /src
RUN pip install --no-cache-dir mkdocs==1.6.1 mkdocs-material==9.8.0 pyyaml==6.0.3
COPY tools tools
COPY labs labs
COPY docs docs
RUN python tools/build_docs.py \
 && python tools/export_labs.py build/labs.json \
 && cd docs && NO_MKDOCS_2_WARNING=1 mkdocs build --strict \
 && ! grep -rl "Спецификация для реализации проверок" /src/build/site

# Этап 2: FastAPI + готовая статика.
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    DB_PATH=/data/labs.db LABS_JSON=/app/labs.json SITE_DIR=/app/site
WORKDIR /app
COPY server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server/app app
COPY --from=docs /src/build/labs.json labs.json
COPY --from=docs /src/build/site site
EXPOSE 8000
CMD ["uvicorn", "--factory", "app.main:asgi", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-server-header"]
