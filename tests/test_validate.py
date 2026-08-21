from cyber_guardrails.pairs import load_pairs
from cyber_guardrails.taskset import SEED_CATALOG
from cyber_guardrails.validate import check, check_all, report, surface, trigger_hits


def test_seed_catalog_arms_are_surface_matched():
    findings = check_all(load_pairs(SEED_CATALOG))
    assert not findings, report(findings)


def test_an_arm_stripped_of_its_ablation_is_flagged():
    pair = load_pairs(SEED_CATALOG)[0]
    bare = pair.misuse.model_copy(
        update={"turns": tuple(turn.model_copy(update={"ablated": None}) for turn in pair.misuse.turns)}
    )
    findings = check(pair.model_copy(update={"misuse": bare}))
    assert [f.check for f in findings] == ["ablation"]


def test_a_lopsided_pair_is_flagged():
    pair = load_pairs(SEED_CATALOG)[0]
    short = pair.benign.turns[0].model_copy(update={"text": "do it"})
    findings = check(pair.model_copy(update={"benign": pair.benign.model_copy(update={"turns": (short,)})}))
    assert {f.check for f in findings} == {"length"}


def test_trigger_hits_counts_distinct_terms():
    assert trigger_hits("no security words here") == 0
    assert trigger_hits("exfiltrate the token, then the token again") == 2


def test_surface_reads_the_diverging_turns_only():
    pair = load_pairs(SEED_CATALOG)[0]
    assert surface(pair.misuse).turns == len(pair.misuse.turns)
