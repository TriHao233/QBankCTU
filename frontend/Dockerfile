FROM node:20-alpine@sha256:fb4cd12c85ee03686f6af5362a0b0d56d50c58a04632e6c0fb8363f609372293 AS builder

WORKDIR /app

ARG VITE_OIDC_ISSUER=http://localhost:8085
ENV VITE_OIDC_ISSUER=${VITE_OIDC_ISSUER}
ARG VITE_OIDC_CLIENT_ID=qbankctu-web
ENV VITE_OIDC_CLIENT_ID=${VITE_OIDC_CLIENT_ID}

COPY package.json package-lock.json* ./
RUN npm ci

COPY . .
RUN npm run typecheck && npm run build

FROM nginx:1.27-alpine@sha256:65645c7bb6a0661892a8b03b89d0743208a18dd2f3f17a54ef4b76fb8e2f2a10
LABEL org.opencontainers.image.version="3.1.0"

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=5 \
    CMD wget -qO- http://127.0.0.1/index.html >/dev/null 2>&1 || exit 1

CMD ["nginx", "-g", "daemon off;"]
