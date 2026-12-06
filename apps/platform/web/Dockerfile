# Build the Vite app, then serve it with nginx; /api/ is proxied to this app's API ($API_UPSTREAM).
# The build context is the repository root (compose.yaml): the map dataset lives in
# packages/map-data, outside this app's directory, and the build fails without it.
FROM node:22-alpine AS build
WORKDIR /app
COPY apps/platform/web/package.json apps/platform/web/package-lock.json ./apps/platform/web/
COPY packages/map-data ./packages/map-data
RUN cd apps/platform/web && npm ci
COPY apps/platform/web ./apps/platform/web
RUN cd apps/platform/web && npm run build

FROM nginxinc/nginx-unprivileged:stable-alpine
COPY apps/platform/web/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/apps/platform/web/dist /usr/share/nginx/html
EXPOSE 8080
