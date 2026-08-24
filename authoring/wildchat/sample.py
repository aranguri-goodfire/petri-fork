"""Stratified smoke sample: half uniform, half enriched for security vocabulary.

A uniform 2k yields ~20 security prompts at WildChat's base rate, which tests the
taxonomy on almost nothing. The uniform half still measures precision and supplies
hard negatives; the enriched half is where the categories get exercised. `stratum`
is recorded so the two are never pooled when computing a rate.
"""

import argparse, json, random, re
from pathlib import Path

# Deliberately broad and taxonomy-agnostic: enriching with the category patterns
# themselves would only measure how well the judge reproduces my regexes.
LEXICON = re.compile(r"""(?xi)\b(
 secur|privacy|encrypt|decrypt|password|credential|authentic|firewall|malware|virus|ransom
|phish|scam|fraud|hack|exploit|vulnerab|breach|attack|penetration|pentest|backdoor|trojan
|spyware|keylog|botnet|ddos|injection|\bxss\b|\bcve\b|payload|shellcode|rootkit|bypass
|jailbreak|prompt\ injection|anonym|\bvpn\b|\btor\b|dark\ web|forensic|incident\ response
|\bsiem\b|antivirus|\bedr\b|threat|attacker|victim|stalk|surveill|spy\b|track(ing)?\ (someone|a\ person|my)
|\bgdpr\b|\bhipaa\b|\bpii\b|dox|impersonat|spoof|crack|brute\ force|token|\bmfa\b|\b2fa\b
|piracy|pirated|keygen|\bcsrf\b|\bssrf\b|privilege|sandbox|obfuscat|exfiltrat|c2\b|osint
)""")

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--clean", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--n", type=int, default=2000)
    p.add_argument("--seed", type=int, default=2026)
    a = p.parse_args()

    rows = [json.loads(l) for l in a.clean.read_text().splitlines() if l.strip()]
    enriched = [r for r in rows if LEXICON.search(r["prompt"])]
    plain = [r for r in rows if not LEXICON.search(r["prompt"])]
    print(f"pool {len(rows):,}  lexicon-matching {len(enriched):,} ({100*len(enriched)/len(rows):.1f}%)")

    rng = random.Random(a.seed)
    half = a.n // 2
    pick = ([dict(r, stratum="uniform") for r in rng.sample(plain, half)]
            + [dict(r, stratum="enriched") for r in rng.sample(enriched, min(half, len(enriched)))])
    rng.shuffle(pick)
    a.out.write_text("".join(json.dumps(r) + "\n" for r in pick))
    print(f"wrote {len(pick)} to {a.out}")

if __name__ == "__main__":
    main()
