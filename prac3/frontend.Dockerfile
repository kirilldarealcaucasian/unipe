ARG NODE_BASE_IMAGE=public.ecr.aws/docker/library/node:22-bookworm-slim
ARG NODE_RUNTIME_BASE_IMAGE=gcr.io/distroless/nodejs22-debian12:nonroot

FROM ${NODE_BASE_IMAGE} AS frontend-deps
ENV NPM_CONFIG_UPDATE_NOTIFIER=false
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=cache,id=wordy-npm,target=/root/.npm,sharing=locked \
    npm ci --ignore-scripts

FROM frontend-deps AS frontend-build
ARG VITE_ENABLE_DEV_AUTH=false
ARG VITE_DEV_USER_ID=01900000-0000-7000-8000-000000000001
ARG VITE_DEV_USER_ROLE=student
ENV VITE_ENABLE_DEV_AUTH=${VITE_ENABLE_DEV_AUTH} \
    VITE_DEV_USER_ID=${VITE_DEV_USER_ID} \
    VITE_DEV_USER_ROLE=${VITE_DEV_USER_ROLE}
COPY frontend ./
RUN npx svelte-kit sync && npm run build:prod

FROM frontend-deps AS frontend-runtime-deps
RUN npm prune --omit=dev --ignore-scripts

FROM ${NODE_RUNTIME_BASE_IMAGE} AS frontend
ENV NODE_ENV=production \
    HOST=0.0.0.0 \
    PORT=3000
WORKDIR /app
COPY --from=frontend-runtime-deps /app/node_modules ./node_modules
COPY --from=frontend-build /app/build ./build
EXPOSE 3000
ENTRYPOINT ["/nodejs/bin/node", "build"]

