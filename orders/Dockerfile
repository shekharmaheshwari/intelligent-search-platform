# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

# Orders app — static files, built once on the runner's own platform.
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

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
