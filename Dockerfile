# Vigie in one image: the UI is built here and served by the API on :8001.
# Ollama stays on the host (models already pulled there): OLLAMA_URL in docker-compose.yml.
FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CELL_DATA_DIR=/data
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
COPY cell ./cell
# editable: cell stays in /app so the API finds frontend/dist next to it; pymupdf is for rag_cards
RUN pip install --no-cache-dir -e . pymupdf
COPY config.yaml rules.yaml ./
COPY config ./config
COPY rag_cards ./rag_cards
COPY --from=ui /ui/dist ./frontend/dist
COPY frontend/public/brand ./frontend/public/brand
EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/health')"
CMD ["python", "-m", "uvicorn", "cell.api.app:app", "--host", "0.0.0.0", "--port", "8001"]
