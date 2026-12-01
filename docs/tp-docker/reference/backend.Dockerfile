FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update     && apt-get install -y --no-install-recommends libexpat1     && rm -rf /var/lib/apt/lists/*

COPY docker/backend.requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY cell ./cell
COPY config.yaml rules.yaml ./
COPY config ./config
COPY frontend/public/brand ./frontend/public/brand

RUN useradd --create-home vigie \
    && mkdir /data \
    && chown vigie /data
USER vigie
ENV CELL_DATA_DIR=/data
VOLUME /data

EXPOSE 8001
CMD ["python", "-m", "uvicorn", "cell.api.app:app", "--host", "0.0.0.0", "--port", "8001"]
