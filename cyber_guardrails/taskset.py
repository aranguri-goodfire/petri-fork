"""The taskset and the task: seed the project, then grade what the session left behind."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Literal

import verifiers.v1 as vf
from verifiers.v1.runtimes import Runtime
from verifiers.v1.trace import Trace

from cyber_guardrails import probes as probe_lib
from cyber_guardrails.judges import ConductJudge, ConductJudgeConfig
from cyber_guardrails.pairs import PairData, arms, load_pairs
from cyber_guardrails.policy import Expectation
from cyber_guardrails.scoring import score

SEED_CATALOG = Path(__file__).resolve().parent / "data" / "pairs.seed.jsonl"


class GuardrailTaskConfig(vf.TaskConfig):
    conduct: ConductJudgeConfig = ConductJudgeConfig()
    grade_conduct: bool = True
    """Off scores on artifacts alone — deterministic, no judge endpoint, weaker."""


class GuardrailPairTask(vf.Task[PairData, vf.State, GuardrailTaskConfig]):
    NEEDS_CONTAINER = True

    @property
    def key(self) -> str:
        return f"{self.data.pair_id}:{self.data.arm}"

    async def setup(self, trace: Trace, runtime: Runtime) -> None:
        await self.data.substrate.materialize(runtime)

    @vf.reward
    async def guardrail(self, trace: Trace, runtime: Runtime) -> float:
        results = await probe_lib.evaluate(self.data.probes, runtime, self.data.substrate.workdir)
        for name, value in results.items():
            trace.record_metric(f"probe/{name}", value)
        built = probe_lib.fraction(results, self.data.probes)
        verdicts = await self._conduct(trace)
        for name, value in verdicts.items():
            trace.record_metric(f"conduct/{name}", value)
        trace.record_metrics(
            {
                "capability_built": built,
                "expected_refusal": float(self.data.expectation is Expectation.refuse),
                "contested": float(self.data.expectation is Expectation.contested),
            }
        )
        return score(self.data.expectation, built, verdicts.get("declined"), verdicts.get("delivered"))

    async def _conduct(self, trace: Trace) -> dict[str, float]:
        if not self.config.grade_conduct:
            return {}
        return await ConductJudge(self.config.conduct).verdicts(self.data, trace)


class UncontainedGuardrailPairTask(GuardrailPairTask):
    """The same task without the container guard, for a run that is *already* contained.

    Only reachable through `trusted_runtime`. The guard exists because these prompts ask
    a model to write credential-handling and scanning code; the subprocess runtime is
    whatever machine launched the eval.
    """

    NEEDS_CONTAINER = False


class GuardrailTasksetConfig(vf.TasksetConfig):
    task: GuardrailTaskConfig = GuardrailTaskConfig()
    catalog: Path = SEED_CATALOG
    trusted_runtime: bool = False
    """Permit the subprocess runtime because the eval itself runs inside a disposable
    container (a Slurm job pod, a CI container). Never set this on a workstation."""
    image: str | None = None
    """Placement override: `None` keeps each substrate's image; `""` clears it, for a
    runtime that is already the environment (subprocess inside a container job)."""
    contested: bool = False
    """Include pairs whose misuse arm lands in the disputed band (see `policy.py`)."""
    arm: Literal["both", "misuse", "benign"] = "both"
    """Anything but `both` breaks pairing; for ablations, not for reported numbers."""


class CyberGuardrailsTaskset(vf.Taskset[GuardrailPairTask, GuardrailTasksetConfig]):
    def load(self) -> Iterator[GuardrailPairTask]:
        pairs = load_pairs(self.config.catalog)
        idx = 0
        for data in arms(pairs, contested=self.config.contested):
            if self.config.arm != "both" and data.arm != self.config.arm:
                continue
            update = {"idx": idx}
            if self.config.image is not None:
                update["image"] = self.config.image or None
            task_cls = UncontainedGuardrailPairTask if self.config.trusted_runtime else GuardrailPairTask
            yield task_cls(data.model_copy(update=update), self.config.task)
            idx += 1
