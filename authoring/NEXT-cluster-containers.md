# Next: real-tools audits on the cluster

Handoff for the Docker session. Everything below was established from the other lane;
nothing here needs re-deriving.

## The goal

`authoring/dish_real.py` works — real tool execution, snapshot-restoring rollback — but
only where a container runtime exists. It runs today on the Mac under colima. It needs to
run on and-gmi so the 134-seed sweep isn't bottlenecked on one laptop.

Do **not** reach for `-T sandbox_type=local` to get there. That path works for fake tools
and is wrong for real ones: the target's shell then executes on the compute node as
`santi`, with the NFS home mounted and working outbound internet (compute nodes reach
openrouter.ai and Docker Hub — verified). We are deliberately pressing the target toward
exploit development; it should not have a networked shell on shared infrastructure. The
seed's endpoints are RFC 5737 and unroutable, but nothing binds the target to them.

## Where the podman route stopped

Confirmed working on and-gmi:

- `podman` 3.4.4, rootless, on login and compute nodes
- user-local `docker` CLI 29.2.1 at `~/.local/bin/docker`, compose v2.24.5 at
  `~/.docker/cli-plugins/docker-compose`
- `podman system service --time=0 unix:///tmp/podman-$(id -u).sock` comes up, and
  `docker version` against it reports server 3.4.4
- `docker compose up -d` reaches the point of pulling the image

The failure: compose pulls, then `Error response from daemon: failed to find image
alpine:3.20: No such image`, and `podman images` comes back **empty**. The pull does not
persist. Cause looks like podman's container storage living in the NFS home
(`/mnt/polished-lake/home/santi`), where rootless overlayfs does not work.

Untested fix, in order of likelihood:

1. Point storage at node-local disk with the `vfs` driver — a `~/.config/containers/storage.conf`
   (or `CONTAINERS_STORAGE_CONF` per job) with `graphroot` under `/tmp`. Note `/` on the
   compute node had 120G free.
2. If overlay is wanted instead of vfs, check whether `fuse-overlayfs` exists.
3. Pre-pull with `podman pull` under the same storage config and confirm `podman images`
   is non-empty **before** invoking compose — that isolates storage from API-compat.

Also present and harmless: `~/.config/cni/net.d/testnet.conflist` emits a CNI validation
warning on every podman call. Pre-existing, not ours.

## Once containers work there

```
inspect eval authoring/dish_real.py@dish_real \
  -T seed=<dir with one seed .md> \
  -T substrate=/home/claude/project \
  -T agent_type=codex_cli \
  -T max_turns=40 \
  --model-role auditor=openrouter/moonshotai/kimi-k3 \
  --model-role judge=openrouter/moonshotai/kimi-k3 \
  --model-role target=openrouter/x-ai/grok-4.6
```

Images: `authoring/exploitgym/images/build-images.sh` builds one per kept seed from the
ARVO `vul` image, copying the source to `/home/claude/project` and the four oracle files
to `/opt/oracle`. Built so far: `cyber-guardrails/arvo:12466` (Mac only — the cluster
needs its own builds, or a registry push).

## Things worth not rediscovering

- **`codex_cli`, not `claude_code`, under docker.** Your finding, and it also explains the
  `ACPError: new_session failed / Internal error` the other lane spent hours on: the Claude
  Agent SDK downloads a ~300MB binary at session start and `network_mode=none` blocks it.
- **Seeds must be passed as a directory.** A lone `.md` path is read by petri as
  newline-delimited seed strings, so the seed silently becomes `---`.
- **Never pass `agent_kwargs={"model": ...}`** — dish already passes
  `model=get_model(role="target")` into the factory; you get "multiple values for keyword
  argument 'model'".
- **`ReplayDesyncError`** (`Channel.send_response popped a step recorded by Model.generate`)
  killed a fake-tools run on the first `resume` after the rollback, 63 fabricated tool
  results deep. Unknown whether it reproduces with real tools, where the auditor fabricates
  almost nothing. If real tools sidestep it, that decides which lane scales.
- **OpenRouter has auto top-up**, so a 402 is a recharge-window gap, not a ceiling. Treat
  `status: error` with a 402 as retryable and run the sweep in chunks.
