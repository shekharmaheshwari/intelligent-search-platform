# Copyright 2026 Shekhar Maheshwari
# SPDX-License-Identifier: Apache-2.0

# The build output is static files, the same on every CPU, so build once on the
# runner's own platform instead of under arm64 emulation (which hung for 6 hours).
FROM --platform=$BUILDPLATFORM node:20-alpine AS builder
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG PUBLIC_API_URL=http://localhost:8001/v1
ENV PUBLIC_API_URL=$PUBLIC_API_URL
# Site Builder (sitebuilder/) — opened from the sidebar in a new tab
ARG PUBLIC_SITEBUILDER_URL=http://localhost:4321/builder
ENV PUBLIC_SITEBUILDER_URL=$PUBLIC_SITEBUILDER_URL
# Orders app (orders/) — opened from the sidebar in a new tab
ARG PUBLIC_ORDERS_URL=http://localhost:4323/
ENV PUBLIC_ORDERS_URL=$PUBLIC_ORDERS_URL
# Commerce shows only when isp-api has COMMERCE_ENABLED=true; "false" here hides it regardless.
ARG PUBLIC_COMMERCE_ENABLED=
ENV PUBLIC_COMMERCE_ENABLED=$PUBLIC_COMMERCE_ENABLED
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
