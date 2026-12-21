# O contexto é a raiz do projeto, porque o extrator falso usa a pasta avaliacao.
FROM python:3.14-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app/backend
# Dependências primeiro: mudar o código não obriga a baixar tudo de novo.
COPY backend/pyproject.toml ./
RUN mkdir alquimista && touch alquimista/__init__.py && pip install -e .

FROM base AS testes
RUN pip install -e ".[dev]"
COPY backend ./
COPY avaliacao ../avaliacao
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider"]

# A tela é compilada com Node e só os arquivos prontos vão para a imagem da API.
FROM node:24-slim AS tela
WORKDIR /tela
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM base AS api
COPY backend/alquimista ./alquimista
COPY avaliacao ../avaliacao
COPY --from=tela /tela/dist ../frontend
ENV PASTA_TELA=/app/frontend
RUN useradd --no-create-home alquimista
USER alquimista
CMD ["sh", "-c", "python -m alquimista.banco.migrar && exec uvicorn --factory alquimista.api.aplicacao:iniciar --host 0.0.0.0"]
