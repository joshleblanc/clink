# Building Container Images

This document describes the pattern for building container images in the Forgejo CI environment using Kaniko.

## Overview

The CI environment does not have Docker daemon access. Instead, we use [Kaniko](https://github.com/GoogleContainerTools/kaniko) to build container images. Kaniko builds images inside a container without requiring privileged access or a Docker daemon.

## CI Workflow Pattern

### Basic Structure

```yaml
name: Build Container Images

on:
  push:
    branches:
      - main
      - master

env:
  REGISTRY: registry.home.holdmyran.ch
  CACHE_REPO: registry.home.holdmyran.ch/cache/my-project

jobs:
  build-image:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Build and push image
        uses: docker://gcr.io/kaniko-project/executor:latest
        with:
          args: >-
            --dockerfile=path/to/Dockerfile
            --context=.
            --destination=${{ env.REGISTRY }}/namespace/image:latest
            --destination=${{ env.REGISTRY }}/namespace/image:${{ github.sha }}
            --cache=true
            --cache-repo=${{ env.CACHE_REPO }}/image
            --snapshot-mode=redo
            --use-new-run
```

### Key Points

1. **Use `docker://` action**: The `uses: docker://gcr.io/kaniko-project/executor:latest` syntax runs Kaniko as a Docker action, which is supported by the Forgejo runner.

2. **Arguments via `with.args`**: Pass Kaniko arguments as a multi-line string using `>-` for readability.

3. **Caching**: Enable layer caching with `--cache=true` and `--cache-repo` to speed up subsequent builds.

4. **Tags**: Tag images with both `:latest` (or semantic version) and `:${{ github.sha }}` for traceability.

## Building Dependent Images

When building images that depend on each other (e.g., base image + specialized variants):

```yaml
jobs:
  build-base:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Build base image
        uses: docker://gcr.io/kaniko-project/executor:latest
        with:
          args: >-
            --dockerfile=containers/base.Dockerfile
            --context=.
            --destination=${{ env.REGISTRY }}/tools/myapp:latest
            --destination=${{ env.REGISTRY }}/tools/myapp:${{ github.sha }}
            --cache=true
            --cache-repo=${{ env.CACHE_REPO }}/base
            --snapshot-mode=redo
            --use-new-run

  build-variant:
    runs-on: ubuntu-latest
    needs: [build-base]  # Wait for base image
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Build variant image
        uses: docker://gcr.io/kaniko-project/executor:latest
        with:
          args: >-
            --dockerfile=containers/variant.Dockerfile
            --context=.
            --destination=${{ env.REGISTRY }}/tools/myapp:variant
            --destination=${{ env.REGISTRY }}/tools/myapp:variant-${{ github.sha }}
            --cache=true
            --cache-repo=${{ env.CACHE_REPO }}/variant
            --snapshot-mode=redo
            --use-new-run
            --build-arg=BASE_IMAGE=${{ env.REGISTRY }}/tools/myapp:${{ github.sha }}
```

### Dockerfile for Variants

Use `ARG` to make the base image configurable:

```dockerfile
ARG BASE_IMAGE=registry.home.holdmyran.ch/tools/myapp:latest
FROM ${BASE_IMAGE}

# Add variant-specific layers
USER root
RUN apt-get update && apt-get install -y some-package
USER appuser
```

## Kaniko Flags Reference

| Flag | Description |
|------|-------------|
| `--dockerfile` | Path to the Dockerfile |
| `--context` | Build context directory (usually `.`) |
| `--destination` | Image destination (can be specified multiple times) |
| `--cache` | Enable layer caching |
| `--cache-repo` | Repository to store cached layers |
| `--snapshot-mode=redo` | More reliable snapshot mode |
| `--use-new-run` | Use improved RUN command handling |
| `--build-arg` | Pass build arguments to Dockerfile |
| `--insecure` | Allow insecure registries (if needed) |
| `--skip-tls-verify` | Skip TLS verification (if needed) |

## Registry Configuration

The registry at `registry.home.holdmyran.ch` does not require authentication for push operations. If your registry requires authentication, create a Docker config secret:

```yaml
- name: Setup registry credentials
  run: |
    mkdir -p /kaniko/.docker
    echo '{"auths":{"registry.example.com":{"username":"${{ secrets.REGISTRY_USER }}","password":"${{ secrets.REGISTRY_PASS }}"}}}' > /kaniko/.docker/config.json
```

## Troubleshooting

### "node: not found" error

The Kaniko container doesn't have Node.js. Don't use `actions/checkout` inside a `container:` block with Kaniko. Instead, use `uses: docker://` pattern shown above.

### Build fails with missing tools

Kaniko images are minimal. If your Dockerfile needs tools during build (like `curl`, `tar`), make sure they're installed in the image you're building FROM.

### Cache not working

Ensure the cache repository path is correct and the registry allows pushing to it. The cache repo should be different from the final image destination.

## Example: Creating a New Tool Container

1. Create a Dockerfile in `containers/`:

```dockerfile
FROM node:20-bookworm

RUN apt-get update && apt-get install -y \
    git python3 python3-pip \
    && rm -rf /var/lib/apt/lists/*

# Install your tool
RUN npm install -g my-tool

WORKDIR /workspace
CMD ["/bin/bash"]
```

2. Add a build job to `.forgejo/workflows/ci.yaml`:

```yaml
build-mytool:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4
    - uses: docker://gcr.io/kaniko-project/executor:latest
      with:
        args: >-
          --dockerfile=containers/mytool.Dockerfile
          --context=.
          --destination=${{ env.REGISTRY }}/tools/mytool:latest
          --cache=true
          --cache-repo=${{ env.CACHE_REPO }}/mytool
          --snapshot-mode=redo
          --use-new-run
```

3. Push and watch the CI build your container.
