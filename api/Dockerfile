FROM node:24-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --silent
COPY web ./
RUN npm run build

FROM python:3.12-slim AS base
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 XDG_CACHE_HOME=/tmp/cache
# Lo que WeasyPrint necesita del sistema para dibujar el PDF.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
# Las mismas letras que la interfaz, para los reportes.
COPY --from=web /web/node_modules/@fontsource/bricolage-grotesque/files/bricolage-grotesque-latin-700-normal.woff2 \
    /web/node_modules/@fontsource/inter/files/inter-latin-400-normal.woff2 \
    /web/node_modules/@fontsource/inter/files/inter-latin-600-normal.woff2 \
    /web/node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-400-normal.woff2 \
    letras/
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
# pip no se usa en marcha y acumula avisos de seguridad.
RUN pip uninstall -y pip
USER nobody
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
