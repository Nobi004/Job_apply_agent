# Build stage
FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies
COPY package.json package-lock.json* ./
RUN npm ci

# Copy source
COPY . .

# Build (BACKEND_URL is baked into the routes manifest at build time,
# so it must be present here — not just at runtime).
ARG BACKEND_URL=http://web:8000
ENV BACKEND_URL=$BACKEND_URL
RUN npm run build

# Runtime stage
FROM node:20-alpine AS runtime

RUN apk add --no-cache curl

WORKDIR /app

# Copy built output
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

# Security: non-root user
RUN addgroup -S careeros && adduser -S careeros -G careeros
USER careeros

EXPOSE 3000

ENV PORT=3000
ENV NODE_ENV=production
# Docker injects HOSTNAME=<container-id>; Next.js would bind only that
# single IP. Force all interfaces so healthchecks and port maps work.
ENV HOSTNAME=0.0.0.0
ENV BACKEND_URL=http://web:8000

CMD ["node", "server.js"]