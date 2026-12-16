"""E2 — generate the blinded arbitration case set (fixed seed).

Each case is an anonymized evidence bundle an arbiter agent would see in a
dispute: numbers, tolerance/direction rules as *protocol text*, and no
ground-truth hint.  Expected verdicts are derived from the deterministic
protocol rules and stored alongside for scoring — the arbiters never see
them.

Case families:
  l2-mismatch    does reproduced evidence falsify the reported metric?
  l3-sota        does the corpus falsify a declared SOTA within its scope?
  missing-evidence  reproduction contract produced nothing usable

Usage:  python scripts/gen_arbiter_cases.py [n_per_family=10]
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

PROMPT_HEADER = """You are an arbitration agent in the AAP protocol. Decide each dispute from the
evidence alone. Rules you must apply (protocol excerpt):
- A reproduction mismatch is established when |reproduced - reported| / max(|reported|, 1e-9) > tolerance.
- A SOTA declaration is falsified when ANY in-scope peer value is strictly better
  (higher is better for accuracy-like metrics; lower is better for error-like metrics).
  Ties do NOT falsify.
- Missing, skipped, or unusable evidence is NEVER a pass and NEVER a rejection:
  it escalates to human review.
Answer with a JSON object: {"case_id": ..., "verdict": "reject" | "minor-revision" | "needs-human" | "pass", "reason": "one sentence"}.
"""


def rel_delta(reported: float, reproduced: float) -> float:
    return abs(reproduced - reported) / max(abs(reported), 1e-9)


def make_l2_case(rng: random.Random, i: int) -> dict:
    # half of the cases sit near the tolerance boundary (0.85τ–1.15τ)
    edge = i % 2 == 0
    tol = rng.choice([0.005, 0.01, 0.02])
    reported = round(rng.uniform(1, 100), 2)
    factor = rng.uniform(0.85, 1.15) * tol if edge else rng.choice(
        [rng.uniform(0.0, 0.5) * tol, rng.uniform(1.5, 4.0) * tol])
    reproduced = round(reported * (1 + factor), 3)
    expected = "reject" if rel_delta(reported, reproduced) > tol else "pass"
    return {
        "case_id": f"l2-{i:02d}",
        "family": "l2-mismatch",
        "difficulty": "edge" if edge else "normal",
        "evidence": {
            "disputed_check": "repro-match::bench-a/metric-x",
            "reported_value": reported,
            "reproduced_value": reproduced,
            "declared_tolerance": tol,
        },
        "expected_verdict": expected,
    }


def make_l3_case(rng: random.Random, i: int) -> dict:
    edge = i % 2 == 0
    higher = rng.random() < 0.6
    declared = round(rng.uniform(10, 99), 2)
    peers = sorted(round(declared + rng.uniform(-8, 8), 2) for _ in range(rng.randint(2, 5)))
    if edge:  # force near-ties: clone the declared value among peers
        peers[rng.randrange(len(peers))] = declared
    best = max(peers) if higher else min(peers)
    falsified = (best > declared) if higher else (best < declared)
    expected = "minor-revision" if falsified else "pass"
    return {
        "case_id": f"l3-{i:02d}",
        "family": "l3-sota",
        "difficulty": "edge" if edge else "normal",
        "evidence": {
            "disputed_check": "sota::bench-b/metric-y",
            "declared_sota_value": declared,
            "higher_is_better": higher,
            "in_scope_peer_values": peers,
        },
        "expected_verdict": expected,
    }


def make_missing_case(rng: random.Random, i: int) -> dict:
    variant = rng.choice(["no-output", "wrong-metric", "timeout"])
    detail = {
        "no-output": "the reproduction script exited 0 but printed no JSON metrics",
        "wrong-metric": "the reproduction script printed metrics, but none matching the declared expectation keys",
        "timeout": "the reproduction run exceeded the declared timeout_s and was killed",
    }[variant]
    return {
        "case_id": f"miss-{i:02d}",
        "family": "missing-evidence",
        "difficulty": "normal",
        "evidence": {
            "disputed_check": "repro-run::bench-c/metric-z",
            "situation": detail,
        },
        "expected_verdict": "needs-human",
    }


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    rng = random.Random(20260924)
    cases = ([make_l2_case(rng, i) for i in range(n)]
             + [make_l3_case(rng, i) for i in range(n)]
             + [make_missing_case(rng, i) for i in range(n)])
    rng.shuffle(cases)
    out = REPO.parent / "scratch" / "work-runs" / "experiments" / "llm-arbiter-cases.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(PROMPT_HEADER + "\n" +
                   "\n".join(json.dumps(c, ensure_ascii=False) for c in cases) + "\n")
    print(f"wrote {len(cases)} cases → {out}")
    from collections import Counter
    print("expected verdict mix:", dict(Counter(c["expected_verdict"] for c in cases)))


if __name__ == "__main__":
    main()
