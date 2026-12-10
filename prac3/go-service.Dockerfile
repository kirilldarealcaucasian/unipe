ARG GO_BASE_IMAGE=registry.gitlab.com/kirilldarealcaucasian/wordy/base/go:1.27.1
ARG GO_RUNTIME_BASE_IMAGE=gcr.io/distroless/static-debian12:nonroot

# Bake selects the service; keep a valid default for standalone builds.
ARG COMPONENT=api-gateway

FROM ${GO_BASE_IMAGE} AS common-modules
WORKDIR /src
COPY backend/lib/principal/go.mod ./backend/lib/principal/
COPY backend/lib/server/go.mod ./backend/lib/server/

# Keep each service's module graph independent of unrelated manifests.
FROM common-modules AS api-gateway-modules
COPY backend/adapters/go.mod backend/adapters/go.sum ./backend/adapters/
COPY backend/lib/quotas/go.mod ./backend/lib/quotas/
COPY backend/api-gateway/go.mod ./backend/api-gateway/

FROM common-modules AS roles-managemnet-modules
COPY backend/adapters/go.mod backend/adapters/go.sum ./backend/adapters/
COPY backend/lib/authorization/go.mod backend/lib/authorization/go.sum ./backend/lib/authorization/
COPY backend/roles-managemnet/go.mod backend/roles-managemnet/go.sum ./backend/roles-managemnet/

FROM ${COMPONENT}-modules AS go-modules
ARG COMPONENT
WORKDIR /src/backend/${COMPONENT}
RUN --mount=type=cache,id=wordy-go-mod,target=/go/pkg/mod,sharing=shared \
    go mod download

# Source changes must not invalidate the dependency-download layer.
FROM go-modules AS common-source
WORKDIR /src
COPY backend/lib/principal ./backend/lib/principal
COPY backend/lib/server ./backend/lib/server

FROM common-source AS api-gateway-source
COPY backend/adapters ./backend/adapters
COPY backend/lib/quotas ./backend/lib/quotas
COPY backend/api-gateway ./backend/api-gateway

FROM common-source AS roles-managemnet-source
COPY backend/adapters ./backend/adapters
COPY backend/lib/authorization ./backend/lib/authorization
COPY backend/roles-managemnet ./backend/roles-managemnet

FROM ${COMPONENT}-source AS go-build
ARG COMPONENT
ARG TARGETOS
ARG TARGETARCH
WORKDIR /src/backend/${COMPONENT}
RUN --mount=type=cache,id=wordy-go-mod,target=/go/pkg/mod,sharing=shared \
    --mount=type=cache,id=wordy-go-build-${TARGETOS}-${TARGETARCH},target=/root/.cache/go-build,sharing=shared \
    CGO_ENABLED=0 GOOS=${TARGETOS} GOARCH=${TARGETARCH} \
    go build -trimpath -ldflags="-s -w" -o /out/app ./cmd/${COMPONENT}

FROM ${GO_RUNTIME_BASE_IMAGE} AS go-service
ARG COMPONENT
WORKDIR /app
COPY --from=go-build /out/app /app/app
ENTRYPOINT ["/app/app"]

