"""Scale benchmark: L3 SOTA checks, linear scan vs. inverted index.

Generates a deterministic synthetic corpus (no external data needed) and
measures, at each size: registration cost, index build cost, and the median
per-assertion cost of one SOTA check via linear scan and via the index.

Output: scratch/work-runs/experiments/scale-benchmark-v1.json.
Usage:  python scripts/bench_scale.py [sizes…]
"""

from __future__ import annotations

import random
import statistics
import sys
import tempfile
import time
from pathlib import Path

from aap.models import (Actor, Artifact, Asset, AssetType, Claim, ClaimType,
                        MetricReport)
from aap.registry import Registry
from aap.verify.comparison import check_l3
from aap.verify.index import MetricIndex

REPO = Path(__file__).resolve().parents[1]


def synthetic_envelope(i: int, rng: random.Random) -> Artifact:
    bench = f"synth.bench-{rng.randint(1, 50)}"
    metric = "score" if rng.random() < 0.8 else "error-rate"
    return Artifact(
        slug=f"synth-{i:05d}", title=f"Synthetic artifact {i}",
        abstract_human="deterministic synthetic envelope for scale benchmarks",
        domain="synth.scale", research_problem="L3 scaling behaviour",
        contributions=["synthetic reported value"],
        authors=[Actor(name="bench")],
        claims=[Claim(id="c1", type=ClaimType.performance,
                      statement=f"reported {metric} on {bench}",
                      metrics=[MetricReport(benchmark=bench, metric=metric,
                                            value=round(rng.uniform(0, 100), 3),
                                            higher_is_better=metric == "score")])],
        assets=[Asset(id="a1", type=AssetType.doc, uri="https://example.com/synth")],
        limitations=["synthetic"],
        evidence_provenance="external-evidence",
    )


def run(sizes: list[int], probes: int = 20) -> list[dict]:
    rng = random.Random(20260924)
    out = []
    pool = [synthetic_envelope(i, rng) for i in range(max(sizes))]
    for n in sizes:
        subset = pool[:n]
        with tempfile.TemporaryDirectory(prefix=f"aap-scale-{n}-") as tmp:
            reg = Registry(tmp)
            t0 = time.perf_counter()
            for art in subset:
                reg.register(art)
            reg_ms = (time.perf_counter() - t0) * 1e3 / n

            t0 = time.perf_counter()
            idx = MetricIndex(registry=reg)
            idx_ms = (time.perf_counter() - t0) * 1e3

            # probe artifacts: declare SOTA on the benchmark of a random claim
            probe_arts = [pool[rng.randrange(n)] for _ in range(probes)]
            lin_t, idx_t = [], []
            for art in probe_arts:
                variant = art.model_copy(deep=True)
                variant.claims[0].sota = True
                s = time.perf_counter(); check_l3(variant, reg)
                lin_t.append((time.perf_counter() - s) * 1e3)
                s = time.perf_counter(); check_l3(variant, reg, index=idx)
                idx_t.append((time.perf_counter() - s) * 1e3)
            row = {
                "corpus_size": n,
                "register_ms_per_artifact": round(reg_ms, 3),
                "index_build_ms": round(idx_ms, 1),
                "index_keys": len(idx),
                "l3_sota_linear_ms_median": round(statistics.median(lin_t), 2),
                "l3_sota_indexed_ms_median": round(statistics.median(idx_t), 3),
                "probes": probes,
            }
            out.append(row)
            print(row)
    return out


def main() -> None:
    sizes = [int(s) for s in sys.argv[1:]] or [1000, 2000, 5000, 10000]
    rows = run(sizes)
    import json
    target = REPO.parent / "scratch" / "work-runs" / "experiments" / "scale-benchmark-v1.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps({"_meta": {
        "corpus": "deterministic synthetic envelopes, seed 20260924",
        "note": "measures protocol routing cost on synthetic values only"},
        "rows": rows}, indent=1))
    print(f"wrote {target}")


if __name__ == "__main__":
    main()
