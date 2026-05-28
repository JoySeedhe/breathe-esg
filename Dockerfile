FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DJANGO_SETTINGS_MODULE=config.settings

WORKDIR /app

# System deps for psycopg2
RUN apt-get update && \
    apt-get install -y --no-install-recommends libpq-dev gcc curl && \
    rm -rf /var/lib/apt/lists/*

# Install Node.js 20 for frontend build
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get install -y nodejs && \
    rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copy all source
COPY backend/ ./backend/
COPY frontend/ ./frontend/

# Build React frontend
RUN cd frontend && npm ci && npm run build

# Collect static files (includes frontend/dist via STATICFILES_DIRS)
RUN cd backend && SECRET_KEY=build-placeholder python manage.py collectstatic --noinput

# Remove node_modules to slim image
RUN rm -rf frontend/node_modules

EXPOSE 8000

CMD ["sh", "-c", "cd /app/backend && gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --timeout 120"]
