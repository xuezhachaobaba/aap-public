"""Layer 4 — Collaboration: the task graph.

A research goal is decomposed into typed tasks with explicit dependencies.
Each task declares the *capability* an agent needs to execute it, so
assignment is a capability + reputation match rather than a hardcoded role.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from ..models import AgentIdentity

_counter = itertools.count(1)


class TaskType(str, Enum):
    survey = "literature-survey"
    experiment = "experiment"
    analysis = "analysis"
    verification = "verification"
    composition = "composition"
    human_review = "human-review"


class TaskStatus(str, Enum):
    pending = "pending"
    assigned = "assigned"
    running = "running"
    done = "done"
    failed = "failed"
    blocked = "blocked"


@dataclass
class Task:
    type: TaskType
    goal: str
    inputs: dict[str, Any] = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: f"t{next(_counter):02d}")
    status: TaskStatus = TaskStatus.pending
    assignee: str | None = None
    outputs: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def capability(self) -> str:
        return {
            TaskType.survey: "survey",
            TaskType.experiment: "experiment",
            TaskType.analysis: "analysis",
            TaskType.verification: "reproduction",
            TaskType.composition: "composition",
            TaskType.human_review: "review.l4",
        }[self.type]


@dataclass
class TaskGraph:
    goal: str
    tasks: list[Task] = field(default_factory=list)

    def add(self, task: Task) -> Task:
        self.tasks.append(task)
        return task

    def by_id(self, tid: str) -> Task | None:
        return next((t for t in self.tasks if t.id == tid), None)

    def ready(self) -> list[Task]:
        done_ids = {t.id for t in self.tasks if t.status is TaskStatus.done}
        return [
            t for t in self.tasks
            if t.status is TaskStatus.pending
            and all(d in done_ids for d in t.depends_on)
        ]

    def frontier_status(self) -> str:
        counts: dict[TaskStatus, int] = {}
        for t in self.tasks:
            counts[t.status] = counts.get(t.status, 0) + 1
        return ", ".join(f"{s.value}={n}" for s, n in sorted(counts.items(), key=lambda kv: kv[0].value))


class Planner:
    """Template-based decomposition.

    The "propose + verify + compose" template mirrors how a small lab attacks
    a bounded question; richer planners are drop-in compatible because the
    graph only requires typed tasks + capabilities.
    """

    def decompose(self, goal: str, domain: str) -> TaskGraph:
        g = TaskGraph(goal=goal)
        # explicit ids keep the graph stable regardless of other Planner instances
        t_survey = g.add(Task(id="t1", type=TaskType.survey,
                              goal=f"survey existing artifacts in {domain}",
                              inputs={"domain": domain}))
        t_verify = g.add(Task(id="t2", type=TaskType.verification,
                              goal="verify reproducibility of surveyed artifacts",
                              depends_on=[t_survey.id],
                              inputs={"from": t_survey.id}))
        t_analyze = g.add(Task(id="t3", type=TaskType.analysis,
                               goal="build knowledge graph and detect research gaps",
                               depends_on=[t_survey.id],
                               inputs={"domain": domain}))
        t_compose = g.add(Task(id="t4", type=TaskType.composition,
                               goal="propose a gap-filling experiment as a new AAP artifact",
                               depends_on=[t_verify.id, t_analyze.id],
                               inputs={"from_analysis": t_analyze.id, "from_verification": t_verify.id}))
        g.add(Task(id="t5", type=TaskType.human_review,
                   goal="human expert triage of the proposal (novelty/significance)",
                   depends_on=[t_compose.id], inputs={"from": t_compose.id}))
        return g


def assign(task: Task, agents: list[AgentIdentity], score_fn) -> AgentIdentity | None:
    """Capability-filtered, reputation-ranked assignment."""
    candidates = [a for a in agents if task.capability in a.capabilities]
    if not candidates:
        return None
    return max(candidates, key=lambda a: score_fn(a))


__all__ = ["Planner", "Task", "TaskGraph", "TaskStatus", "TaskType", "assign"]
