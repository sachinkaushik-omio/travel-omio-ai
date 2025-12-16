FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY . /app

# Build-time toggle: default to smaller prod images (no pip cache).
# Override in dev with: --build-arg PIP_NO_CACHE_DIR=false
ARG PIP_NO_CACHE_DIR=1

RUN PIP_NO_CACHE_DIR=${PIP_NO_CACHE_DIR} python -m pip install --upgrade pip && \
    PIP_NO_CACHE_DIR=${PIP_NO_CACHE_DIR} python -m pip install .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

