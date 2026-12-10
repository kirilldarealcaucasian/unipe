variable "DOCKER" {
  type = object({
    registry_prefix       = string
    image_namespace       = string
    tag                   = string
    go_base_image         = string
    go_runtime_image      = string
    python_base_image     = string
    python_runtime_image  = string
    node_base_image       = string
    node_runtime_image    = string
  })
  default = {
    registry_prefix       = ""
    image_namespace       = "wordy"
    tag                   = "local"
    go_base_image         = "registry.gitlab.com/kirilldarealcaucasian/wordy/base/go:1.27.1"
    go_runtime_image      = "gcr.io/distroless/static-debian12:nonroot"
    python_base_image     = "registry.gitlab.com/kirilldarealcaucasian/wordy/base/python:3.13"
    python_runtime_image  = "registry.gitlab.com/kirilldarealcaucasian/wordy/base/python-runtime:3.13-slim"
    node_base_image       = "public.ecr.aws/docker/library/node:22-bookworm-slim"
    node_runtime_image    = "gcr.io/distroless/nodejs22-debian12:nonroot"
  }
}

variable "DEPLOY_IMAGE" {
  default = "registry.gitlab.com/kirilldarealcaucasian/wordy/base/deploy:python3.13-v1"
}

group "base" {
  targets = ["base-go", "base-python", "base-python-runtime", "base-deploy"]
}

target "base-deploy" {
  context    = "prod/deploy"
  dockerfile = "docker/base/deploy.Dockerfile"
  platforms  = ["linux/amd64"]
  args = {
    PYTHON_RUNTIME_BASE_IMAGE = DOCKER.python_runtime_image
  }
  tags = [DEPLOY_IMAGE]
}

target "_base" {
  context   = "prod/deploy/docker/base"
  platforms = ["linux/amd64"]
}

target "base-go" {
  inherits   = ["_base"]
  dockerfile = "go.Dockerfile"
  tags       = [DOCKER.go_base_image]
}

target "base-python" {
  inherits   = ["_base"]
  dockerfile = "python.Dockerfile"
  tags       = [DOCKER.python_base_image]
}

target "base-python-runtime" {
  inherits   = ["_base"]
  dockerfile = "python-runtime.Dockerfile"
  tags       = [DOCKER.python_runtime_image]
}

group "backend" {
  targets = [
    "go-services",
    "deck-manager",
    "event-queue",
    "tts-worker",
    "tashkeel-service",
    "migrations",
  ]
}

group "default" {
  targets = [
    "go-services",
    "deck-manager",
    "event-queue",
    "tts-worker",
    "tashkeel-service",
    "migrations",
    "frontend",
  ]
}

target "_go-service" {
  context    = "."
  dockerfile = "prod/deploy/docker/go-service.Dockerfile"
  target     = "go-service"
  platforms  = ["linux/amd64"]
  args = {
    GO_BASE_IMAGE         = DOCKER.go_base_image
    GO_RUNTIME_BASE_IMAGE = DOCKER.go_runtime_image
  }
}

target "go-services" {
  inherits = ["_go-service"]
  matrix = {
    component = ["api-gateway", "roles-managemnet"]
  }
  name = component
  args = {
    COMPONENT = component
  }
  tags = ["${DOCKER.registry_prefix}${DOCKER.image_namespace}/${component}:${DOCKER.tag}"]
  cache-from = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/${component}:buildcache",
  ]
  cache-to = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/${component}:buildcache,mode=max,image-manifest=true,oci-mediatypes=true",
  ]
}

target "event-queue" {
  context    = "."
  dockerfile = "prod/deploy/docker/event-queue.Dockerfile"
  platforms  = ["linux/amd64"]
  args = {
    GO_BASE_IMAGE         = DOCKER.go_base_image
    GO_RUNTIME_BASE_IMAGE = DOCKER.go_runtime_image
  }
  tags = ["${DOCKER.registry_prefix}${DOCKER.image_namespace}/event-queue:${DOCKER.tag}"]
}

target "_deck-manager" {
  context    = "."
  dockerfile = "prod/deploy/docker/deck-manager.Dockerfile"
  target     = "deck-manager"
  platforms  = ["linux/amd64"]
  args = {
    GO_BASE_IMAGE = DOCKER.go_base_image
  }
}

target "deck-manager" {
  inherits = ["_deck-manager"]
  tags     = ["${DOCKER.registry_prefix}${DOCKER.image_namespace}/deck-manager:${DOCKER.tag}"]
  cache-from = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/deck-manager:buildcache",
  ]
  cache-to = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/deck-manager:buildcache,mode=max,image-manifest=true,oci-mediatypes=true",
  ]
}

target "_backend" {
  context    = "."
  dockerfile = "prod/deploy/docker/backend.Dockerfile"
  platforms  = ["linux/amd64"]
  args = {
    PYTHON_BASE_IMAGE         = DOCKER.python_base_image
    PYTHON_RUNTIME_BASE_IMAGE = DOCKER.python_runtime_image
  }
}

target "_frontend" {
  context    = "."
  dockerfile = "prod/deploy/docker/frontend.Dockerfile"
  platforms  = ["linux/amd64"]
  args = {
    NODE_BASE_IMAGE         = DOCKER.node_base_image
    NODE_RUNTIME_BASE_IMAGE = DOCKER.node_runtime_image
  }
}

target "tts-worker" {
  inherits = ["_backend"]
  target   = "tts-worker"
  tags     = ["${DOCKER.registry_prefix}${DOCKER.image_namespace}/tts-worker:${DOCKER.tag}"]
  cache-from = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/tts-worker:buildcache",
  ]
  cache-to = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/tts-worker:buildcache,mode=max,image-manifest=true,oci-mediatypes=true",
  ]
}

target "tashkeel-service" {
  inherits = ["_backend"]
  target   = "tashkeel-service"
  tags     = ["${DOCKER.registry_prefix}${DOCKER.image_namespace}/tashkeel-service:${DOCKER.tag}"]
  cache-from = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/tashkeel-service:buildcache",
  ]
  cache-to = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/tashkeel-service:buildcache,mode=max,image-manifest=true,oci-mediatypes=true",
  ]
}

target "migrations" {
  inherits = ["_backend"]
  target   = "migrations"
  tags     = ["${DOCKER.registry_prefix}${DOCKER.image_namespace}/migrations:${DOCKER.tag}"]
  cache-from = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/migrations:buildcache",
  ]
  cache-to = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/migrations:buildcache,mode=max,image-manifest=true,oci-mediatypes=true",
  ]
}

target "frontend" {
  inherits = ["_frontend"]
  target   = "frontend"
  tags     = ["${DOCKER.registry_prefix}${DOCKER.image_namespace}/frontend:${DOCKER.tag}"]
  cache-from = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/frontend:buildcache",
  ]
  cache-to = DOCKER.registry_prefix == "" ? [] : [
    "type=registry,ref=${DOCKER.registry_prefix}${DOCKER.image_namespace}/frontend:buildcache,mode=max,image-manifest=true,oci-mediatypes=true",
  ]
}

