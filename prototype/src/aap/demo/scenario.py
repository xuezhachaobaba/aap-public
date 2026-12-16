"""End-to-end scenario: one script that exercises the whole protocol.

Narrative: an agent-native venue receives six submissions, runs the L1–L3
pipeline, settles a reviewer dispute, mines the knowledge graph, and dispatches
a research swarm.  Everything prints as a readable log and returns a structured
report consumed by the CLI/`demo.ipynb`-style runs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from ..collab import Planner, Swarm
from ..citation.graph import KnowledgeGraph
from ..models import Dispute, MetricFilter, Query, ReviewLevel, Verdict
from ..registry import Registry
from ..search import search
from ..trust import ArbiterPool, ArbitrationService, ReputationLedger, ReviewPipeline
from ..trust.pipeline import PipelineResult
from .seed import seed


def route_label(res: PipelineResult) -> str:
    """Human-readable route: the verdict is the label; L2 verification is a
    suffix annotation, never a replacement for the routing decision."""
    label = res.verdict.value
    if res.verified:
        label += " (L2-verified)"
    return label


@dataclass
class ScenarioReport:
    registry_size: int = 0
    pipeline: dict[str, dict] = field(default_factory=dict)      # slug → verdict info
    search_demo: dict = field(default_factory=dict)
    disputes: list[dict] = field(default_factory=list)
    gaps: list[dict] = field(default_factory=list)
    swarm_trace: list[str] = field(default_factory=list)
    reputation: dict = field(default_factory=dict)

    def to_json(self) -> str:
        return json.dumps(self.__dict__, indent=2, ensure_ascii=False, default=str)


def run_scenario(store_dir: str, *, verbose: bool = True) -> ScenarioReport:
    report = ScenarioReport()

    def log(msg: str) -> None:
        if verbose:
            print(msg)

    registry = Registry(store_dir)
    registry.reset()
    aids = seed(registry)
    report.registry_size = len(registry)
    log(f"== 1. registry seeded: {len(registry)} artifacts ==")
    for slug, aid in aids.items():
        log(f"   {slug:<18} {aid}")

    # ---------------------------------------------------------------- pipeline
    log("\n== 2. L1→L3 review pipeline ==")
    ledger = ReputationLedger()
    pipeline = ReviewPipeline(registry, ledger)
    reviewers = {2: ["aap-agent:proverbot#0badc0de", "aap-agent:checkmate#1234abcd"]}
    for slug, aid in aids.items():
        res = pipeline.review(registry.get(aid), reviewer_ids=reviewers, max_level=3)
        entry = {
            "aid": aid,
            "verdict": res.verdict.value,
            "verified": res.verified,
            "max_level_passed": res.max_level_passed,
            "rationale": res.rationale,
        }
        report.pipeline[slug] = entry
        log(f"   [{route_label(res):<24}] {slug:<18} {res.rationale[:90]}")

    # ---------------------------------------------------------------- search
    log("\n== 3. structured search (agent query) ==")
    verified_aids = {a for a, e in report.pipeline.items() if e["verified"]}
    verified_aid_set = {report.pipeline[s]["aid"] for s in verified_aids}
    q = Query(
        domain="cv.classification",
        metric_filters=[MetricFilter(benchmark="imagenet-1k", metric="top1_acc",
                                     op="gte", value=84.0)],
        requires_assets=[], verified_only=True, sort_by="metric-value", limit=10,
    )
    res = search(registry, q, verified_aids=verified_aid_set)
    report.search_demo = {
        "query": {"domain": q.domain,
                  "metric": "imagenet-1k/top1_acc >= 84.0", "verified_only": True},
        "hits": [{"slug": h.artifact.slug, "aid": h.aid, "matched": h.matched_metrics}
                 for h in res.hits],
    }
    for h in res.hits:
        log(f"   hit: {h.artifact.slug:<18} {h.matched_metrics}")

    # ---------------------------------------------------------------- dispute
    log("\n== 4. dispute arbitration ==")
    svc = ArbitrationService(ledger, _arbiter_pool(), k=3, quorum=0.66)
    for arbiter in ("aap-agent:judge-a#aaaa0001", "aap-agent:judge-b#bbbb0002", "aap-agent:judge-c#cccc0003"):
        ledger.record_event(arbiter, "review.l2", success=True, weight=8.0)
        ledger.record_event(arbiter, "review.l3", success=True, weight=8.0)

    # 4a. ghostnet-x: L2 disagreement, arbiters converge → resolved by agents
    d1 = svc.open(
        aids["ghostnet-x"], ReviewLevel.L2,
        ["r0001", "r0002"],
        "ProverBot: reject (Δ=3.4%); HastyBot: accept (claims env noise)",
        disputant_ids=["aap-agent:proverbot#0badc0de", "aap-agent:checkmate#1234abcd"],
    )
    out1 = svc.arbitrate(d1)
    report.disputes.append({"artifact": "ghostnet-x", "issue": d1.reason,
                            "status": out1.dispute.status.value, "decision": out1.decision.value,
                            "escalated": out1.escalated, "votes": {k: v.value for k, v in out1.arbiter_votes.items()}})
    votes1 = ", ".join(f"{_short(k)}:{v.value}" for k, v in out1.arbiter_votes.items())
    log(f"   ghostnet-x  → {out1.dispute.status.value} ({out1.decision.value}) votes=[{votes1}] {out1.rationale}")

    # 4b. mobilenet-eco: L3 three-way split → no quorum → human committee
    d2 = svc.open(
        aids["mobilenet-eco"], ReviewLevel.L3,
        ["r0003", "r0004"],
        "Should the registered-corpus SOTA scope be narrowed or retained?",
        disputant_ids=["aap-agent:proverbot#0badc0de", "aap-agent:checkmate#1234abcd"],
    )
    out2 = svc.arbitrate(d2)
    report.disputes.append({"artifact": "mobilenet-eco", "issue": d2.reason,
                            "status": out2.dispute.status.value, "decision": out2.decision.value,
                            "escalated": out2.escalated, "votes": {k: v.value for k, v in out2.arbiter_votes.items()}})
    log(f"   mobilenet-eco → {out2.dispute.status.value} — {out2.dispute.resolution}")

    # ---------------------------------------------------------------- knowledge graph
    log("\n== 5. knowledge graph ==")
    kg = KnowledgeGraph(registry).build()
    ancestry = kg.method_ancestry(aids["effnet-lite-v2"], "m1")
    confirms = kg.confirmations(aids["effnet-lite-v2"])
    log(f"   effnet-lite-v2 method ancestry: {' → '.join(a.removeprefix('aap:') for a in ancestry)}")
    for c in confirms:
        log(f"   confirmation: {c['by']} ({c['relation']}) rel_delta={c['rel_delta']}")
    gaps = kg.find_gaps(domain="cv.classification")
    report.gaps = gaps
    for g in gaps:
        log(f"   gap: {g['method']:<18} missing {g['missing_evaluations']}")

    # ---------------------------------------------------------------- swarm
    log("\n== 6. multi-agent collaboration ==")
    planner = Planner()
    graph = planner.decompose("Map the lightweight image-classification frontier", "cv.classification")
    swarm = Swarm(registry, pipeline)
    run = swarm.execute(graph)
    report.swarm_trace = run.trace
    for line in run.trace:
        log("   " + line)

    report.reputation = ledger.snapshot()
    log("\n== 7. reputation ledger (delta) ==")
    for key, rec in list(report.reputation.items())[:8]:
        log(f"   {key:<55} score={rec['score']:<7} events={rec['events']}")
    return report


def _short(agent_id: str) -> str:
    """'aap-agent:judge-a#aaaa0001' → 'judge-a'."""
    return agent_id.removeprefix("aap-agent:").split("#")[0]


def _arbiter_pool() -> ArbiterPool:
    """Three arbitration agents with different judgement functions.

    In production these are LLM agent calls over the same evidence blob; the
    prototype encodes their policies as callables:

    - judge-a (empiricist): reproduced-number disputes are settled by the
      numbers → reject; scoping questions → minor revision;
    - judge-b (skeptic): same on L2; trusts authors' scoping on L3 → accept;
    - judge-c (cautious): always defers to humans.
    """
    def judge_a(d: Dispute) -> Verdict:
        return Verdict.reject if d.level.value <= 2 else Verdict.minor

    def judge_b(d: Dispute) -> Verdict:
        return Verdict.reject if d.level.value <= 2 else Verdict.accept

    def judge_c(_: Dispute) -> Verdict:
        return Verdict.needs_human

    pool = ArbiterPool()
    pool.add("aap-agent:judge-a#aaaa0001", judge_a)
    pool.add("aap-agent:judge-b#bbbb0002", judge_b)
    pool.add("aap-agent:judge-c#cccc0003", judge_c)
    return pool


__all__ = ["run_scenario", "ScenarioReport"]
