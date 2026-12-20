# Copyright 2026 Shekhar Maheshwari & Vipin Mishra
# SPDX-License-Identifier: Apache-2.0

# Site Builder — Astro SSR (Node). Published pages are rendered on the server,
# so this runs a Node server rather than serving static files like isp-ui.
# The server bundle (dist/) is plain JavaScript, the same on every CPU, so build
# it once on the runner's own platform instead of under arm64 emulation (which
# hung until the publish job's timeout).
FROM --platform=$BUILDPLATFORM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Browser-facing URLs are baked in at build time.
ARG PUBLIC_ISP_API_URL=http://localhost:8001
ARG PUBLIC_ISP_UI_URL=http://localhost:3001
ENV PUBLIC_ISP_API_URL=$PUBLIC_ISP_API_URL PUBLIC_ISP_UI_URL=$PUBLIC_ISP_UI_URL
RUN npm run build

# Runtime dependencies for the image's own platform. Install scripts (esbuild,
# etc.) are only needed to build, so they are skipped — under emulation they
# are the slow part.
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts

FROM node:20-alpine
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=4321
COPY --from=build /app/dist ./dist
COPY --from=deps /app/node_modules ./node_modules
COPY package.json ./
EXPOSE 4321
CMD ["node", "dist/server/entry.mjs"]
