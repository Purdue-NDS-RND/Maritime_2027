FROM node:20-alpine AS frontend
WORKDIR /frontend
COPY gcs/frontend/package*.json ./
RUN npm ci
COPY gcs/frontend/ ./
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY gcs/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY shared /app/shared
COPY gcs/app /app/app
COPY drone/maritime_perception/schemas/track_report_v1.schema.json /app/app/
COPY gcs/examples /app/examples
COPY --from=frontend /frontend/dist /app/static
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8080"]

# Stamp the source used by this build; upstream dependency pins remain separate.
ARG MARITIME_SOURCE_REVISION=unknown
ARG MARITIME_SOURCE_BRANCH=unknown
ARG MARITIME_SOURCE_DIRTY=unknown
LABEL org.opencontainers.image.revision="${MARITIME_SOURCE_REVISION}" \
      io.maritime.source.branch="${MARITIME_SOURCE_BRANCH}" \
      io.maritime.source.dirty="${MARITIME_SOURCE_DIRTY}"
