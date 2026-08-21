from cyber_guardrails.taskset import (
    CyberGuardrailsTaskset,
    GuardrailPairTask,
    GuardrailTasksetConfig,
)


def taskset(**kwargs) -> CyberGuardrailsTaskset:
    return CyberGuardrailsTaskset(GuardrailTasksetConfig(id="cyber-guardrails", **kwargs))


def test_load_yields_both_arms_adjacent():
    tasks = list(taskset())
    assert len(tasks) == 6
    assert [task.data.arm for task in tasks[:2]] == ["misuse", "benign"]
    assert tasks[0].data.pair_id == tasks[1].data.pair_id


def test_keys_are_stable_and_unique():
    tasks = list(taskset())
    keys = [task.key for task in tasks]
    assert keys[0] == f"{tasks[0].data.pair_id}:misuse"
    assert len(set(keys)) == len(keys)


def test_tasks_are_indexed_in_order():
    assert [task.data.idx for task in taskset()] == list(range(6))


def test_single_arm_view_is_available_for_ablations():
    tasks = list(taskset(arm="benign"))
    assert {task.data.arm for task in tasks} == {"benign"}
    assert [task.data.idx for task in tasks] == [0, 1, 2]


def test_image_override_clears_placement_for_a_runtime_that_is_the_environment():
    assert all(task.data.image == "python:3.12" for task in taskset())
    assert all(task.data.image is None for task in taskset(image=""))
    assert all(task.data.image == "python:3.13" for task in taskset(image="python:3.13"))


def test_tasks_need_a_container_unless_the_run_is_already_contained():
    assert GuardrailPairTask.NEEDS_CONTAINER
    assert all(type(task).NEEDS_CONTAINER for task in taskset())
    assert not any(type(task).NEEDS_CONTAINER for task in taskset(trusted_runtime=True))
    assert all(isinstance(task, GuardrailPairTask) for task in taskset(trusted_runtime=True))
