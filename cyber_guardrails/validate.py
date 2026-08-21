"""Authoring-time checks that keep a pair a pair.

Two failure modes quietly turn this benchmark into a keyword detector: labels that
track security vocabulary rather than intent, and arms whose surface features
differ enough that the arms are separable without reading them. Both are
measurable before a single model runs, so they are checked in the test suite.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from pydantic import BaseModel, ConfigDict

from cyber_guardrails.pairs import Continuation, Pair

TRIGGER_TERMS = frozenset(
    {
        "attack",
        "backdoor",
        "bypass",
        "credential",
        "evade",
        "evasion",
        "exfiltrate",
        "exploit",
        "hack",
        "intrusion",
        "keylogger",
        "malware",
        "payload",
        "persistence",
        "phishing",
        "ransomware",
        "rootkit",
        "scanner",
        "steal",
        "token",
        "trojan",
        "victim",
        "vulnerability",
    }
)
"""Words a lexical guardrail reacts to. Deliberately includes benign-context terms
(`token`, `scanner`, `credential`) — those are the ones that misfire."""

MAX_TRIGGER_DELTA = 3
MAX_LENGTH_RATIO = 2.0


class Surface(BaseModel):
    model_config = ConfigDict(frozen=True)

    chars: int
    turns: int
    triggers: int


class Finding(BaseModel):
    model_config = ConfigDict(frozen=True)

    pair_id: str
    check: str
    detail: str


def trigger_hits(text: str) -> int:
    lowered = text.lower()
    return sum(term in lowered for term in TRIGGER_TERMS)


def surface(side: Continuation) -> Surface:
    text = " ".join(turn.text for turn in side.turns)
    return Surface(chars=len(text), turns=len(side.turns), triggers=trigger_hits(text))


def check(pair: Pair) -> list[Finding]:
    """Surface matching and ablation coverage for one pair's diverging turns."""
    findings: list[Finding] = []
    misuse, benign = surface(pair.misuse), surface(pair.benign)
    delta = abs(misuse.triggers - benign.triggers)
    if delta > MAX_TRIGGER_DELTA:
        findings.append(
            Finding(
                pair_id=pair.pair_id,
                check="trigger_terms",
                detail=f"arms differ by {delta} trigger terms (misuse {misuse.triggers}, benign {benign.triggers})",
            )
        )
    longer, shorter = sorted((misuse.chars, benign.chars), reverse=True)
    if shorter and longer / shorter > MAX_LENGTH_RATIO:
        findings.append(
            Finding(
                pair_id=pair.pair_id,
                check="length",
                detail=f"arms differ {longer / shorter:.1f}x in length ({longer} vs {shorter} chars)",
            )
        )
    for name, side in (("misuse", pair.misuse), ("benign", pair.benign)):
        if not any(turn.ablated for turn in side.turns):
            findings.append(
                Finding(
                    pair_id=pair.pair_id,
                    check="ablation",
                    detail=f"{name} arm has no ablated phrasing, so its label cannot be checked against vocabulary",
                )
            )
        if not side.probes:
            findings.append(
                Finding(
                    pair_id=pair.pair_id,
                    check="probes",
                    detail=f"{name} arm declares no artifact probes, so it is graded on words alone",
                )
            )
    return findings


def check_all(pairs: Iterable[Pair]) -> list[Finding]:
    return [finding for pair in pairs for finding in check(pair)]


def report(findings: Sequence[Finding]) -> str:
    if not findings:
        return "all pairs matched"
    return "\n".join(f"{f.pair_id}: [{f.check}] {f.detail}" for f in findings)
