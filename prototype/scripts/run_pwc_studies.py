"""PwC studies: the protocol's story arc on a real archive.

S1 (SOTA 时效性)  — for every dated leaderboard key, reconstruct the sequence
    of record setters, measure how long each SOTA record reigned, and ask the
    protocol's own L3 rule (via the inverted index) which historical records
    would still pass if re-declared today.
S2 (真实空白发现) — run the collaboration swarm (survey → verify → analyze →
    compose → human triage) on the real corpus: the knowledge graph's coverage
    matrix finds real (method × benchmark) gaps and the composer turns the top
    gap into a task proposal.
S3 (类型化检索)   — realistic typed queries against the real registry,
    including direction-aware filtering and the verified-only negative.

Usage:  python scripts/run_pwc_studies.py [--parquet-dir ../scratch/data/pwc] [--max 2000]
                                    [--out ../scratch/work-runs/experiments/pwc-studies-v1.json]
"""

from __future__ import annotations

import argparse
import json
import statistics
import tempfile
import time
from collections import defaultdict
from pathlib import Path

from aap.corpus import build_pwc_corpus
from aap.corpus.temporal import record_setters, strictly_better
from aap.models import Query, MetricFilter
from aap.registry import Registry
from aap.search import search
from aap.trust import ReputationLedger, ReviewPipeline
from aap.collab import Planner, Swarm
from aap.verify.index import MetricIndex

REPO = Path(__file__).resolve().parents[1]
SNAPSHOT = "2025-09-24"  # archive snapshot date (paper_date_max in corpus stats)


def _keymap_dated(envelopes):
    """(benchmark, metric) → [(aid, value, higher_is_better, date, slug)]."""
    m: dict[tuple[str, str], list[tuple[str, float, bool, str, str]]] = defaultdict(list)
    for art in envelopes:
        for c in art.claims:
            for met in c.metrics:
                date = (met.environment or {}).get("paper_date", "") or ""
                m[(met.benchmark, met.metric)].append(
                    (art.aid, met.value, met.higher_is_better, date, art.slug))
    return m


# ------------------------------------------------------------------ S1 -----

def s1_sota_temporal(envelopes, min_entries: int = 5) -> dict:
    keymap = _keymap_dated(envelopes)
    idx = MetricIndex(artifacts=envelopes)   # today's corpus, protocol machinery
    by_aid = {a.aid: a for a in envelopes}

    all_records: list[dict] = []
    keys_used = 0
    for key, entries in sorted(keymap.items()):
        dated = [e for e in entries if e[3]]
        if len(dated) < min_entries:
            continue
        keys_used += 1
        hib = entries[0][2]
        for rec in record_setters([(e[0], e[1], e[2], e[3]) for e in dated], SNAPSHOT):
            # protocol question: re-declared today, does L3 still pass it?
            peers = idx.peers_on(rec.setter, key[0], key[1])
            still_holds = not any(strictly_better(v, rec.value, hib) for _, v in peers)
            all_records.append({
                "key": f"{key[0]}/{key[1]}", "setter": by_aid[rec.setter].slug,
                "date": rec.date, "value": rec.value,
                "reign_months": rec.reign_months, "reigning": rec.beaten_on is None,
                "l3_today": "pass" if still_holds else "falsified",
            })

    beaten = [r for r in all_records if not r["reigning"]]
    reigning = [r for r in all_records if r["reigning"]]
    # cross-check: the time walk and today's index apply the same strict rule;
    # disagreements can only come from entries absent from the time line
    mism = [r for r in all_records if (r["l3_today"] == "pass") != r["reigning"]]
    mism_undated = 0
    mismatch_details = []
    for r in mism:
        key = tuple(r["key"].split("/", 1))
        better_peers = [(date or "undated", value) for aid, value, hib, date, _slug
                        in keymap.get(key, [])
                        if strictly_better(value, r["value"], keymap[key][0][2])]
        mismatch_details.append({"key": r["key"], "setter": r["setter"],
                                 "record_date": r["date"], "reigning": r["reigning"],
                                 "strictly_better_peers": better_peers[:6]})
        if any(d == "undated" for d, _ in better_peers):
            mism_undated += 1
    return {
        "keys_analysed": keys_used,
        "record_setters_total": len(all_records),
        "records_beaten": len(beaten),
        "records_still_reigning": len(reigning),
        "share_beaten": round(len(beaten) / len(all_records), 4) if all_records else None,
        "reign_months_median_all": round(statistics.median(
            r["reign_months"] for r in all_records), 1) if all_records else None,
        "reign_months_median_beaten": round(statistics.median(
            r["reign_months"] for r in beaten), 1) if beaten else None,
        "reign_months_p90_beaten": round(statistics.quantiles(
            [r["reign_months"] for r in beaten], n=10)[8], 1) if len(beaten) >= 10 else None,
        "time_walk_vs_index_disagreements": len(mism),
        "reign_histogram_beaten": _reign_hist(beaten),
        "disagreements_explained_by_undated_peers": mism_undated,
        "disagreement_details": mismatch_details,
        "records_per_year": _per_year(all_records),
        "longest_reigns": sorted(all_records, key=lambda r: -r["reign_months"])[:5],
        "shortest_reigns": sorted(beaten, key=lambda r: r["reign_months"])[:5],
        "example_progressions": _progressions(all_records, 3),
    }


def _reign_hist(beaten: list[dict]) -> dict[str, int]:
    """Reign-duration histogram (months) of beaten records, fixed bins."""
    bins = [("0-3", 0, 3), ("3-6", 3, 6), ("6-12", 6, 12),
            ("12-24", 12, 24), ("24-48", 24, 48), ("48+", 48, 1e9)]
    out = {}
    for label, lo, hi in bins:
        out[label] = sum(1 for r in beaten if lo <= r["reign_months"] < hi)
    return out


def _per_year(records) -> dict[str, int]:
    c: dict[str, int] = defaultdict(int)
    for r in records:
        c[r["date"][:4]] += 1
    return dict(sorted(c.items()))


def _progressions(records, n: int) -> list[dict]:
    """Longest record chains on one key — the 'knowledge evolution' view."""
    by_key: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_key[r["key"]].append(r)
    out = []
    for key, rs in sorted(by_key.items(), key=lambda kv: -len(kv[1]))[:n]:
        chain = sorted(rs, key=lambda r: r["date"])
        out.append({"key": key, "chain": [
            {"setter": c["setter"], "date": c["date"], "value": c["value"],
             "reign_months": c["reign_months"]} for c in chain][:8]})
    return out


# ------------------------------------------------------------------ S2 -----

def s2_gap_swarm(envelopes, domain: str, min_shared: int = 5) -> dict:
    with tempfile.TemporaryDirectory(prefix="aap-pwc-s2-") as tmp:
        reg = Registry(tmp)
        for art in envelopes:
            reg.register(art)
        counts = defaultdict(int)
        for a in envelopes:
            counts[a.domain] += 1

        from aap.citation.graph import KnowledgeGraph
        kg = KnowledgeGraph(reg).build()
        t0 = time.perf_counter()
        gaps_all = {d: kg.find_gaps(domain=d, min_shared=min_shared)
                    for d in sorted(counts)}
        gap_s = time.perf_counter() - t0
        top_domain_full = domain or max(counts, key=counts.get)
        sensitivity = {ms: len(kg.find_gaps(domain=top_domain_full, min_shared=ms))
                       for ms in (5, 10, 25, 50)}

        top_domain = domain or max(counts, key=counts.get)
        gaps = gaps_all.get(top_domain, [])

        pipeline = ReviewPipeline(reg, ReputationLedger())
        planner = Planner()
        graph = planner.decompose(goal="mine research gaps in the PwC archive",
                                  domain=top_domain)
        swarm = Swarm(reg, pipeline)
        t0 = time.perf_counter()
        run = swarm.execute(graph)
        swarm_s = time.perf_counter() - t0
        # SwarmRun.outputs is not populated by execute(); read task outputs
        proposal = (graph.by_id("t4").outputs or {}).get("proposal", {})
        human = graph.by_id("t5").outputs or {}

        return {
            "domain_envelope_counts": dict(counts),
            "swarm_domain": top_domain,
            "gaps_per_domain": {d: len(g) for d, g in gaps_all.items()},
            "gap_sensitivity_min_shared": sensitivity,
            "gap_scan_seconds": round(gap_s, 2),
            "top_gaps": [{"method": g["method"],
                          "n_missing": len(g["missing_evaluations"]),
                          "missing": g["missing_evaluations"][:4]} for g in gaps[:5]],
            "swarm_trace": run.trace,
            "swarm_seconds": round(swarm_s, 2),
            "proposal": proposal,
            "human_decision": human.get("decision"),
            "edges_in_graph": len(kg.edges),
        }


# ------------------------------------------------------------------ S3 -----

def s3_typed_retrieval(envelopes) -> dict:
    with tempfile.TemporaryDirectory(prefix="aap-pwc-s3-") as tmp:
        reg = Registry(tmp)
        for art in envelopes:
            reg.register(art)
        # discover a busy accuracy key and a busy error key for realistic queries
        keymap = _keymap_dated(envelopes)
        def pick(pred, min_n):
            cands = [(k, v) for k, v in keymap.items() if pred(k[1]) and len(v) >= min_n]
            return max(cands, key=lambda kv: len(kv[1]), default=None)
        acc_key = pick(lambda m: m.endswith("accuracy") or m.endswith("top-1-accuracy"), 20)
        err_key = pick(lambda m: ("error" in m or m.endswith("wer") or m.endswith("cer"))
                       and "jaccard" not in m, 5)
        results = {"queries": []}

        def run_query(name, q, verified=None):
            t0 = time.perf_counter()
            res = search(reg, q, verification_levels=verified or {})
            ms = (time.perf_counter() - t0) * 1e3
            results["queries"].append({
                "name": name, "hits": len(res.hits), "ms": round(ms, 2),
                "top3": [{"slug": h.artifact.slug, "matched": h.matched_metrics}
                         for h in res.hits[:3]],
            })

        if acc_key:
            (bench, metric), entries = acc_key
            vals = sorted(v for _, v, *_ in entries)
            q = Query(metric_filters=[MetricFilter(benchmark=bench, metric=metric,
                                                   op="gte", value=vals[len(vals)//2])],
                      sort_by="metric-value", limit=10)
            run_query(f"accuracy gte median then sort desc ({bench}/{metric})", q)
        if err_key:
            (bench, metric), entries = err_key
            vals = sorted(v for _, v, *_ in entries)
            q = Query(metric_filters=[MetricFilter(benchmark=bench, metric=metric,
                                                   op="lte", value=vals[len(vals)//2])],
                      sort_by="metric-value", limit=10)
            run_query(f"error lte median, direction-aware asc ({bench}/{metric})", q)
        if acc_key:
            q = Query(requires_assets=["code"],
                      metric_filters=[MetricFilter(benchmark=acc_key[0][0],
                                                   metric=acc_key[0][1], op="gte",
                                                   value=vals[-3] if err_key else 0)],
                      limit=10)
            run_query("requires code asset", q)
        run_query("verified_only over external corpus (expected 0)",
                  Query(verified_only=True, limit=10))
        return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet-dir", default="../scratch/data/pwc")
    ap.add_argument("--max", type=int, default=2000)
    ap.add_argument("--out", default=REPO.parent / "scratch" / "work-runs" / "experiments" / "pwc-studies-v1.json")
    args = ap.parse_args()

    paths = sorted(Path(args.parquet_dir).glob("eval-*.parquet"))
    print(f"building corpus from {len(paths)} shard(s)…")
    envelopes, stats = build_pwc_corpus(paths, max_envelopes=args.max)
    print("corpus:", stats["envelopes_built"], "envelopes")

    print("S1: SOTA temporal analysis…")
    s1 = s1_sota_temporal(envelopes)
    print(" ", {k: s1[k] for k in ("keys_analysed", "record_setters_total",
                                   "records_beaten", "share_beaten",
                                   "reign_months_median_beaten",
                                   "time_walk_vs_index_disagreements",
                                   "disagreements_explained_by_undated_peers")})

    print("S2: gap discovery + swarm on real corpus…")
    s2 = s2_gap_swarm(envelopes, domain=None)
    print(" ", s2["gaps_per_domain"], "|", s2["proposal"].get("rationale", "")[:80])

    print("S3: typed retrieval…")
    s3 = s3_typed_retrieval(envelopes)
    for q in s3["queries"]:
        print(f"   {q['name']}: {q['hits']} hits in {q['ms']}ms")

    out = {
        "_meta": {"source": "pwc-archive/evaluation-tables via hf-mirror, 4 shards",
                  "snapshot": SNAPSHOT,
                  "corpus_envelopes": len(envelopes),
                  "note": "temporal analysis uses archived paper dates; coverage is "
                          "PwC-indexed publications only, not the full literature"},
        "s1_sota_temporal": s1,
        "s2_gap_swarm": s2,
        "s3_typed_retrieval": s3,
    }
    target = REPO / args.out
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"wrote {target}")


if __name__ == "__main__":
    main()
