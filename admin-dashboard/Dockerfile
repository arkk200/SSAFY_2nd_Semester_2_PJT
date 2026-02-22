# syntax=docker/dockerfile:1.7

FROM node:20-alpine AS base

ENV PNPM_HOME=/pnpm
ENV PATH=${PNPM_HOME}:${PATH}

WORKDIR /app

RUN corepack enable

COPY admin-dashboard/package.json admin-dashboard/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile


FROM base AS dev

ENV NODE_ENV=development

COPY admin-dashboard/ ./

EXPOSE 5173
CMD ["pnpm", "dev", "--host", "0.0.0.0", "--port", "5173"]


FROM base AS build

ENV NODE_ENV=production

COPY admin-dashboard/ ./

RUN pnpm build


FROM nginx:1.27-alpine AS prod

COPY admin-dashboard/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
