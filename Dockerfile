# =============================================================================
# ScientiaGraph — Multi-Stage Production Dockerfile (React 19 + FastAPI)
# Serve o frontend compilado (frontend/dist) e a API (/api/v1/...) na mesma
# origem HTTPS, conectado ao Supabase PostgreSQL (Modo B) com login obrigatório.
# =============================================================================

# --- Stage 1: Build estático do Frontend React 19 + Tailwind CSS v4 ---
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build

# --- Stage 2: Runtime Python 3.13 + FastAPI + Uvicorn ---
FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    SCIENTIAGRAPH_FRONTEND_DIST=/app/frontend/dist \
    PORT=8000

WORKDIR /app

# Dependências Python enxutas (sem Streamlit/Plotly)
COPY requirements-api.txt ./
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements-api.txt

# Código-fonte, configurações canônicas e build estático do frontend
COPY pyproject.toml ./
COPY config/ ./config/
COPY src/ ./src/
COPY --from=frontend-builder /build/frontend/dist ./frontend/dist

# Diretórios de trabalho graváveis para caches temporários / logs de lote
RUN mkdir -p /app/data/operacoes_lote /app/data/reports

EXPOSE 8000

CMD ["sh", "-c", "uvicorn scientiagraph.api.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
