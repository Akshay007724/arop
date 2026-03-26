# -- builder ------------------------------------------------------------------
FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# -- runtime ------------------------------------------------------------------
FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=builder /install /usr/local
COPY src/ ./src/
RUN adduser --disabled-password --gecos '' appuser && mkdir -p /data && chown appuser /data
USER appuser
ENV PYTHONPATH=/app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
EXPOSE 8010
CMD ["uvicorn", "src.agent_weaver:app", "--host", "0.0.0.0", "--port", "8010"]
