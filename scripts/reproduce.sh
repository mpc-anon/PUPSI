#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p results
base='registry-1.docker.io/library/python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c'
docker build --build-arg "PYTHON_IMAGE=$base" -t pupsi:reference .
docker run --rm --entrypoint python pupsi:reference -m unittest discover -s tests -v
docker run --rm -v "$(pwd)/results:/app/results" pupsi:reference --scenario all --output "results/check-$(date +%Y%m%d-%H%M%S)"
