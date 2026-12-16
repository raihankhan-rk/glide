#!/bin/zsh
set -e
cd "${0:A:h}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v uv >/dev/null; then
    echo "Install uv from https://docs.astral.sh/uv/getting-started/installation/ and try again."
    exit 1
fi
if [[ -d /Applications/Ollama.app ]]; then
    open -g -a Ollama
fi
exec uv run --locked --no-dev python launch.py
