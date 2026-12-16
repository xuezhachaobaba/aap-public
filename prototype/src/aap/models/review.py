"""Layer 3 — Trust: review reports and dispute records."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import Field

from .artifact import StrictModel


class ReviewLevel(int, Enum):
    L1 = 1  # static checks: schema, assets, completeness
    L2 = 2  # reproduction: run the repro contract, compare numbers
    L3 = 3  # comparison: check claims against the peer corpus
    L4 = 4  # human: novelty, significance, taste


class CheckStatus(str, Enum):
    pass_ = "pass"
    warn = "warn"
    fail = "fail"
    skipped = "skipped"
    unsupported = "unsupported"


class Verdict(str, Enum):
    accept = "accept"
    minor = "minor-revision"       # fixable automatically / by author
    reject = "reject"
    needs_human = "needs-human"    # escalate to L4


class CheckResult(StrictModel):
    name: str
    status: CheckStatus
    detail: str = ""


class ReviewReport(StrictModel):
    """One reviewer's report on one artifact at one level."""

    artifact_aid: str
    level: ReviewLevel
    reviewer_id: str
    verdict: Verdict
    checks: list[CheckResult] = Field(default_factory=list)
    score: float | None = Field(default=None, ge=0.0, le=1.0)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    statement: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def failed_checks(self) -> list[CheckResult]:
        return [c for c in self.checks if c.status is CheckStatus.fail]

    def status_of(self, name: str) -> CheckStatus | None:
        return next((c.status for c in self.checks if c.name == name), None)


class DisputeStatus(str, Enum):
    open = "open"
    arbitrating = "arbitrating"
    resolved_agent = "resolved-by-arbiter"
    escalated_human = "escalated-to-human"
    closed = "closed"


class Dispute(StrictModel):
    """A disagreement between reviewers about the same artifact + level."""

    artifact_aid: str
    level: ReviewLevel
    report_ids: list[str] = Field(default_factory=list)
    disputant_ids: list[str] = Field(default_factory=list)
    reason: str
    status: DisputeStatus = DisputeStatus.open
    resolution: str | None = None
    arbiter_ids: list[str] = Field(default_factory=list)


__all__ = ["CheckResult", "CheckStatus", "Dispute", "DisputeStatus",
           "ReviewLevel", "ReviewReport", "Verdict"]
