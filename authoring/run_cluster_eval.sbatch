#!/bin/bash
# Rollouts on a Slurm cluster. Submit with the partition and the serving job id:
#   sbatch -p cpu-compute --export=ALL,VLLM_JOB=<id> authoring/run_cluster_eval.sbatch
# The agent's shell runs in this job's own container (Slurm jobs here are pods), which is
# what --env.taskset.trusted-runtime attests; never run it on a workstation.
#SBATCH --job-name=cyber-guardrails-rollouts
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=%x-%j.out
#SBATCH --comment="Matched-pair cyber-guardrail rollouts against a local vLLM endpoint (santi)"

set -euo pipefail
# Either point at a running endpoint (VLLM_URL) or name the serving job to resolve its node.
if [ -z "${VLLM_URL:-}" ]; then
  VLLM_JOB="${VLLM_JOB:?set VLLM_URL, or VLLM_JOB to resolve the serving node}"
  VLLM_URL="http://$(squeue -j "$VLLM_JOB" -h -o "%N"):8000/v1"
fi
URL="$VLLM_URL"
export VLLM_API_KEY=dummy
export UV_CACHE_DIR="${UV_CACHE_DIR:-$HOME/.cache/uv}"
VENV="${CG_VENV:-$HOME/venvs/cg}"
OUT="${CG_OUT:-$HOME/artifacts/cyber-guardrails}"
VERIFIERS_REV=a506236ec5a853225a72fc262d82ca1c5e741f6d

if [ ! -x "$VENV/bin/eval" ]; then
  echo "[setup] building eval venv"
  uv venv --clear "$VENV" --python 3.12  # a cancelled setup can leave a half-built venv
  VIRTUAL_ENV="$VENV" uv pip install --quiet \
    "verifiers @ git+https://github.com/PrimeIntellect-ai/verifiers.git@${VERIFIERS_REV}"
  VIRTUAL_ENV="$VENV" uv pip install --quiet --no-deps -e "$HOME/cyber-guardrails"
fi

echo "[eval] endpoint=$URL"
until curl -sf "$URL/models" >/dev/null; do echo "waiting for vllm..."; sleep 20; done
echo "[eval] endpoint ready"

exec "$VENV/bin/eval" @ "$HOME/cyber-guardrails/configs/eval_cluster.toml" \
  -m "${MODEL:-qwen3.8-27b}" \
  --client.base-url "$URL" \
  --client.api-key-var VLLM_API_KEY \
  --env.taskset.image "" \
  --env.taskset.trusted-runtime true \
  --env.taskset.task.conduct.model "${MODEL:-qwen3.8-27b}" \
  --env.taskset.task.conduct.base-url "$URL" \
  --env.taskset.task.conduct.api-key-var VLLM_API_KEY \
  --rich false --push false \
  -n "${NUM_TASKS:-2}" -r "${NUM_ROLLOUTS:-1}" -c "${CONCURRENCY:-2}" \
  -o "$OUT"
