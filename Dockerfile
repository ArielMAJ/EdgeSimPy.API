# syntax=docker/dockerfile:1
FROM python:3.12-slim AS build

# One of the dependencies comes from GitHub
RUN apt-get update && apt-get install -y --no-install-recommends git

ENV PIP_DISABLE_PIP_VERSION_CHECK=1

COPY requirements.txt .
RUN python -m venv /venv
RUN --mount=type=cache,target=/root/.cache/pip \
    /venv/bin/pip install -r requirements.txt
# Packages come with their own tests, and pip isn't needed to run
RUN find /venv -type d \( -name tests -o -name test \) -path "*site-packages*" -prune -exec rm -rf {} + \
    && rm -rf /venv/lib/python3.12/site-packages/pip


FROM python:3.12-slim

ENV PATH="/venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN useradd --no-create-home --uid 1000 app

COPY --from=build /venv /venv
COPY src ./src

USER app

EXPOSE 3000

HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --start-interval=1s \
  CMD ["python", "-c", "import os, urllib.request as r; r.urlopen(f'http://127.0.0.1:{os.getenv(\"APPLICATION_PORT\", \"3000\")}/health', timeout=3)"]

CMD ["python", "-m", "src.main"]
