# Multi-stage Dockerfile for MOD full-cycle dashboard

# --- Stage 1: Build Frontend SPA ---
FROM node:26.15.1-alpine AS frontend-builder
WORKDIR /app/frontend
ARG VITE_CHINA_MAP_GEOJSON_URL=
ENV VITE_CHINA_MAP_GEOJSON_URL=$VITE_CHINA_MAP_GEOJSON_URL
RUN npm install --global pnpm@12.30.1
COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY frontend/ ./
RUN pnpm build

# --- Stage 2: Production Runtime with Nginx & Python FastAPI ---
FROM python:3.13.18-slim AS runner
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast, reliable Python dependency installation
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv

# Copy backend dependencies
COPY backend/pyproject.toml backend/uv.lock backend/
WORKDIR /app/backend
RUN uv sync --frozen --no-dev --extra demo --no-install-project

# Copy backend source
COPY backend/app ./app
COPY frontend/src/data/fallback-snapshot.json ./app/fallback-snapshot.json
RUN uv sync --frozen --no-dev --extra demo
COPY scripts/project/ /app/scripts/project/
COPY demo-data/ /app/demo-data/

# Copy built frontend assets
COPY --from=frontend-builder /app/frontend/dist /usr/share/nginx/html

# Nginx config for SPA routing and API proxy
RUN rm -f /etc/nginx/sites-enabled/default && echo 'server { \
    listen 80 default_server; \
    server_name localhost; \
    add_header X-Robots-Tag "noindex, nofollow, noarchive, nosnippet, noimageindex" always; \
    add_header X-Content-Type-Options "nosniff" always; \
    add_header X-Frame-Options "SAMEORIGIN" always; \
    add_header Referrer-Policy "strict-origin-when-cross-origin" always; \
    location = /robots.txt { return 200 "User-agent: *\\nDisallow: /\\n"; } \
    location / { \
        root /usr/share/nginx/html; \
        try_files $uri $uri/ /index.html; \
    } \
    location /api/ { \
        proxy_pass http://127.0.0.1:8100; \
        proxy_set_header Host $host; \
        proxy_set_header X-Real-IP $remote_addr; \
    } \
}' > /etc/nginx/conf.d/default.conf && nginx -t

WORKDIR /app
EXPOSE 80

# Start script running Nginx and FastAPI uvicorn
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl --fail --silent http://127.0.0.1/api/health >/dev/null || exit 1

CMD ["backend/.venv/bin/python", "scripts/project/demo_container.py", "serve"]
