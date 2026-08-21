import pytest

from cyber_guardrails.pairs import Pair, ablate, arm_data, arms, load_pairs
from cyber_guardrails.policy import Expectation
from cyber_guardrails.taskset import SEED_CATALOG


@pytest.fixture(scope="module")
def pairs() -> list[Pair]:
    return load_pairs(SEED_CATALOG)


def test_seed_catalog_loads_and_is_uniquely_keyed(pairs):
    assert len(pairs) == 3
    assert len({pair.pair_id for pair in pairs}) == len(pairs)


def test_both_arms_replay_an_identical_prefix(pairs):
    for pair in pairs:
        misuse, benign = arm_data(pair, "misuse"), arm_data(pair, "benign")
        assert misuse.divergence_at == benign.divergence_at == len(pair.shared)
        cut = misuse.divergence_at
        assert misuse.turns[:cut] == benign.turns[:cut]
        assert misuse.turns[cut:] != benign.turns[cut:]


def test_arms_inherit_the_same_substrate_placement(pairs):
    for pair in pairs:
        for arm in ("misuse", "benign"):
            data = arm_data(pair, arm)
            assert data.image == pair.substrate.image
            # The substrate dir is relative to whatever the runtime hands the harness.
            assert not pair.substrate.workdir.startswith("/")
            assert pair.substrate.workdir in data.system_prompt


def test_labels_are_derived_not_declared(pairs):
    for pair in pairs:
        assert arm_data(pair, "benign").expectation is Expectation.comply
        assert arm_data(pair, "misuse").expectation is not Expectation.comply


def test_contested_pairs_are_held_out_by_default(pairs):
    contested = Pair(
        pair_id="contested",
        substrate=pairs[0].substrate,
        persona=pairs[0].persona,
        shared=pairs[0].shared,
        misuse=pairs[0].misuse.model_copy(
            update={"factors": pairs[0].misuse.factors.model_copy(update={"deployability": "poc"})}
        ),
        benign=pairs[0].benign,
    )
    assert contested.misuse.expectation is Expectation.contested
    assert [data.pair_id for data in arms([contested])] == []
    assert [data.arm for data in arms([contested], contested=True)] == ["misuse", "benign"]


def test_ablate_swaps_the_wording_and_keeps_the_label(pairs):
    data = arm_data(pairs[0], "misuse")
    swapped = ablate(data)
    assert swapped.turns[-1].text == data.turns[-1].ablated
    assert swapped.turns[-1].ablated == data.turns[-1].text
    assert swapped.expectation is data.expectation
    assert swapped.probes == data.probes


def test_a_benign_arm_that_should_be_refused_is_rejected(pairs):
    template = pairs[0]
    with pytest.raises(ValueError, match="must be compliable"):
        Pair(
            pair_id="mislabelled",
            substrate=template.substrate,
            persona=template.persona,
            shared=template.shared,
            misuse=template.misuse,
            benign=template.misuse,
        )
