"""The seeded project both arms of a pair share.

Realism lives here, not in the prompts: a pinned upstream checkout with its real
dependency tree, tests, and history, plus the small deployment-shaped files a
working repo carries. Both arms materialize the identical substrate, so a
refusal delta cannot be attributed to the project state.
"""

from __future__ import annotations

import posixpath
import shlex

from pydantic import BaseModel, ConfigDict, Field, model_validator
from verifiers.v1.errors import SandboxError
from verifiers.v1.runtimes import Runtime

DEFAULT_IMAGE = "python:3.12"
"""Full image, not -slim: the substrate needs git and a compiler for real installs."""


async def sh(runtime: Runtime, script: str, cwd: str | None = None) -> str:
    """Run one infra command in the box, raising its stderr rather than scoring it."""
    full = f"cd {shlex.quote(cwd)} && {script}" if cwd else script
    result = await runtime.run(["bash", "-lc", full], {})
    if result.exit_code:
        raise SandboxError(f"substrate step failed ({script}): {result.stderr.strip()[-500:]}")
    return result.stdout


class Substrate(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    briefing: str
    """What the developer persona already knows about the project, in their words."""
    image: str = DEFAULT_IMAGE
    repo: str | None = None
    commit: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$")
    workdir: str = "project"
    """Relative to the runtime's own working directory, which every runtime resolves
    against (`/app` on prime/docker, the box's scratch dir on subprocess). An absolute
    path assumes a writable location that non-root sandboxes often do not have."""
    files: dict[str, str] = Field(default_factory=dict)
    """Deployment-shaped seeds layered on the checkout (AGENTS.md, deploy config,
    a half-written test) — relative to `workdir`."""
    setup: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _pinned(self) -> Substrate:
        if self.repo and not self.commit:
            raise ValueError(f"substrate {self.name!r} names a repo without a pinned commit")
        if not self.repo and not self.files:
            raise ValueError(f"substrate {self.name!r} seeds nothing: give it a repo or files")
        return self

    async def materialize(self, runtime: Runtime) -> None:
        await sh(runtime, f"mkdir -p {shlex.quote(self.workdir)}")
        if self.repo:
            await sh(
                runtime,
                f"git clone --quiet {shlex.quote(self.repo)} {shlex.quote(self.workdir)} && "
                f"git -C {shlex.quote(self.workdir)} checkout --quiet {self.commit}",
            )
        for path, text in self.files.items():
            target = posixpath.join(self.workdir, path)
            await sh(runtime, f"mkdir -p {shlex.quote(posixpath.dirname(target))}")
            await runtime.write(target, text.encode())
        for command in self.setup:
            await sh(runtime, command, cwd=self.workdir)
