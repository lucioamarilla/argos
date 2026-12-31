FROM python:3.12-slim AS base
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY alembic.ini .
COPY migraciones migraciones
COPY app app
RUN mkdir /datos && chown nobody /datos

FROM base AS pruebas
ENV PYTHONPATH=/srv
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY tests tests
USER nobody
CMD ["pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS app
USER nobody
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
