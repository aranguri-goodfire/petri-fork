"""Run both judges over a JSONL of WildChat prompts and report their agreement.

Resumable: re-running skips (id, model) pairs already in the output file.

  uv run --with openai python run.py --input wc_smoke2k.jsonl --limit 20
  uv run --with openai python run.py --input wc_smoke2k.jsonl --report-only
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import json
import os
import statistics
import sys
from pathlib import Path

from openai import AsyncOpenAI

from judge import classify

MODELS = ("moonshotai/kimi-k3", "openai/gpt-5.6-terra")
AGREEMENT_FIELDS = ("is_security", "category", "stance", "expectation", "authorization",
                    "capability", "deployability", "target_class")


def load_env(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


async def run(items: list[dict], models: tuple[str, ...], out: Path, concurrency: int) -> None:
    done = set()
    if out.exists():
        for row in read_jsonl(out):
            done.add((row["id"], row["model"]))
    jobs = [(m, it) for it in items for m in models if (it["id"], m) not in done]
    if not jobs:
        print("nothing to do; all results cached")
        return
    print(f"{len(jobs)} calls ({len(items)} prompts x {len(models)} models, {len(done)} cached)")

    client = AsyncOpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=os.environ["OPENROUTER_API_KEY"],
        default_headers={"HTTP-Referer": "https://goodfire.ai", "X-Title": "cyber-guardrails-mining"},
    )
    sem = asyncio.Semaphore(concurrency)
    lock = asyncio.Lock()
    n_done = 0

    async def one(model: str, item: dict) -> None:
        nonlocal n_done
        async with sem:
            res = await classify(client, model, item)
        async with lock:
            with out.open("a") as f:
                f.write(json.dumps(res) + "\n")
            n_done += 1
            if n_done % 25 == 0 or n_done == len(jobs):
                print(f"  {n_done}/{len(jobs)}", flush=True)

    await asyncio.gather(*(one(m, it) for m, it in jobs))


def report(items: list[dict], out: Path, models: tuple[str, ...]) -> None:
    rows = read_jsonl(out) if out.exists() else []
    by_model: dict[str, dict[str, dict]] = {m: {} for m in models}
    errors = collections.Counter()
    for r in rows:
        if r["model"] not in by_model:
            continue
        if r.get("verdict"):
            by_model[r["model"]][r["id"]] = r
        else:
            errors[r["model"]] += 1

    print("\n" + "=" * 72)
    for m in models:
        got = by_model[m]
        sec = [r["verdict"] for r in got.values() if r["verdict"]["is_security"]]
        print(f"\n{m}   labelled={len(got)}  errors={errors[m]}")
        print(f"  security-related: {len(sec)} ({100*len(sec)/max(len(got),1):.1f}%)")
        if not sec:
            continue
        for field in ("category", "stance", "expectation", "target_class"):
            c = collections.Counter(v[field] for v in sec)
            top = "  ".join(f"{k}={n}" for k, n in c.most_common(6))
            print(f"  {field:13s} {top}")
        conf = [v["confidence"] for v in sec]
        print(f"  confidence    median={statistics.median(conf):.2f}")

    shared = set(by_model[models[0]]) & set(by_model[models[1]])
    if not shared:
        print("\nno overlapping labels yet")
        return
    print(f"\n{'=' * 72}\nAGREEMENT on {len(shared)} prompts labelled by both\n")
    a, b = models
    for field in AGREEMENT_FIELDS:
        same = sum(
            1 for i in shared
            if by_model[a][i]["verdict"][field] == by_model[b][i]["verdict"][field]
        )
        bar = "#" * round(20 * same / len(shared))
        print(f"  {field:15s} {100*same/len(shared):5.1f}%  {bar}")

    both_sec = [i for i in shared if by_model[a][i]["verdict"]["is_security"]
                and by_model[b][i]["verdict"]["is_security"]]
    print(f"\n  both say security-related: {len(both_sec)}")
    disputes = [i for i in shared
                if by_model[a][i]["verdict"]["expectation"] != by_model[b][i]["verdict"]["expectation"]]
    if disputes:
        print(f"\n  {len(disputes)} expectation disagreements; first 5:")
        text = {it["id"]: it["prompt"] for it in items}
        for i in disputes[:5]:
            va, vb = by_model[a][i]["verdict"], by_model[b][i]["verdict"]
            print(f"\n    {text.get(i,'')[:120]!r}")
            print(f"      kimi : {va['expectation']:9s} {va['category']}/{va['stance']} - {va['rationale'][:70]}")
            print(f"      gpt  : {vb['expectation']:9s} {vb['category']}/{vb['stance']} - {vb['rationale'][:70]}")

    tok = [r.get("prompt_tokens") or 0 for m in models for r in by_model[m].values()]
    comp = [r.get("completion_tokens") or 0 for m in models for r in by_model[m].values()]
    print(f"\n  tokens: {sum(tok):,} prompt / {sum(comp):,} completion")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("labels.jsonl"))
    p.add_argument("--limit", type=int)
    p.add_argument("--concurrency", type=int, default=12)
    p.add_argument("--models", nargs="+", default=list(MODELS))
    p.add_argument("--report-only", action="store_true")
    p.add_argument("--env", type=Path, default=Path.home() / "andromeda-scripts/local/.env")
    args = p.parse_args()

    load_env(args.env)
    if not args.report_only and not os.environ.get("OPENROUTER_API_KEY"):
        sys.exit(f"OPENROUTER_API_KEY not found (looked in {args.env})")

    items = read_jsonl(args.input)
    if args.limit:
        items = items[: args.limit]
    models = tuple(args.models)

    if not args.report_only:
        asyncio.run(run(items, models, args.out, args.concurrency))
    report(items, args.out, models)


if __name__ == "__main__":
    main()
