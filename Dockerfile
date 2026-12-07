# Uma imagem para todos os componentes Python do Comparaí. Cada contêiner do
# docker-compose.yml roda um componente diferente a partir dela (um serviço de
# supermercado, o backend, o site do cliente ou o painel).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Só o que roda em produção (matplotlib e pytest ficam para experimentos e testes).
RUN pip install "fastapi>=0.115" "uvicorn[standard]>=0.30" "httpx>=0.27"

COPY common ./common
COPY services ./services
COPY backend ./backend
COPY frontend ./frontend

RUN useradd --create-home comparai && mkdir -p /app/logs && chown comparai /app/logs
USER comparai
