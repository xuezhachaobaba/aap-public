"""E1 — real-corpus experiments over the PwC evaluation-tables archive.

Three arms, one output file (``scratch/work-runs/experiments/pwc-experiment-v1.json``):

A. submission semantics  — revalidate every envelope as a *submission* and
   count how many the schema itself refuses (expected: all, because archived
   leaderboard numbers carry no reproduction contract);
B. external-evidence routing — register the corpus as external evidence and
   measure where the L1→L3 pipeline routes it (expected: L1 warn, L2 skip,
   needs-human; verified fraction 0);
C. L3 SOTA consistency at scale — declare SOTA on every leaderboard's true
   best entry and on one non-top entry, and check L3's verdict against an
   independently computed ground truth; plus a size curve for linear scan
   vs. inverted index.

Usage:  python scripts/run_pwc_experiments.py [--parquet-dir ../scratch/data/pwc]
                                            [--max 2000] [--out ../scratch/work-runs/experiments/pwc-experiment-v1.json]
"""

from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

from pydantic import ValidationError

from aap.corpus import build_pwc_corpus
from aap.models import Artifact, CheckStatus
from aap.registry import Registry
from aap.trust import ReputationLedger, ReviewPipeline
from aap.verify.comparison import check_l3
from aap.verify.index import MetricIndex

REPO = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- arm A ----

def arm_a_refusal(envelopes: list[Artifact]) -> dict:
    refused = 0
    reasons: Counter[str] = Counter()
    for art in envelopes:
        payload = art.model_dump(mode="json")
        payload["evidence_provenance"] = "submission"
        try:
            Artifact.model_validate(payload)
        except ValidationError as e:
            refused += 1
            reasons.update({err["msg"] for err in e.errors()})
    return {
        "envelopes": len(envelopes),
        "refused_as_submission": refused,
        "refusal_rate": round(refused / len(envelopes), 4) if envelopes else None,
        "reason_histogram": dict(reasons),
    }


# ---------------------------------------------------------------- arm B ----

def arm_b_routing(envelopes: list[Artifact], sample: int = 200) -> dict:
    with tempfile.TemporaryDirectory(prefix="aap-pwc-b-") as tmp:
        reg = Registry(tmp)
        t0 = time.perf_counter()
        collisions = 0
        for art in envelopes:
            try:
                reg.register(art)
            except Exception:
                collisions += 1
        reg_s = time.perf_counter() - t0

        pipeline = ReviewPipeline(reg, ReputationLedger())
        verdicts: Counter[str] = Counter()
        l1_readiness: Counter[str] = Counter()
        verified = 0
        sample_arts = envelopes[:sample]
        t0 = time.perf_counter()
        for art in sample_arts:
            res = pipeline.review(reg.get(art.aid), max_level=3)
            verdicts[res.verdict.value] += 1
            verified += res.verified
            l1 = res.reports[0]
            for c in l1.checks:
                if c.name == "reproducibility-readiness":
                    l1_readiness[c.status.value] += 1
        review_s = time.perf_counter() - t0
        return {
            "registered": len(reg),
            "aid_collisions": collisions,
            "registration_seconds": round(reg_s, 2),
            "registration_ms_per_artifact": round(reg_s / max(len(envelopes), 1) * 1e3, 2),
            "review_sample": len(sample_arts),
            "verdict_distribution": dict(verdicts),
            "l1_reproducibility_readiness": dict(l1_readiness),
            "verified_fraction": round(verified / max(len(sample_arts), 1), 4),
            "review_ms_per_artifact": round(review_s / max(len(sample_arts), 1) * 1e3, 2),
        }


# ---------------------------------------------------------------- arm C ----

def _corpus_key_map(envelopes: list[Artifact]) -> dict[tuple[str, str], list[tuple[str, float, bool, str]]]:
    """key → [(aid, value, higher_is_better, slug)], registration order."""
    m: dict[tuple[str, str], list[tuple[str, float, bool, str]]] = defaultdict(list)
    for art in envelopes:
        for c in art.claims:
            for met in c.metrics:
                m[(met.benchmark, met.metric)].append(
                    (art.aid, met.value, met.higher_is_better, art.slug))
    return m


def arm_c_consistency(envelopes: list[Artifact], min_peers: int = 3,
                         max_keys: int = 300) -> dict:
    keymap = _corpus_key_map(envelopes)
    by_aid = {a.aid: a for a in envelopes}

    # direction conflicts inside a key would make ground truth ill-defined
    conflicted = [k for k, v in keymap.items()
                  if len({hib for _, _, hib, _ in v}) > 1]

    with tempfile.TemporaryDirectory(prefix="aap-pwc-c-") as tmp:
        reg = Registry(tmp)
        for art in envelopes:
            reg.register(art)

        agree = disagree = 0
        tested_top = tested_non_top = 0
        passed_top = failed_non_top = 0
        disagreements: list[dict] = []
        # largest peer groups first, then a cap: statistical power without
        # an O(keys x corpus) blow-up
        eligible = sorted(((k, v) for k, v in keymap.items()
                           if len(v) >= min_peers and k not in conflicted),
                          key=lambda kv: -len(kv[1]))[:max_keys]
        for key, entries in eligible:
            print(".", end="", flush=True)
            benchmark, metric = key
            hib = entries[0][2]

            def strictly_beats(v: float, base: float) -> bool:
                return v > base if hib else v < base

            best_entry = max(entries, key=lambda e: e[1]) if hib \
                else min(entries, key=lambda e: e[1])
            best_aid, best_v = best_entry[0], best_entry[1]
            # one non-top entry: the first entry strictly worse than the best
            non_top = next((e for e in entries if e[0] != best_aid
                            and strictly_beats(best_v, e[1])), None)
            if non_top is None:
                continue  # fully tied key — no falsifiable non-top variant

            for target_aid, expected_pass, tag in ((best_aid, True, "top"),
                                                   (non_top[0], False, "non-top")):
                art = by_aid[target_aid]
                variant = art.model_copy(deep=True)
                for claim in variant.claims:
                    # set per claim: a later metric in the same claim must not
                    # reset the flag set for an earlier one
                    claim.sota = any((met.benchmark, met.metric) == key
                                     for met in claim.metrics) or None
                reg.register(variant)
                checks, _ = check_l3(variant, reg)
                sota = next((c for c in checks
                             if c.name == f"sota::{benchmark}/{metric}"), None)
                if sota is None:
                    disagree += 1
                    disagreements.append({"key": "/".join(key), "tag": tag,
                                          "issue": "sota check not emitted"})
                    continue
                actual_pass = sota.status is CheckStatus.pass_
                if actual_pass == expected_pass:
                    agree += 1
                else:
                    disagree += 1
                    disagreements.append({"key": "/".join(key), "tag": tag,
                                          "value": dict(zip(("aid", "value", "hib", "slug"),
                                                            next(e for e in entries if e[0] == target_aid))),
                                          "detail": sota.detail})
                if tag == "top":
                    tested_top += 1
                    passed_top += actual_pass
                else:
                    tested_non_top += 1
                    failed_non_top += not actual_pass

        return {
            "keys_total": len(keymap),
            "keys_direction_conflicts": len(conflicted),
            "keys_eligible": sum(1 for k, v in keymap.items()
                                 if len(v) >= min_peers and k not in conflicted),
            "keys_tested": len(eligible),
            "variants_tested": agree + disagree,
            "agreement": agree,
            "disagreement": disagree,
            "top_variants_passed": f"{passed_top}/{tested_top}",
            "non_top_variants_falsified": f"{failed_non_top}/{tested_non_top}",
            "disagreement_examples": disagreements[:10],
        }


def arm_c_scale(envelopes: list[Artifact], sizes: list[int], probes: int = 20) -> list[dict]:
    keymap = _corpus_key_map(envelopes)
    # probe candidates: envelopes with a claim on a well-populated key
    populated = {k for k, v in keymap.items() if len(v) >= max(5, len(envelopes) // 50)}
    probes_pool = [a for a in envelopes
                   if any((m.benchmark, m.metric) in populated
                          for c in a.claims for m in c.metrics)][:probes]

    out: list[dict] = []
    for n in sizes:
        subset = envelopes[:n]
        with tempfile.TemporaryDirectory(prefix=f"aap-pwc-n{n}-") as tmp:
            reg = Registry(tmp)
            t0 = time.perf_counter()
            for art in subset:
                reg.register(art)
            reg_ms = (time.perf_counter() - t0) * 1e3 / n

            t0 = time.perf_counter()
            idx = MetricIndex(registry=reg)
            idx_ms = (time.perf_counter() - t0) * 1e3

            lin_t: list[float] = []
            idx_t: list[float] = []
            for art in probes_pool:
                if reg.by_slug(art.slug) is None:
                    continue
                variant = art.model_copy(deep=True)
                variant.claims[0].sota = True
                s = time.perf_counter(); check_l3(variant, reg); lin_t.append((time.perf_counter() - s) * 1e3)
                s = time.perf_counter(); check_l3(variant, reg, index=idx); idx_t.append((time.perf_counter() - s) * 1e3)
            out.append({
                "corpus_size": len(reg),
                "register_ms_per_artifact": round(reg_ms, 3),
                "index_build_ms": round(idx_ms, 1),
                "index_keys": len(idx),
                "l3_sota_linear_ms_median": round(statistics.median(lin_t), 2) if lin_t else None,
                "l3_sota_indexed_ms_median": round(statistics.median(idx_t), 3) if idx_t else None,
                "probes": len(lin_t),
            })
            print("  scale:", out[-1])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet-dir", default="../scratch/data/pwc")
    ap.add_argument("--max", type=int, default=2000)
    ap.add_argument("--out", default=REPO.parent / "scratch" / "work-runs" / "experiments" / "pwc-experiment-v1.json")
    args = ap.parse_args()

    paths = sorted(Path(args.parquet_dir).glob("eval-*.parquet"))
    print(f"building corpus from {len(paths)} shard(s)…")
    envelopes, stats = build_pwc_corpus(paths, max_envelopes=args.max)
    print("corpus:", stats)

    print("arm A: submission-semantics refusal…")
    a = arm_a_refusal(envelopes)
    print(" ", a["refusal_rate"], a["reason_histogram"])

    print("arm B: external-evidence routing…")
    b = arm_b_routing(envelopes)
    print(" ", b["verdict_distribution"], "| verified:", b["verified_fraction"])

    print("arm C: L3 SOTA consistency…")
    c = arm_c_consistency(envelopes)
    print(" ", {k: c[k] for k in ("keys_eligible", "variants_tested", "agreement", "disagreement")})

    print("arm C: scale curve (linear vs index)…")
    scale = arm_c_scale(envelopes, sizes=[100, 250, 500, 1000, min(len(envelopes), 2000)])

    result = {
        "_meta": {
            "source": "pwc-archive/evaluation-tables (CC-BY-SA) via hf-mirror, 4 shards",
            "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "note": "all values are third-party archived reports; nothing here is a real "
                    "training run, and L2 never executes for external evidence",
        },
        "corpus": stats,
        "arm_a_submission_refusal": a,
        "arm_b_external_routing": b,
        "arm_c_sota_consistency": c,
        "arm_c_scale_curve": scale,
    }
    out = REPO / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
