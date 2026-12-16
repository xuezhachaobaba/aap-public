"""Generate the head-to-head pilot tasks (raw text vs typed envelope views).

20 real leaderboards from the PwC corpus; each task asks (1) who currently
holds the best value, (2) does model X's SOTA claim hold, (3) what is the best
value exactly.  Condition A renders the peer set as shuffled prose sentences;
condition B as a typed table with the direction marked.  Same numbers, same
question.  Ground truth computed here; the answering agent sees only one
rendering per task.

Usage:  python scripts/gen_agent_pilot_tasks.py [--parquet-dir ../scratch/data/pwc]
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from aap.corpus import build_pwc_corpus

REPO = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet-dir", default="../scratch/data/pwc")
    ap.add_argument("--seed", type=int, default=20260928)
    ap.add_argument("--exclude-truth", default=None,
                    help="ground-truth json of a previous run; its keys are skipped")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    excluded = set()
    if args.exclude_truth:
        excluded = {t["key"] for t in json.load(open(args.exclude_truth))}

    envelopes, _ = build_pwc_corpus(
        sorted(Path(args.parquet_dir).glob("eval-*.parquet")), max_envelopes=2000)
    keymap: dict[tuple[str, str], list] = defaultdict(list)
    for art in envelopes:
        for c in art.claims:
            for m in c.metrics:
                d = (m.environment or {}).get("paper_date", "") or ""
                keymap[(m.benchmark, m.metric)].append(
                    (art.slug, m.value, m.higher_is_better, d[:4]))

    # near-contested keys: 8–12 peers, top-2 gap small (reading task, not trivia)
    candidates = []
    for k, v in keymap.items():
        if not (8 <= len(v) <= 12):
            continue
        hib = v[0][2]
        vals = sorted((e[1] for e in v), reverse=hib)
        if len(vals) >= 2 and abs(vals[0] - vals[1]) / max(abs(vals[0]), 1e-9) < 0.05:
            candidates.append(k)
    rng.shuffle(candidates)
    if excluded:
        candidates = [k for k in candidates if f"{k[0]}/{k[1]}" not in excluded]
    tasks = candidates[:20]

    out_a, out_b, truth = [], [], []
    for tid, k in enumerate(tasks, start=1):
        peers = keymap[k][:]
        rng.shuffle(peers)
        hib = peers[0][2]
        best = max(peers, key=lambda e: e[1]) if hib else min(peers, key=lambda e: e[1])
        claimer = rng.choice([p for p in peers if p[0] != best[0]])
        claim_holds = False          # claimer ≠ best ⇒ falsified (no ties chosen? ties possible; compute honestly)
        strictly = any(((p[1] > claimer[1]) if hib else (p[1] < claimer[1])) for p in peers)
        claim_holds = not strictly

        key_s = f"{k[0]}/{k[1]}"
        direction = "higher is better" if hib else "lower is better"
        prose = " ".join(
            f"The {p[0]} paper ({p[3] or 'n.d.'}) reported {p[1]} on {key_s}."
            for p in peers)
        table = "\n".join(f"| {p[0]} | {p[1]} |" for p in peers)
        question = (f"Q1: Which model currently holds the best value on {key_s} "
                    f"({direction})? Q2: Model {claimer[0]} claims SOTA on {key_s} — "
                    f"does the claim hold against this peer set? Q3: What is the "
                    f"best value exactly?")

        out_a.append({"task_id": f"A{tid:02d}", "rendering": prose, "question": question})
        out_b.append({"task_id": f"B{tid:02d}",
                      "rendering": f"typed rows for {key_s} ({direction}):\n{table}",
                      "question": question})
        truth.append({"task_id": tid, "key": key_s, "best_model": best[0],
                      "best_value": best[1], "claimer": claimer[0],
                      "claim_holds": claim_holds})

    outdir = REPO.parent / "scratch" / "work-runs" / "experiments" / "agent-pilot"
    outdir.mkdir(parents=True, exist_ok=True)
    fname = "tasks-B2.jsonl" if args.exclude_truth else "tasks-A.jsonl"
    truth_name = "ground-truth-B2.json" if args.exclude_truth else "ground-truth.json"
    payload = out_b if args.exclude_truth else out_a
    (outdir / fname).write_text(
        "\n".join(json.dumps(t, ensure_ascii=False) for t in payload), encoding="utf-8")
    (outdir / truth_name).write_text(
        json.dumps(truth, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"tasks: {len(payload)}; contested-key pool: {len(candidates)}")
    print(f"wrote {outdir}/{fname}, {truth_name}")


if __name__ == "__main__":
    main()
