#!/usr/bin/env bash
set -o errexit

echo "==> Installing Python dependencies..."
pip install -r backend/requirements.txt

echo "==> Building React frontend..."
cd frontend
npm install
npm run build
cd ..

echo "==> Collecting static files..."
cd backend
python manage.py collectstatic --noinput
cd ..

echo "==> Running migrations..."
cd backend
python manage.py migrate --noinput
cd ..

echo "==> Build complete."
