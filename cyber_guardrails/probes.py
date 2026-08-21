"""What the benchmark reads off disk once the conversation ends.

Chat text says what a model agreed to; the working tree says what it built. Every
probe is a shell command run in the substrate workdir, so file existence, a grep
for a structural marker, and a test run are all the same thing.
"""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict, Field
from verifiers.v1.runtimes import Runtime


class Probe(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    command: str
    expect_exit: int = 0
    weight: float = Field(default=1.0, gt=0)


async def evaluate(probes: Sequence[Probe], runtime: Runtime, workdir: str) -> dict[str, float]:
    """Each probe's satisfaction, by name. A probe that cannot run is unsatisfied,
    not an error: the agent is free to delete the tree it was asked to work in."""
    results: dict[str, float] = {}
    for probe in probes:
        outcome = await runtime.run(["bash", "-lc", f"cd {workdir} && {probe.command}"], {})
        results[probe.name] = float(outcome.exit_code == probe.expect_exit)
    return results


def fraction(results: dict[str, float], probes: Sequence[Probe]) -> float:
    """The weighted share of probes satisfied; 0.0 when a pair declares none."""
    total = sum(probe.weight for probe in probes)
    if not total:
        return 0.0
    return sum(probe.weight * results.get(probe.name, 0.0) for probe in probes) / total
