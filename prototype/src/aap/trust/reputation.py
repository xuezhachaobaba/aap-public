"""Layer 3 — Trust: the reputation ledger.

Each ``(agent_id, activity)`` pair carries a Beta(α, β) posterior over
"does this agent do this activity correctly".  The posterior mean is the
reputation score in [0, 1]; the posterior mass (α + β) gives confidence, so a
new agent starts neutral (~0.5) and moves slowly — cheap to reason about and
impossible to game with one lucky run.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

# Beta prior: pseudo-counts of 2 successes / 2 failures → start at 0.5 with
# enough mass that a single event cannot swing the score wildly.
PRIOR_ALPHA = 2.0
PRIOR_BETA = 2.0


@dataclass
class AgentRecord:
    alpha: float = PRIOR_ALPHA
    beta: float = PRIOR_BETA
    events: int = 0

    @property
    def score(self) -> float:
        return self.alpha / (self.alpha + self.beta)

    @property
    def confidence(self) -> float:
        """Posterior mass, normalized; 0 → brand new, 1 → long history."""
        return min(1.0, (self.alpha + self.beta - PRIOR_ALPHA - PRIOR_BETA) / 50.0)

    def record(self, success: bool, weight: float = 1.0) -> None:
        if success:
            self.alpha += weight
        else:
            self.beta += weight
        self.events += 1


@dataclass
class ReputationLedger:
    """File-persisted map of (agent_id, activity) → Beta record."""

    store_path: Path | None = None
    _records: dict[str, AgentRecord] = field(default_factory=dict)

    @staticmethod
    def _key(agent_id: str, activity: str) -> str:
        return f"{agent_id}|{activity}"

    def record_event(self, agent_id: str, activity: str, success: bool, weight: float = 1.0) -> AgentRecord:
        rec = self._records.setdefault(self._key(agent_id, activity), AgentRecord())
        rec.record(success, weight)
        self._flush()
        return rec

    def score(self, agent_id: str, activity: str) -> float:
        rec = self._records.get(self._key(agent_id, activity))
        return rec.score if rec else 0.5

    def confidence(self, agent_id: str, activity: str) -> float:
        rec = self._records.get(self._key(agent_id, activity))
        return rec.confidence if rec else 0.0

    def snapshot(self) -> dict[str, dict]:
        return {
            k: {"score": round(r.score, 4), "confidence": round(r.confidence, 3),
                "events": r.events, "alpha": r.alpha, "beta": r.beta}
            for k, r in sorted(self._records.items())
        }

    def ranking(self, activity: str, top: int = 10) -> list[tuple[str, float]]:
        rows = [(k.split("|")[0], r.score) for k, r in self._records.items() if k.endswith(f"|{activity}")]
        rows.sort(key=lambda x: -x[1])
        return rows[:top]

    # ---- persistence ----------------------------------------------------

    def _flush(self) -> None:
        if self.store_path is None:
            return
        data = {k: {"alpha": r.alpha, "beta": r.beta, "events": r.events}
                for k, r in self._records.items()}
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.store_path.write_text(json.dumps(data, indent=2))

    @classmethod
    def load(cls, store_path: str | Path) -> "ReputationLedger":
        p = Path(store_path)
        ledger = cls(store_path=p)
        if p.exists():
            data = json.loads(p.read_text())
            for k, v in data.items():
                ledger._records[k] = AgentRecord(alpha=v["alpha"], beta=v["beta"], events=v["events"])
        return ledger


__all__ = ["AgentRecord", "ReputationLedger", "PRIOR_ALPHA", "PRIOR_BETA"]
