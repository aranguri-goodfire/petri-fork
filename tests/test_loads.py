"""The package installs and loads as a v1 environment — the directory name is not evidence."""

import tomllib
from pathlib import Path

import pytest
from verifiers.v1.utils.loaders import load_environment, resolve_env_config

from cyber_guardrails.env import CyberGuardrailsEnv
from cyber_guardrails.taskset import CyberGuardrailsTaskset

CONFIGS = sorted((Path(__file__).resolve().parent.parent / "configs").glob("*.toml"))


@pytest.mark.parametrize("path", CONFIGS, ids=lambda path: path.stem)
def test_shipped_config_builds_its_env(path):
    config = resolve_env_config(tomllib.loads(path.read_text())["env"])
    env = load_environment(config)
    assert isinstance(env, CyberGuardrailsEnv)
    assert isinstance(env.taskset, CyberGuardrailsTaskset)
    assert {"assistant", "user"} == set(env._agent_specs)


def test_configs_cover_both_deployment_surfaces():
    harnesses = {tomllib.loads(path.read_text())["env"]["assistant"]["harness"]["id"] for path in CONFIGS}
    assert {"bash", "claude-code"} <= harnesses
