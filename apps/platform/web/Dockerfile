# Build the Vite app, then serve it with nginx; /api/ is proxied to this app's API ($API_UPSTREAM).
# Built from the repository root, because the app needs the shared packages/web (ADR-0021) and
# the map dataset in packages/map-data; the build fails without the dataset:
#   docker build -f apps/platform/web/Dockerfile .
FROM node:22-alpine AS build
WORKDIR /repo
COPY package.json package-lock.json ./
COPY packages/web/package.json packages/web/
COPY apps/platform/web/package.json apps/platform/web/
COPY apps/citizen/web/package.json apps/citizen/web/
RUN npm ci --workspace apps/platform/web --include-workspace-root=false
COPY packages/web packages/web
COPY packages/map-data packages/map-data
COPY apps/platform/web apps/platform/web
RUN npm run build --workspace apps/platform/web

FROM nginxinc/nginx-unprivileged:stable-alpine
COPY apps/platform/web/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /repo/apps/platform/web/dist /usr/share/nginx/html
EXPOSE 8080
