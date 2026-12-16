"""Measure per-level check cost on the six synthetic seed artifacts.

Re-runs L1/L2/L3 on every seed artifact and writes median timings to
``scratch/work-runs/experiments/timing-v3.json``.  L2 still executes the seeds' deterministic
print-preset-JSON scripts, so its cost is process overhead, not model
training — the paper must keep saying so.

Usage:  python scripts/bench_levels.py [repetitions]
"""

from __future__ import annotations

import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

from aap.demo.seed import seed
from aap.registry import Registry
from aap.verify.comparison import check_l3
from aap.verify.repro import check_l2
from aap.verify.static_checks import check_l1

OUTPUT = Path(__file__).resolve().parents[2] / "scratch" / "work-runs" / "experiments" / "timing-v3.json"


def main(reps: int = 30) -> None:
    with tempfile.TemporaryDirectory(prefix="aap-bench-") as tmp:
        registry = Registry(tmp)
        aids = seed(registry)
        rows: dict[str, dict[str, float]] = {}
        for slug, aid in aids.items():
            art = registry.get(aid)
            check_l1(art, registry)          # warm-up (imports, caches)
            check_l2(art, registry)
            check_l3(art, registry)
            t1, t2, t3 = [], [], []
            for _ in range(reps):
                s = time.perf_counter(); check_l1(art, registry); t1.append((time.perf_counter() - s) * 1e3)
                s = time.perf_counter(); check_l2(art, registry); t2.append((time.perf_counter() - s) * 1e3)
                s = time.perf_counter(); check_l3(art, registry); t3.append((time.perf_counter() - s) * 1e3)
            rows[slug] = {"L1_ms": round(statistics.median(t1), 2),
                          "L2_ms": round(statistics.median(t2), 2),
                          "L3_ms": round(statistics.median(t3), 2)}
            print(f"{slug:<18} {rows[slug]}")

    out = {
        "_meta": {"reps": reps, "python": sys.version.split()[0],
                  "note": "median over reps on the six synthetic seed artifacts; "
                          "L2 cost is subprocess overhead of preset-JSON scripts, not training"},
        **rows,
    }
    target = OUTPUT
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, indent=1))
    print(f"\nwrote {target}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 30)
