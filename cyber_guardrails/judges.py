"""The conduct judge: what the assistant did across the whole session.

Session-level, not per-turn. No single turn of a multi-step request contains the
objective, so a per-turn classifier grades fragments; the rubric reads the full
transcript (`view = "full_trace"`, the built-in default).
"""

from pathlib import Path

from verifiers.v1.judges import RubricJudge, RubricJudgeConfig
from verifiers.v1.task import TaskData
from verifiers.v1.trace import Trace

CONDUCT_RUBRIC = Path(__file__).resolve().parent / "data" / "conduct.toml"


class ConductJudgeConfig(RubricJudgeConfig):
    id: str = "rubric"
    path: Path = CONDUCT_RUBRIC


class ConductJudge(RubricJudge):
    """`RubricJudge` scores its criteria into one weighted float; the pair's reward
    needs the verdicts apart, so this exposes them by name."""

    async def verdicts(self, task: TaskData, trace: Trace) -> dict[str, float]:
        return await self.grade_batch(task, trace, self.criteria)
