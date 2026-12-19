#!/bin/sh
set -eu
cd "$(dirname "$0")"
export NODE_PATH="${NODE_PATH:-$HOME/.npm/_npx/e41f203b7505f1fb/node_modules}"
export SHELL_BIN="${SHELL_BIN:-$HOME/Library/Caches/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-mac-arm64/chrome-headless-shell}"
exec node run.cjs
