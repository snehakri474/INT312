# Stage 1: Build React + Vite + Tailwind frontend
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python 3.11 + Flask + Gunicorn production runtime
FROM python:3.11-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_ENV=production \
    PORT=5000

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY recommender/ ./recommender/
COPY mapreduce_java/ ./mapreduce_java/
COPY tests/ ./tests/
COPY wsgi.py ./
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

RUN mkdir -p /app/backend/instance /app/recommender/artifacts

EXPOSE 5000

CMD ["sh", "-c", "python -m backend.scripts.import_seed && gunicorn --bind 0.0.0.0:${PORT:-5000} --workers ${WEB_CONCURRENCY:-2} --threads 4 --timeout 120 wsgi:app"]
