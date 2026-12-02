FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements-transcoder.txt .
RUN pip install --no-cache-dir -r requirements-transcoder.txt
RUN pip install --no-cache-dir 'alembic>=1.14,<2'
COPY transcoder ./transcoder
EXPOSE 8001
CMD ["sh", "-c", "alembic -c transcoder/alembic.ini upgrade head && uvicorn transcoder.app:app --host 0.0.0.0 --port 8001"]
