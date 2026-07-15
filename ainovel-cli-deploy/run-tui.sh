#!/bin/sh
# Run ainovel-cli in TUI mode (interactive)
cd "$(dirname "$0")"
docker compose run --rm ainovel-cli
