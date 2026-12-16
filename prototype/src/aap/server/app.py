"""REST bindings for the AAP interaction layer.

The API is deliberately small and stateless-friendly so any agent (or human
with curl) can participate:

    GET  /                     — protocol banner
    GET  /artifacts            — list artifacts
    POST /artifacts            — submit an artifact (runs L1 immediately)
    GET  /artifacts/{aid}      — fetch one artifact envelope
    POST /search               — structured query (Query JSON)
    POST /verify/{aid}         — run L1/L2/L3 verification on demand
    GET  /reviews/{aid}        — stored review reports
    GET  /kg/gaps              — research gaps (knowledge graph)
    GET  /kg/confirmations/{aid}
    GET  /reputation           — reputation ledger snapshot
    POST /collab/plan          — decompose a goal into a task graph
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel as ApiModel

from ..citation.graph import KnowledgeGraph
from ..collab import Planner
from ..models import Artifact, Query, ReviewLevel
from ..registry import NotFoundError, Registry, RegistryError
from ..search import search
from ..trust import ReputationLedger, ReviewPipeline

DEFAULT_STORE = Path(os.environ.get("AAP_STORE", "./aap-store"))
AUTO_SEED = os.environ.get("AAP_SEED", "1") == "1"

app = FastAPI(title="Academic Agent Protocol", version="1.0.0",
              description="Agent-native scholarly communication protocol — reference server")

registry = Registry(DEFAULT_STORE)
ledger = ReputationLedger.load(DEFAULT_STORE / "reputation.json")
pipeline = ReviewPipeline(registry, ledger)


def _ensure_seeded() -> None:
    if AUTO_SEED and len(registry) == 0:
        from ..demo.seed import seed
        seed(registry)


_ensure_seeded()


class SubmitResponse(ApiModel):
    aid: str
    slug: str
    l1_verdict: str
    l1_checks: list[dict]


class VerifyRequest(ApiModel):
    level: int = 2  # 1 | 2 | 3


@app.get("/")
def root() -> dict:
    return {
        "protocol": "Academic Agent Protocol (AAP)",
        "version": "1.0",
        "artifacts": len(registry),
        "endpoints": sorted({"artifacts", "search", "verify/{aid}", "reviews/{aid}",
                             "kg/gaps", "kg/confirmations/{aid}", "reputation",
                             "collab/plan"}),
    }


@app.get("/artifacts")
def list_artifacts() -> list[dict]:
    return [{"aid": a.aid, "slug": a.slug, "title": a.title, "domain": a.domain,
             "version": a.version} for a in registry.all()]


@app.post("/artifacts", status_code=201)
def submit(artifact: Artifact) -> SubmitResponse:
    try:
        aid = registry.register(artifact)
    except RegistryError as e:
        raise HTTPException(400, str(e))
    art = registry.get(aid)
    l1 = pipeline.run_l1(art, reviewer_id="aap-agent:gate#l1auto")
    registry.add_review(l1)
    return SubmitResponse(aid=aid, slug=art.slug, l1_verdict=l1.verdict.value,
                          l1_checks=[c.model_dump(mode="json") for c in l1.checks])


@app.get("/artifacts/{aid}")
def get_artifact(aid: str) -> dict:
    try:
        return registry.get(aid).model_dump(mode="json")
    except NotFoundError:
        raise HTTPException(404, f"unknown artifact {aid}")


@app.post("/search")
def do_search(q: Query) -> dict:
    reports = _all_reviews()
    verified = {r.artifact_aid for r in reports if _is_l2_pass(r)}
    levels = {}
    for r in reports:
        if r.verdict.value in ("accept", "minor-revision"):
            levels[r.artifact_aid] = max(levels.get(r.artifact_aid, 0), r.level.value)
    res = search(registry, q, verified_aids=verified, verification_levels=levels)
    return {"hits": [{"aid": h.aid, "slug": h.artifact.slug, "title": h.artifact.title,
                      "matched_metrics": h.matched_metrics, "why": h.why} for h in res.hits]}


@app.post("/verify/{aid}")
def verify(aid: str, req: VerifyRequest) -> dict:
    try:
        art = registry.get(aid)
    except NotFoundError:
        raise HTTPException(404, f"unknown artifact {aid}")
    if req.level not in (1, 2, 3):
        raise HTTPException(422, "level must be 1, 2 or 3")
    report = {1: pipeline.run_l1, 2: pipeline.run_l2, 3: pipeline.run_l3}[req.level](
        art, reviewer_id="aap-agent:api-verifier#00000001")
    rid = registry.add_review(report)
    return {"report_id": rid, "verdict": report.verdict.value, "level": req.level,
            "checks": [c.model_dump(mode="json") for c in report.checks],
            "statement": report.statement}


def _all_reviews():
    out = []
    for art in registry.all():
        out.extend(registry.reviews_for(art.aid))
    return out


def _is_l2_pass(r) -> bool:
    return r.level is ReviewLevel.L2 and r.verdict.value == "accept"


@app.get("/reviews/{aid}")
def reviews(aid: str) -> list[dict]:
    return [r.model_dump(mode="json") for r in registry.reviews_for(aid)]


@app.get("/kg/gaps")
def gaps(domain: str | None = None) -> dict:
    kg = KnowledgeGraph(registry).build()
    return {"gaps": kg.find_gaps(domain=domain)}


@app.get("/kg/confirmations/{aid}")
def confirmations(aid: str) -> dict:
    try:
        kg = KnowledgeGraph(registry).build()
        return {"aid": aid, "confirmations": kg.confirmations(aid)}
    except NotFoundError:
        raise HTTPException(404, f"unknown artifact {aid}")


@app.get("/reputation")
def reputation() -> dict:
    return ledger.snapshot()


@app.post("/collab/plan")
def plan(goal: str, domain: str) -> dict:
    graph = Planner().decompose(goal, domain)
    return {"goal": graph.goal, "tasks": [
        {"id": t.id, "type": t.type.value, "goal": t.goal,
         "depends_on": t.depends_on, "capability": t.capability}
        for t in graph.tasks]}
