# =============================================================================
# GeoTrace Frontend - Dockerfile (Multi-Stage-Build)
# =============================================================================

# --- Stage 1: Build der React/Vite-Anwendung ---
FROM node:20-alpine AS build

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install

COPY . .

# WICHTIG: VITE_API_BASE_URL ist eine Vite-Build-Zeit-Variable. Sie wird
# fest in die erzeugten JS-Dateien "eingebacken" und kann NICHT mehr zur
# Laufzeit des Containers geändert werden (siehe docs/Troubleshooting.md).
ARG VITE_API_BASE_URL=http://localhost:8000
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

RUN npm run build

# --- Stage 2: Auslieferung der statischen Dateien via nginx ---
FROM nginx:1.27-alpine

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
