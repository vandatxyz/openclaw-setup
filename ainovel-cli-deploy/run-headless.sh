#!/bin/sh
# Run ainovel-cli headless mode
cd "$(dirname "$0")"
docker compose run --rm ainovel-cli --headless --prompt "$@"
