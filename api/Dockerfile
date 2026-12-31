FROM node:24-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --silent
COPY web ./
RUN npm run build

FROM python:3.12-slim AS base
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY api/alembic.ini .
COPY api/migraciones migraciones
COPY api/app app
RUN mkdir /datos && chown nobody /datos

FROM base AS pruebas
ENV PYTHONPATH=/srv
COPY api/requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY api/tests tests
USER nobody
CMD ["pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS app
COPY --from=web /web/dist web
USER nobody
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
