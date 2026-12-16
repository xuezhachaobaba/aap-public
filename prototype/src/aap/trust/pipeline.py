"""Layer 3 — Trust: the L1→L4 review pipeline.

Routing logic (normative, see spec §5):

- L1 fail  → reject immediately (malformed artifacts waste everyone's compute);
- L2 fail  → reject with evidence (irreproducible numbers);
- L3 fail  → minor-revision (overclaims are common and fixable);
- disputes → arbitration ladder → human committee (L4);
- L4       → human experts judge novelty/significance; never automated.

Reviewer agents' verdicts are aggregated with reputation weights when more
than one reviewer runs the same level.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from ..models import (
    Artifact,
    CheckStatus,
    ReviewLevel,
    ReviewReport,
    ReproResources,
    Verdict,
)
from ..registry import Registry
from ..trust.data_access import DataGrantLedger
from ..verify.comparison import check_l3
from ..verify.repro import check_l2
from ..verify.static_checks import check_l1
from .reputation import ReputationLedger


@dataclass
class PipelineResult:
    aid: str
    reports: list[ReviewReport] = field(default_factory=list)
    verdict: Verdict = Verdict.needs_human
    rationale: str = ""
    verified: bool = False  # L1+L2 pass (used by verified_only search)
    evidence: dict = field(default_factory=dict)

    @property
    def max_level_passed(self) -> int:
        passed = [r.level.value for r in self.reports
                  if r.verdict in (Verdict.accept, Verdict.minor)]
        return max(passed, default=0)


class ReviewPipeline:
    def __init__(self, registry: Registry, ledger: ReputationLedger,
                 grants: DataGrantLedger | None = None):
        self.registry = registry
        self.ledger = ledger
        self.grants = grants

    # ---- level executors -------------------------------------------------

    def run_l1(self, artifact: Artifact, reviewer_id: str) -> ReviewReport:
        checks = check_l1(artifact, self.registry)
        verdict = _verdict_from_checks(checks, fail_is=Verdict.reject)
        return self._finalize(artifact, ReviewLevel.L1, reviewer_id, checks, verdict,
                              "static well-formedness")

    def run_l2(self, artifact: Artifact, reviewer_id: str) -> ReviewReport:
        checks, evidence = check_l2(artifact, self.registry,
                                    grants=self.grants, verifier_id=reviewer_id)
        verdict = l2_verdict(checks)
        report = self._finalize(artifact, ReviewLevel.L2, reviewer_id, checks, verdict,
                                "reproduction contract")
        report.statement += " evidence=" + _compact(evidence)
        # reputation feedback: did the reviewer's run match the artifact?
        # A reviewer is rewarded for a correct outcome, including a correct rejection;
        # the artifact verdict alone is not a proxy for reviewer correctness.
        review_success = verdict in (Verdict.accept, Verdict.reject)
        self.ledger.record_event(reviewer_id, "reproduction", success=review_success)
        return report

    def run_l3(self, artifact: Artifact, reviewer_id: str) -> ReviewReport:
        checks, evidence = check_l3(artifact, self.registry)
        # L3 failures are overclaims → fixable → minor revision
        verdict = _verdict_from_checks(checks, fail_is=Verdict.minor)
        report = self._finalize(artifact, ReviewLevel.L3, reviewer_id, checks, verdict,
                                "corpus comparison")
        report.statement += " evidence=" + _compact(evidence)
        return report

    # ---- orchestration -----------------------------------------------------

    def review(self, artifact: Artifact, reviewer_ids: dict[int, list[str]] | None = None,
               max_level: int = 3) -> PipelineResult:
        """Run L1→max_level for one artifact. ``reviewer_ids`` maps level → reviewers."""
        reviewer_ids = reviewer_ids or {}
        result = PipelineResult(aid=artifact.aid)

        for level in (1, 2, 3)[:max_level]:
            runners = reviewer_ids.get(level) or [f"aap-agent:auto-reviewer"]
            reports = []
            for rid in runners:
                report = {1: self.run_l1, 2: self.run_l2, 3: self.run_l3}[level](artifact, rid)
                reports.append(report)
            merged = self._aggregate(artifact, ReviewLevel(level), reports)
            if _route_level(result, merged):
                return result
        return _finish_review(result)

    def review_private(self, artifact: Artifact, reviewer_id: str, *,
                       capacity: ReproResources | None = None,
                       timeout_s: float | None = None,
                       evidence_dir: Path | None = None) -> PipelineResult:
        """Evaluate L1–L3 without shared reviews or any reputation events.

        Full L2 evidence belongs to the caller's private report envelope. The
        ordinary review()/run_l2() retain their existing publication semantics.
        """
        result = PipelineResult(aid=artifact.aid)
        for level in (ReviewLevel.L1, ReviewLevel.L2, ReviewLevel.L3):
            if level is ReviewLevel.L1:
                report = self.run_l1(artifact, reviewer_id)
            elif level is ReviewLevel.L2:
                checks, evidence = check_l2(
                    artifact, self.registry, grants=self.grants, verifier_id=reviewer_id,
                    capacity=capacity, timeout_s=timeout_s, evidence_dir=evidence_dir,
                )
                result.evidence["L2"] = evidence
                report = self._finalize(artifact, level, reviewer_id, checks,
                                        l2_verdict(checks), "reproduction contract")
            else:
                checks, evidence = check_l3(artifact, self.registry)
                result.evidence["L3"] = evidence
                report = self._finalize(artifact, level, reviewer_id, checks,
                                        _verdict_from_checks(checks, fail_is=Verdict.minor),
                                        "corpus comparison")
            if _route_level(result, report):
                return result
        return _finish_review(result)

    # ---- aggregation -------------------------------------------------------

    def _aggregate(self, artifact: Artifact, level: ReviewLevel,
                   reports: list[ReviewReport]) -> ReviewReport:
        if len(reports) == 1:
            out = reports[0]
        else:
            # reputation-weighted vote on verdicts
            weights = {
                r.reviewer_id: 0.1 + self.ledger.score(r.reviewer_id, f"review.l{level.value}")
                for r in reports
            }
            tally: dict[Verdict, float] = {}
            for r in reports:
                tally[r.verdict] = tally.get(r.verdict, 0.0) + weights[r.reviewer_id]
            winner = max(tally, key=lambda v: tally[v])
            score = sum(r.score or 0.5 for r in reports) / len(reports)
            out = ReviewReport(
                artifact_aid=artifact.aid, level=level,
                reviewer_id="+".join(sorted(r.reviewer_id for r in reports)),
                verdict=winner, checks=reports[0].checks, score=round(score, 3),
                statement=f"weighted vote {tally}",
            )
        rid = self.registry.add_review(out)
        out.statement = f"[{rid}] " + out.statement
        return out

    def _finalize(self, artifact: Artifact, level: ReviewLevel, reviewer_id: str,
                  checks, verdict: Verdict, kind: str) -> ReviewReport:
        n_pass = sum(c.status is CheckStatus.pass_ for c in checks)
        return ReviewReport(
            artifact_aid=artifact.aid,
            level=level,
            reviewer_id=reviewer_id,
            verdict=verdict,
            checks=checks,
            score=round(n_pass / max(len(checks), 1), 3),
            confidence=0.95 if level in (ReviewLevel.L1, ReviewLevel.L2) else 0.7,
            statement=f"L{level.value} {kind}",
        )


VERDICT_ORDER = {Verdict.accept: 0, Verdict.minor: 1, Verdict.needs_human: 2, Verdict.reject: 3}


def _route_level(result: PipelineResult, report: ReviewReport) -> bool:
    """Share conservative exits; callers retain control of publication side effects."""
    result.reports.append(report)
    if report.verdict is Verdict.reject:
        result.verdict = Verdict.reject
        result.rationale = f"L{report.level.value} failed: " + "; ".join(
            f"{check.name}({check.detail})" for check in report.failed_checks)
        return True
    if report.verdict is Verdict.needs_human:
        result.verdict = Verdict.needs_human
        details = "; ".join(f"{check.name}({check.detail})" for check in report.checks
                            if check.status in (CheckStatus.skipped, CheckStatus.unsupported))
        result.rationale = f"L{report.level.value} escalated" + (f": {details}" if details else "")
        return True
    return False


def _finish_review(result: PipelineResult) -> PipelineResult:
    result.verified = any(report.level is ReviewLevel.L2 and report.verdict is Verdict.accept
                          for report in result.reports)
    minors = [report for report in result.reports if report.verdict is Verdict.minor]
    if minors:
        result.verdict = Verdict.minor
        result.rationale = "; ".join(
            f"L{report.level.value}: " + ", ".join(check.name for check in report.checks
                                                  if check.status in (CheckStatus.fail, CheckStatus.warn))
            for report in minors)
    else:
        result.verdict = Verdict.needs_human
        result.rationale = "passed automated levels; queued for L4 human triage"
    return result


def _verdict_from_checks(checks, *, fail_is: Verdict) -> Verdict:
    if any(c.status is CheckStatus.fail for c in checks):
        return fail_is
    if not checks or any(c.status is CheckStatus.unsupported for c in checks):
        return Verdict.needs_human
    if any(c.status is CheckStatus.warn for c in checks):
        return Verdict.minor
    if all(c.status is CheckStatus.skipped for c in checks):
        return Verdict.needs_human
    return Verdict.accept


def l2_verdict(checks) -> Verdict:
    """The shared L2 policy, including required skipped/unsupported escalation."""
    verdict = _verdict_from_checks(checks, fail_is=Verdict.reject)
    if any(c.status in (CheckStatus.skipped, CheckStatus.unsupported) for c in checks):
        return Verdict.needs_human
    return verdict


def _compact(evidence: dict) -> str:
    import json
    return json.dumps(evidence, sort_keys=True, default=str)[:400]


__all__ = ["PipelineResult", "ReviewPipeline", "VERDICT_ORDER"]
