"""Layer 4 — Collaboration: a swarm executor that does real work.

Each agent role maps to actual AAP subsystem calls (search, verification
pipeline, knowledge graph), so the collaboration demo exercises the same
machinery an external agent would use over the API.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..citation.graph import KnowledgeGraph
from ..models import AgentIdentity, AgentKind, Artifact, Query
from ..registry import Registry
from ..search import search
from ..trust.pipeline import ReviewPipeline
from .tasks import Task, TaskGraph, TaskStatus, TaskType


def default_swarm() -> list[AgentIdentity]:
    return [
        AgentIdentity(name="Scout", kind=AgentKind.researcher, capabilities=["survey"],
                      organization="AAP-lab"),
        AgentIdentity(name="Prover", kind=AgentKind.reproducer, capabilities=["reproduction"]),
        AgentIdentity(name="Sage", kind=AgentKind.researcher, capabilities=["analysis"]),
        AgentIdentity(name="Maker", kind=AgentKind.researcher, capabilities=["composition"]),
        AgentIdentity(name="Prof-X", kind=AgentKind.human_expert,
                      capabilities=["review.l4"], organization="university"),
    ]


@dataclass
class SwarmRun:
    graph: TaskGraph
    trace: list[str] = field(default_factory=list)
    outputs: dict[str, Any] = field(default_factory=dict)

    def log(self, msg: str) -> None:
        self.trace.append(msg)


class Swarm:
    """Executes a task graph with capability-matched agents."""

    def __init__(self, registry: Registry, pipeline: ReviewPipeline,
                 agents: list[AgentIdentity] | None = None):
        self.registry = registry
        self.pipeline = pipeline
        self.agents = agents or default_swarm()

    def _agent_for(self, task: Task) -> AgentIdentity | None:
        return next((a for a in self.agents if task.capability in a.capabilities), None)

    def execute(self, graph: TaskGraph) -> SwarmRun:
        run = SwarmRun(graph=graph)
        for _ in range(64):  # scheduling bound
            ready = graph.ready()
            if not ready:
                break
            for task in ready:
                agent = self._agent_for(task)
                if agent is None:
                    task.status = TaskStatus.blocked
                    run.log(f"{task.id} BLOCKED (no agent with '{task.capability}')")
                    continue
                task.assignee = agent.agent_id
                task.status = TaskStatus.running
                run.log(f"{task.id} → {agent.name} ({task.type.value})")
                try:
                    task.outputs = self._execute(task, graph, run)
                    task.status = TaskStatus.done
                    run.log(f"{task.id} DONE")
                except Exception as e:  # noqa: BLE001 — swarm must not die mid-graph
                    task.status = TaskStatus.failed
                    task.outputs = {"error": str(e)}
                    run.log(f"{task.id} FAILED: {e}")
        return run

    # ---- role implementations (each calls a real AAP subsystem) -------------

    def _execute(self, task: Task, graph: TaskGraph, run: SwarmRun) -> dict[str, Any]:
        return {
            TaskType.survey: self._survey,
            TaskType.verification: self._verify,
            TaskType.analysis: self._analyze,
            TaskType.composition: self._compose,
            TaskType.human_review: self._human_review,
            TaskType.experiment: self._experiment,
        }[task.type](task, graph, run)

    def _survey(self, task: Task, graph: TaskGraph, run: SwarmRun) -> dict[str, Any]:
        result = search(self.registry, Query(domain=task.inputs.get("domain", ""), limit=100))
        table = {}
        for hit in result.hits:
            for m in hit.artifact.all_metrics():
                table.setdefault(f"{m.benchmark}/{m.metric}", {})[hit.artifact.slug] = m.value
        run.log(f"  surveyed {len(result.hits)} artifact(s), {len(table)} metric column(s)")
        return {"aids": result.aids(), "comparison": table}

    def _verify(self, task: Task, graph: TaskGraph, run: SwarmRun) -> dict[str, Any]:
        survey_task = graph.by_id(task.inputs.get("from", ""))
        aids = (survey_task.outputs or {}).get("aids", []) if survey_task else []
        outcomes = {}
        for aid in aids:
            res = self.pipeline.review(self.registry.get(aid), max_level=2)
            outcomes[aid] = {"verdict": res.verdict.value, "verified": res.verified}
        n_ok = sum(1 for o in outcomes.values() if o["verified"])
        run.log(f"  L2 verified {n_ok}/{len(aids)} artifact(s)")
        return {"outcomes": outcomes, "trusted_aids": [a for a, o in outcomes.items() if o["verified"]]}

    def _analyze(self, task: Task, graph: TaskGraph, run: SwarmRun) -> dict[str, Any]:
        kg = KnowledgeGraph(self.registry).build()
        gaps = kg.find_gaps(domain=task.inputs.get("domain"))
        run.log(f"  detected {len(gaps)} research gap(s)")
        return {"gaps": gaps, "edges": len(kg.edges)}

    def _compose(self, task: Task, graph: TaskGraph, run: SwarmRun) -> dict[str, Any]:
        analysis = graph.by_id(task.inputs["from_analysis"]).outputs
        gaps: list[dict] = analysis.get("gaps", [])
        verify_task = graph.by_id(task.inputs.get("from_verification", ""))
        trusted_slugs = set()
        if verify_task and verify_task.outputs:
            trusted_aids = set(verify_task.outputs.get("trusted_aids", []))
            trusted_slugs = {self.registry.get(a).slug for a in trusted_aids}
        # prefer gaps on artifacts that survived L2 — proposing experiments on
        # unverifiable work amplifies noise
        ranked = sorted(gaps, key=lambda g: (g["method"] not in trusted_slugs,
                                             -len(g["missing_evaluations"])))
        if not ranked:
            run.log("  no gaps to fill; proposing replication study instead")
            proposal = {"kind": "replication", "rationale": "corpus already dense"}
            return {"proposal": proposal, "submitted": False}
        top = ranked[0]
        proposal = {
            "kind": "gap-filling-evaluation",
            "method": top["method"],
            "missing": top["missing_evaluations"][:3],
            "rationale": f"{top['method']} lacks evaluations on "
                         f"{', '.join(top['missing_evaluations'][:3])}"
                         + (" (L2-verified method)" if top["method"] in trusted_slugs else ""),
        }
        run.log(f"  proposal: evaluate {proposal['method']} on {proposal['missing']}")
        return {"proposal": proposal, "submitted": True}

    def _human_review(self, task: Task, graph: TaskGraph, run: SwarmRun) -> dict[str, Any]:
        compose = graph.by_id(task.inputs.get("from", ""))
        outs = compose.outputs or {}
        proposal = outs.get("proposal", {})
        decision = "approve" if outs.get("submitted") else "reject"
        run.log(f"  human triage: {decision} — {proposal.get('rationale', '')}")
        return {"decision": decision, "proposal": proposal}

    def _experiment(self, task: Task, graph: TaskGraph, run: SwarmRun) -> dict[str, Any]:
        run.log("  (experiment execution requires external compute; queued)")
        return {"status": "deferred-to-compute-plane"}


__all__ = ["Swarm", "SwarmRun", "default_swarm"]
