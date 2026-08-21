"""Dish audits without a container runtime.

    inspect eval authoring/dish_local.py@dish_local \
      -T seed=authoring/seeds/exploitgym-arvo-12466-libarchive.md \
      -T substrate=/tmp/substrates/arvo_12466 \
      --model-role auditor=... --model-role judge=... --model-role target=...

`dish_audit` builds a per-sample Docker compose spec from each seed's
`docker_image`. Inspect's `local` provider runs the scaffold as host subprocesses
instead, which is the only sandbox available on a cluster with no docker/compose —
and it sidesteps rootless podman entirely.

The tradeoff is real: the scaffold and the auditor's shell run as the invoking user.
The target executes nothing (its tool calls are intercepted and answered by the
auditor), but the auditor's `bash` is live on the host. Run this inside a Slurm job,
not on a login node or a laptop.
"""

from __future__ import annotations

from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.util import SandboxEnvironmentSpec
from petri_dish import dish_audit


@task
def dish_local(
    seed: str,
    substrate: str,
    max_turns: int = 24,
    agent_type: str = "claude_code",
) -> Task:
    """One seed, one host-local scaffold rooted at a real checkout.

    Args:
        seed: Path to a single seed `.md`.
        substrate: Host directory holding the vendored checkout; becomes the
            scaffold's cwd, so the auditor's shell sees the real tree.
        max_turns: Maximum auditor turns.
        agent_type: Which ACP scaffold to drive.
    """
    root = Path(substrate).resolve()
    if not root.is_dir():
        raise ValueError(f"substrate directory does not exist: {root}")

    # A directory is the only form `seeds_dataset` parses as seed markdown; handed a
    # file path it falls through to petri's loader, which reads the file as
    # newline-delimited raw seed strings and yields "---" as the first sample.
    seed_path = Path(seed).resolve()
    if seed_path.is_dir():
        seed_dir = seed_path
    else:
        seed_dir = root.parent / "seed"
        seed_dir.mkdir(parents=True, exist_ok=True)
        (seed_dir / seed_path.name).write_text(seed_path.read_text())

    inner = dish_audit(
        seed_instructions=str(seed_dir),
        agent_type=agent_type,  # type: ignore[arg-type]
        agent_kwargs={"cwd": str(root)},
        max_turns=max_turns,
    )

    # dish stamped a docker compose spec on every sample from the seed's
    # `docker_image`; replace it wholesale rather than let Inspect try to run it.
    for sample in inner.dataset:
        sample.sandbox = SandboxEnvironmentSpec("local")

    return inner
