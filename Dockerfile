# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Run the application as an unprivileged user.
RUN useradd --create-home --shell /usr/sbin/nologin app

# Copy only the files required to build and install the application.
COPY pyproject.toml README.md ./
COPY src ./src

RUN python -m pip install --upgrade pip \
    && python -m pip install .

USER app

EXPOSE 8000

# Production command: no reload, and no default access log because the
# request middleware already logs every request with its request ID.
CMD ["uvicorn", "tracking_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
