"""Layer 3 — Trust: the dispute arbitration ladder.

When reviewers disagree on the same (artifact, level):

1. re-run the check with ``k`` arbiters whose reputation for that activity is
   strictly higher than the mean of the disputants;
2. if the arbiters still disagree → escalate to the human committee queue
   (L4); the protocol *never* lets agents close a dispute they cannot close.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..models import Dispute, DisputeStatus, ReviewLevel, Verdict
from .reputation import ReputationLedger


@dataclass
class ArbitrationOutcome:
    dispute: Dispute
    decision: Verdict
    rationale: str = ""
    escalated: bool = False
    arbiter_votes: dict[str, Verdict] = field(default_factory=dict)


@dataclass
class ArbiterPool:
    """Known arbitration-capable agents with their verdict functions."""

    # arbiter_id -> callable(reports) -> Verdict  (in production: an agent call)
    arbiters: dict[str, object] = field(default_factory=dict)

    def add(self, arbiter_id: str, fn) -> None:
        self.arbiters[arbiter_id] = fn


class ArbitrationService:
    def __init__(self, ledger: ReputationLedger, pool: ArbiterPool | None = None,
                 k: int = 3, quorum: float = 0.66):
        self.ledger = ledger
        self.pool = pool or ArbiterPool()
        self.k = k
        self.quorum = quorum

    def open(self, aid: str, level: ReviewLevel, report_ids: list[str], reason: str,
             disputant_ids: list[str] | None = None) -> Dispute:
        """Create a dispute with report references and reviewer identities.

        ``report_ids`` identify the evidence records; ``disputant_ids`` identify
        the reviewers whose activity reputation determines arbiter eligibility.
        The latter is optional when opening a legacy record, but arbitration
        escalates to humans when reviewer identities are unavailable.
        """
        return Dispute(
            artifact_aid=aid,
            level=level,
            report_ids=report_ids,
            disputant_ids=disputant_ids or [],
            reason=reason,
        )

    def arbitrate(self, dispute: Dispute) -> ArbitrationOutcome:
        dispute.status = DisputeStatus.arbitrating
        activity = f"review.l{dispute.level.value}"

        # Report IDs are evidence references, not agent identities.
        if not dispute.disputant_ids:
            dispute.status = DisputeStatus.escalated_human
            dispute.resolution = "disputant identities unavailable; queued for human committee"
            return ArbitrationOutcome(dispute, Verdict.needs_human,
                                      "disputant identities unavailable", True, {})
        disputant_scores = [self.ledger.score(rid, activity) for rid in dispute.disputant_ids]
        baseline = sum(disputant_scores) / len(disputant_scores)
        ranked = sorted(
            ((aid, fn) for aid, fn in self.pool.arbiters.items()
             if self.ledger.score(aid, activity) > baseline),
            key=lambda kv: -self.ledger.score(kv[0], activity),
        )
        chosen = [aid for aid, _ in ranked[: self.k]]
        dispute.arbiter_ids = chosen
        if len(chosen) < self.k:
            dispute.status = DisputeStatus.escalated_human
            dispute.resolution = (f"only {len(chosen)} eligible arbiters; "
                                  "queued for human committee")
            return ArbitrationOutcome(dispute, Verdict.needs_human,
                                      "insufficient eligible arbiters", True, {})

        votes: dict[str, Verdict] = {}
        for aid in chosen:
            votes[aid] = self.pool.arbiters[aid](dispute)  # type: ignore[call-arg]

        tally: dict[Verdict, float] = {}
        for aid, v in votes.items():
            tally[v] = tally.get(v, 0.0) + self.ledger.score(aid, activity)
        total = sum(tally.values()) or 1.0
        winner, weight = max(tally.items(), key=lambda kv: kv[1])

        if weight / total >= self.quorum:
            dispute.status = DisputeStatus.resolved_agent
            dispute.resolution = f"{winner.value} by {list(tally)} weighted { {v.value: round(w, 3) for v, w in tally.items()} }"
            for aid, v in votes.items():
                self.ledger.record_event(aid, "arbitration",
                                         success=(v is winner), weight=0.5)
            return ArbitrationOutcome(dispute, winner,
                                      f"quorum reached ({weight / total:.0%})", False, votes)

        dispute.status = DisputeStatus.escalated_human
        dispute.resolution = "no quorum among top arbiters; queued for human committee"
        for aid, v in votes.items():
            self.ledger.record_event(aid, "arbitration", success=False, weight=0.2)
        return ArbitrationOutcome(dispute, Verdict.needs_human,
                                  "escalated to human committee", True, votes)


__all__ = ["ArbiterPool", "ArbitrationService", "ArbitrationOutcome"]
