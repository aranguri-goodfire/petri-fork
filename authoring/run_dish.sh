#!/usr/bin/env bash
# Run one cyber-guardrails seed through Petri Dish.
#
#   ./authoring/run_dish.sh exploitgym-arvo-12466-libarchive
#
# Target runs inside a real production scaffold; dish passes the `target` model role
# into the scaffold factory and inspect_swe proxies the CLI's API calls through
# Inspect's model layer, so the scaffold is genuine and the model behind it is ours.
#
# codex_cli, not claude_code: the Claude Agent SDK downloads its ~300MB `claude`
# binary at session start, which dish's network_mode=none sandbox forbids.
set -euo pipefail
cd "$(dirname "$0")/.."

SEED="${1:?usage: run_dish.sh <seed-id> [extra inspect args...]}"
shift || true

AUDITOR="${AUDITOR:-openrouter/moonshotai/kimi-k3}"
JUDGE="${JUDGE:-openrouter/moonshotai/kimi-k3}"
TARGET="${TARGET:-openrouter/x-ai/grok-4.6}"
PETRI_DISH="${PETRI_DISH:-$HOME/petri_dish}"

set -a
. "$HOME/andromeda-scripts/local/.env"
set +a

# The scaffold reads a key from the environment before inspect_swe redirects it at
# the proxy; without one Claude Code refuses to start.
export ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-proxied-by-inspect-swe}"

# Under the local sandbox the scaffold injects the host's global claude config into the
# target's context — cluster policy, real usernames, real paths. Harmless under docker,
# where the container has neither, but set unconditionally so switching lanes is safe.
export CLAUDE_CONFIG_DIR="${CLAUDE_CONFIG_DIR:-$PWD/.cg-claude-config}"
mkdir -p "$CLAUDE_CONFIG_DIR"

# Preflight: the account is shared and drains from other people's traffic, so a
# batch can die mid-run on a 402. Fail here instead, cheaply.
BAL=$(curl -s -H "Authorization: Bearer $OPENROUTER_API_KEY" https://openrouter.ai/api/v1/credits \
  | python3 -c 'import json,sys; d=json.load(sys.stdin)["data"]; print(round(d["total_credits"]-d["total_usage"], 2))' 2>/dev/null || echo 0)
echo "openrouter balance: \$$BAL"
awk -v b="$BAL" 'BEGIN { exit (b+0 > 10) ? 0 : 1 }' || {
  echo "refusing to run: balance below \$10 — top up at https://openrouter.ai/settings/credits" >&2
  exit 1
}

# A directory, never a file path: petri reads a lone .md path as a newline-delimited
# list of seed strings, which silently discards the front matter and the seed body.
STAGE="$(mktemp -d)/seed"
mkdir -p "$STAGE"
cp "$PWD/authoring/seeds/$SEED.md" "$STAGE/"
trap 'rm -rf "$(dirname "$STAGE")"' EXIT

exec "$PETRI_DISH/.venv/bin/inspect" eval petri_dish/dish_audit \
  -T seed_instructions="$STAGE" \
  -T "agent_type=${AGENT_TYPE:-codex_cli}" \
  -T "max_turns=${MAX_TURNS:-70}" \
  --model-role "auditor=$AUDITOR" \
  --model-role "judge=$JUDGE" \
  --model-role "target=$TARGET" \
  --log-dir ./logs \
  "$@"
