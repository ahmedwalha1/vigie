FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OLLAMA_URL=http://ollama:11434

WORKDIR /app

COPY docker/rag.requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY rag_cards ./rag_cards
COPY rag_service ./rag_service

RUN useradd --create-home vigie
USER vigie

EXPOSE 8002
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8002/health')"
CMD ["python", "-m", "uvicorn", "rag_service.app:app", "--host", "0.0.0.0", "--port", "8002"]
