FROM python:3.13-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py database.py ./
COPY models models
COPY routers routers
COPY schemas schemas
COPY utils utils
COPY scripts scripts

FROM base AS dev
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--reload"]

FROM base AS prod
RUN useradd --create-home app
USER app
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
