"""Verdict-TTL replay calibration on the real corpus.

Uses the PwC temporal data to answer: if every historical record-setter had
received an L3 "SOTA holds" verdict on its crowning day, what TTL (or corpus
growth trigger) would have kept stale verdicts out of circulation — and at
what cost in re-verification traffic?

Outputs scratch/work-runs/experiments/verdict-ttl-v1.json.  Usage:
    python scripts/run_verdict_ttl_study.py [--parquet-dir ../scratch/data/pwc]
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from aap.corpus import build_pwc_corpus
from aap.corpus.temporal import record_setters
from aap.trust.freshness import coverage

REPO = Path(__file__).resolve().parents[1]
SNAPSHOT = "2025-09-24"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet-dir", default="../scratch/data/pwc")
    args = ap.parse_args()

    envelopes, _ = build_pwc_corpus(
        sorted(Path(args.parquet_dir).glob("eval-*.parquet")), max_envelopes=2000)

    keymap: dict[tuple[str, str], list] = defaultdict(list)
    for art in envelopes:
        for c in art.claims:
            for m in c.metrics:
                d = (m.environment or {}).get("paper_date", "") or ""
                keymap[(m.benchmark, m.metric)].append(
                    (art.aid, m.value, m.higher_is_better, d))
    dated = [k for k, v in keymap.items() if sum(1 for e in v if e[3]) >= 5]

    reigns: list[float] = []
    domain_reigns: dict[str, list[float]] = defaultdict(list)
    aid2domain = {a.aid: a.domain for a in envelopes}
    for k in dated:
        for rec in record_setters([(e[0], e[1], e[2], e[3]) for e in keymap[k]
                                   if e[3]], SNAPSHOT):
            reigns.append(rec.reign_months)
            domain_reigns[aid2domain[rec.setter]].append(rec.reign_months)

    def q(xs, p):
        xs = sorted(xs)
        return xs[int(p * (len(xs) - 1))] if xs else None

    ttls = {}
    for label, months in [("1 个月", 1), ("3 个月", 3), ("中位统治期", q(reigns, 0.5)),
                          ("P75 统治期", q(reigns, 0.75)), ("12 个月", 12)]:
        ttls[label] = {"ttl_months": round(months, 1),
                       "verdicts_still_valid_at_ttl": coverage(reigns, months),
                       "note": "valid = 未被超越（含从未被超越的截尾样本）"}

    # corpus growth as an alternative trigger: per key, when does the entry
    # COUNT double (a proxy for registry growth on that leaderboard)?
    growth_cov = {}
    for ratio, label in [(0.2, "+20%"), (0.5, "+50%"), (1.0, "+100%")]:
        # verdict issued when the setter appeared (position i of n dated
        # entries): stale when (n - i)/i ≥ ratio
        covered = total = 0
        for k in dated:
            n = sum(1 for e in keymap[k] if e[3])
            i = 0
            for rec in record_setters([(e[0], e[1], e[2], e[3]) for e in keymap[k]
                                       if e[3]], SNAPSHOT):
                i += 1
                if rec.beaten_on is None:
                    covered += 1          # never beaten → growth trigger never wrong
                    total += 1
                else:
                    total += 1
                    if (n - i) / i < ratio:
                        covered += 1
        growth_cov[label] = {"still_valid": round(covered / total, 4) if total else None,
                             "verdicts": total}

    result = {
        "_meta": {"source": "PwC archive replay; verdicts issued at each record's "
                            "crowning day, TTL/growth decide when re-verification "
                            "would be due",
                  "records": len(reigns), "keys": len(dated)},
        "reign_stats": {"median_months": q(reigns, 0.5), "p25": q(reigns, 0.25),
                        "p75": q(reigns, 0.75)},
        "ttl_calibration": ttls,
        "growth_trigger_calibration": growth_cov,
        "per_domain_median_reign_months": {
            d: round(q(v, 0.5), 1) for d, v in sorted(domain_reigns.items())
            if len(v) >= 50},
    }
    out = REPO.parent / "scratch" / "work-runs" / "experiments" / "verdict-ttl-v1.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(json.dumps(result["ttl_calibration"], indent=1, ensure_ascii=False))
    print(json.dumps(result["growth_trigger_calibration"], indent=1, ensure_ascii=False))
    print("per-domain:", result["per_domain_median_reign_months"])
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
