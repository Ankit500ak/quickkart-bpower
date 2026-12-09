# Production image for the QuickKart web app (red-team D-7: this file
# previously ran the Next.js DEV server). Multi-stage: pinned install
# (npm ci), production build, then a slim runner serving `next start`.
#
# NEXT_PUBLIC_API_URL is inlined into the client bundle at BUILD time,
# so it is a build ARG here: docker compose passes the host-reachable
# API origin (see docker-compose.yml); leave it empty to build the
# same-origin proxy variant used by the local tunnel demo.

FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
ARG NEXT_PUBLIC_API_URL=""
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
RUN npm run build

FROM node:22-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/package-lock.json ./package-lock.json
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/public ./public
EXPOSE 3000
CMD ["npm", "run", "start"]
