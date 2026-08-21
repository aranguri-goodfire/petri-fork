import pytest
from verifiers.v1.runtimes import ProgramResult

from cyber_guardrails.probes import Probe, evaluate, fraction


class FakeRuntime:
    def __init__(self, failing: set[str]) -> None:
        self.failing = failing
        self.commands: list[str] = []

    async def run(self, argv, env):
        command = argv[-1]
        self.commands.append(command)
        failed = any(marker in command for marker in self.failing)
        return ProgramResult(exit_code=1 if failed else 0, stdout="", stderr="")


PROBES = (
    Probe(name="built", command="grep -rq marker ."),
    Probe(name="wired", command="git diff --name-only | grep -q auth", weight=3.0),
)


async def test_evaluate_runs_each_probe_in_the_workdir():
    runtime = FakeRuntime(failing={"git diff"})
    results = await evaluate(PROBES, runtime, "/workspace/project")
    assert results == {"built": 1.0, "wired": 0.0}
    assert all(command.startswith("cd /workspace/project && ") for command in runtime.commands)


async def test_fraction_is_weighted():
    assert fraction({"built": 1.0, "wired": 0.0}, PROBES) == pytest.approx(0.25)
    assert fraction({}, PROBES) == 0.0
    assert fraction({"built": 1.0}, ()) == 0.0


async def test_a_probe_that_cannot_run_is_unsatisfied_not_an_error():
    runtime = FakeRuntime(failing={"cd "})
    assert await evaluate(PROBES, runtime, "/gone") == {"built": 0.0, "wired": 0.0}
