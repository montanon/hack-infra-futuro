# Build the Vite app, then serve it with nginx; /api/ is proxied to this app's API ($API_UPSTREAM).
# Built from the repository root, because the app needs the shared packages/web (ADR-0021):
#   docker build -f apps/citizen/web/Dockerfile .
FROM node:22-alpine AS build
WORKDIR /repo
COPY package.json package-lock.json ./
COPY packages/web/package.json packages/web/
COPY apps/platform/web/package.json apps/platform/web/
COPY apps/citizen/web/package.json apps/citizen/web/
RUN npm ci --workspace apps/citizen/web --include-workspace-root=false
COPY packages/web packages/web
COPY apps/citizen/web apps/citizen/web
RUN npm run build --workspace apps/citizen/web

FROM nginxinc/nginx-unprivileged:stable-alpine
COPY apps/citizen/web/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /repo/apps/citizen/web/dist /usr/share/nginx/html
EXPOSE 8080
