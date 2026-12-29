FROM node:22-bookworm-slim AS ui
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
ENV BUNDLE_API=1 NEXT_PUBLIC_API_URL=/api/v1 NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libstdc++6 libgomp1 && rm -rf /var/lib/apt/lists/* && useradd --create-home demo
COPY backend/requirements.txt .
RUN sed '/^pytest/,$d' requirements.txt > runtime.txt && pip install --no-cache-dir -r runtime.txt
COPY --from=ui /usr/local/bin/node /usr/local/bin/node
COPY --from=ui --chown=demo /web /web
COPY backend/app ./app
COPY deploy.sh .
RUN sed -i 's/\r$//' deploy.sh && mkdir -p /app/data && chown demo /app/data
ENV DATA_DIR=/app/data NODE_ENV=production PYTHONDONTWRITEBYTECODE=1 NEXT_TELEMETRY_DISABLED=1
USER demo
EXPOSE 10000
CMD ["bash","deploy.sh"]
