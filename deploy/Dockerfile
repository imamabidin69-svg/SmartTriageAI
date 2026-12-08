# syntax=docker/dockerfile:1
# Image produksi SmartTriage AI: web React (admin dan Eir) di-build dulu, lalu Flask + Gunicorn menyajikan API
# dan hasil build web dari origin yang sama (lihat backend/app/routes/spa.py).
#
# Build dari root repo (berkas abaian yang dipakai: deploy/Dockerfile.dockerignore):
#   docker build -f deploy/Dockerfile -t smarttriage .
#
# Rahasia (SECRET_KEY, DATABASE_URL, GROQ_API_KEY, dan lainnya) tidak pernah dimasukkan ke image.
# Semuanya diisi sebagai environment variable saat container dijalankan. Lihat CATATAN-DEPLOY-RAILWAY.md.

# ---- Tahap 1: build web React ----
FROM node:22.23.5-bookworm-slim AS web
WORKDIR /src/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---- Tahap 2: backend Flask ----
FROM python:3.12.16-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production \
    FLASK_APP=run.py

# Susunannya sama dengan repo: /app/backend dan /app/web/dist bersebelahan, jadi WEB_DIST_PATH bawaan
# (../web/dist dari folder backend) langsung cocok.
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt

COPY backend/ ./
COPY --from=web /src/web/dist /app/web/dist

# Aplikasi berjalan sebagai user biasa, bukan root.
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin smarttriage
USER smarttriage

EXPOSE 8000
# Satu worker karena pembatas percobaan login disimpan di memori proses. PORT diisi Railway; di laptop bawaannya 8000.
# Bentuk sh -c dipakai supaya ${PORT} diganti nilainya. Socket kontrol Gunicorn dimatikan karena tidak dipakai
# dan user aplikasi sengaja tidak punya folder home.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 8 --timeout 60 --no-control-socket --access-logfile - run:app"]
