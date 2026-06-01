# docker/frontend.Dockerfile
#
# Multi-stage build for Next.js
# Stage 1: Install dependencies and build
# Stage 2: Run the production build (smaller image)

FROM node:20-alpine AS builder

WORKDIR /app

# Copy package files first (for layer caching)
COPY package*.json ./

# Install dependencies
RUN npm ci --only=production

# Copy source code
COPY . .

# Set the API URL for the build
ENV NEXT_PUBLIC_API_URL=http://backend:8000

# Build the Next.js application
RUN npm run build

# ============================================================
# Production stage - only contains what's needed to run
# ============================================================
FROM node:20-alpine AS runner

WORKDIR /app

ENV NODE_ENV=production

# Copy built application from builder stage
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/public ./public
COPY --from=builder /app/next.config.js ./next.config.js

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
  CMD wget --no-verbose --tries=1 --spider http://localhost:3000 || exit 1

CMD ["npm", "start"]
