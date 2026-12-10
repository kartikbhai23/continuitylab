#!/usr/bin/env bash
# Generate dist/SHA256SUMS.txt covering the release wheel and sdist.
# Attach SHA256SUMS.txt to the GitHub release alongside the artifacts so
# downloaders can verify integrity.
set -euo pipefail
cd "$(dirname "$0")/../dist"
sha256sum continuitylab-*-py3-none-any.whl continuitylab-*.tar.gz > SHA256SUMS.txt
cat SHA256SUMS.txt