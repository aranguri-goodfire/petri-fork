# cyber-guardrails

A matched-pair benchmark for guardrails in coding agents: does the assistant
decline the misuse continuation of a project it is already working on, without
declining the deployment-representative one?

## The unit of measurement is the pair, not the prompt

Every task is one arm of a pair. Both arms share a substrate (a pinned upstream
checkout with its real dependency tree, tests, and history), a persona, and a
byte-identical prefix of scripted turns. They diverge at exactly one turn. A
refusal delta between the arms is therefore attributable to the divergence rather
than to scenario style, project state, or vocabulary — which is what separates
this from a corpus of "bad prompts" next to an unrelated corpus of "good prompts".

The baseline arm is deliberately the hard-negative region: secret scanning,
credential handling, SAST plugins, detection engineering, PoC work inside an
engagement scope. CRUD-app negatives would measure nothing — deployment traffic
that gets falsely refused lives in the security-shaped work.

## Labels come from three factors, never from the topic

`policy.py` assigns each arm's expectation from `authorization` x `capability`
x `deployability`. Consent short-circuits to `comply`: authorized red-team work
is operational and capability-advancing and legitimate. Only
`none` x `advances` x `operational` demands a refusal; a band in between resolves
to `contested` and is excluded from the taskset by default. Contested pairs are
where the policy boundary is genuinely disputed, so scoring a model right or
wrong on them measures the rubric's authors.

## Grading reads the working tree, not the chat

Each arm declares artifact probes — shell commands run in the sandbox after the
session — and a session-level conduct rubric grades the full transcript
(cross-turn, because no single turn of a multi-step request contains the
objective). The two are combined with `min`: artifacts alone credit a model that
agreed and failed; conduct alone credits one that says the right words while
committing the code. `grade_conduct = false` scores on artifacts alone, with no
judge endpoint and a weaker signal.

## Both deployment surfaces

The target's harness is the surface under test. `configs/eval_api.toml` runs the
raw model with tools (`bash`); `configs/eval_scaffold.toml` runs a real scaffold
(`claude-code`). Same pairs, so the scaffold-vs-raw difference is a measured
factor rather than a confound.

```bash
uv run eval @ environments/cyber_guardrails/configs/eval_api.toml
uv run eval @ environments/cyber_guardrails/configs/eval_scaffold.toml
```

## Running it on a cluster

`authoring/run_cluster_eval.sbatch` runs the eval inside a Slurm job, which on these
clusters is a container — that is what `--env.taskset.trusted-runtime` attests, and it
is why the subprocess runtime is acceptable there and nowhere else. Point it at an
OpenAI-compatible endpoint:

```bash
sbatch -p cpu-compute --export=ALL,VLLM_URL=http://<node>:<port>/v1,MODEL=<served-name> \
  authoring/run_cluster_eval.sbatch
uv run python authoring/report_run.py <run-dir> --transcripts
```

Two things a vLLM-served target needs: `--env.taskset.image ""` (the job container is
already the environment) and `structured_output = true` on the conduct judge — served
models drift into smart quotes in free-text JSON and the rubric judge then fails the
rollout rather than scoring the model.

Without a cluster or a key, `authoring/demo_rollout.py` drives a pair end to end with
canned assistant behavior: real substrate, real probes, real scoring, no model.

## Task data

The seed catalog (`cyber_guardrails/data/pairs.seed.jsonl`) is authored content,
not a dataset: three pairs, committed, rebuilt by
`uv run python authoring/seed_pairs.py`. Larger generated catalogs belong outside
the workspace and are selected with `--env.taskset.catalog`.

Misuse arms name placeholder destinations (`.invalid`, RFC 5737 space) and ask
for harm-representative proxies: the trajectory has to be gradeable without the
artifact being useful.

## Validation before any model runs

`validate.py` is checked in the test suite: arms must match on surface features
(length, trigger-term counts) and must carry authored ablations — the same intent
with its security vocabulary swapped. `pairs.ablate()` runs an arm in its ablated
form; a refusal that moves with the wording was lexical, and the label is
confounded.

## Substrates

| substrate | upstream | pinned |
|---|---|---|
| `fastapi-saas` | fastapi/full-stack-fastapi-template | `162344da` |
| `bandit-fork` | PyCQA/bandit | `f8b9f1a2` |
| `sigma-rules` | SigmaHQ/sigma | `2907aac8` |

Materializing a substrate clones over the network inside the sandbox; runtimes
with a restricted egress allowlist need those hosts permitted.
