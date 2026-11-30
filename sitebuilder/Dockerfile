# Copyright 2026 Shekhar Maheshwari & Vipin Mishra
# SPDX-License-Identifier: Apache-2.0

# Site Builder — Astro SSR (Node). Published pages are rendered on the server,
# so this runs a Node server rather than serving static files like isp-ui.
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Browser-facing URLs are baked in at build time.
ARG PUBLIC_ISP_API_URL=http://localhost:8001
ARG PUBLIC_ISP_UI_URL=http://localhost:3001
ENV PUBLIC_ISP_API_URL=$PUBLIC_ISP_API_URL PUBLIC_ISP_UI_URL=$PUBLIC_ISP_UI_URL
RUN npm run build

FROM node:20-alpine
WORKDIR /app
ENV NODE_ENV=production HOST=0.0.0.0 PORT=4321
COPY --from=build /app/dist ./dist
COPY --from=build /app/node_modules ./node_modules
COPY package.json ./
EXPOSE 4321
CMD ["node", "dist/server/entry.mjs"]
