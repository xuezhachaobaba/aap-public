"""Controlled publication, discovery, verification and separately approved feedback.

Single writer, explicit role inputs and self-declared identities; no scientific
truth assessment or automatic attestation to artifact reliability.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, StrictBool, ValidationError

from .feedback import HumanAttestationDecision, ReportPublicationAuthorization, ReportSection, ReportSharing
from .ids import canonical_json
from .models import Artifact, DatasetAvailability, PrincipalRef, Query
from .models.artifact import StrictModel
from .registry import Registry
from .search import search
from .trust.attestation import ArtifactReputationLedger
from .trust.data_access import DataGrantLedger
from .trust.reputation import ReputationLedger
from .verification import ExecutionLimits, PrivateVerifications, VerificationAuthorization, VerificationInput, principal_key


class AuthorMaterial(StrictModel):
    """Fields supplied by the author, not a consumer's reconstruction of a paper.

    ``fields`` uses the existing Artifact vocabulary. Missing fields remain
    missing. Inline bytes are supplied separately, just as in Registry.
    """

    provided_by: PrincipalRef
    source: str = Field(min_length=1)
    fields: dict[str, Any]
    inline_contents: dict[str, str] = Field(default_factory=dict)


class AuthorConfirmation(StrictModel):
    by: PrincipalRef
    confirmed: StrictBool


class ExchangeScenario(StrictModel):
    """Explicit scripted inputs, not inferred human intent or identity proof.

    Completion replaces only the named top-level artifact fields. Lists and
    nested objects must be supplied in full by the author.
    """

    material: AuthorMaterial
    author_completion: dict[str, Any] = Field(default_factory=dict)
    inline_completion: dict[str, str] = Field(default_factory=dict)
    confirmation: AuthorConfirmation | None = None
    owner: PrincipalRef
    interest: Query
    decision: Literal["decline", "follow"] | None = None
    verification: VerificationInput | None = None


class Draft(StrictModel):
    draft_id: str
    material: AuthorMaterial
    gaps: list[dict[str, str]]


def _principal_key(principal: PrincipalRef) -> str:
    return principal.orcid or principal.name.strip()


def _material_gaps(material: AuthorMaterial) -> list[dict[str, str]]:
    gaps: list[dict[str, str]] = []
    if material.fields.get("evidence_provenance", "submission") != "submission":
        gaps.append({"field": "evidence_provenance",
                     "reason": "author publication requires submission provenance"})
    try:
        artifact = Artifact.model_validate(material.fields)
    except ValidationError as exc:
        gaps.extend({"field": ".".join(map(str, error["loc"])) or "artifact",
                     "reason": error["msg"]}
                    for error in exc.errors(include_input=False, include_url=False))
        return gaps

    author_keys = {
        _principal_key(actor.principal) if actor.principal else actor.orcid or actor.name.strip()
        for actor in artifact.authors if actor.kind == "human" or actor.principal is not None
    }
    if not _principal_key(material.provided_by) or _principal_key(material.provided_by) not in author_keys:
        gaps.append({"field": "authors",
                     "reason": "provider must self-declare an author/principal association; identity is not verified"})
    inline_assets = {asset.id: asset for asset in artifact.assets if asset.uri.startswith("inline:")}
    for asset_id, asset in inline_assets.items():
        content = material.inline_contents.get(asset_id)
        if content is None:
            reason = "inline content was not supplied"
        elif hashlib.sha256(content.encode()).hexdigest().lower() != (asset.sha256 or "").lower():
            reason = "supplied inline content does not match its declared SHA-256"
        else:
            continue
        gaps.append({"field": f"inline_contents.{asset_id}", "reason": reason})
    for asset_id in material.inline_contents.keys() - inline_assets.keys():
        gaps.append({"field": f"inline_contents.{asset_id}", "reason": "not a declared inline asset"})
    return gaps


class ExchangeWorkflow:
    """A resumable controlled workspace, separate from any existing user store.

    A fresh workspace must be empty; an owned workspace can be reopened without
    resetting its registry. Drafts and scripted role actions live in record.json,
    outside the formal registry. Callers treat returned records as snapshots.
    """

    def __init__(self, workspace: str | Path, *, reputation: ArtifactReputationLedger | None = None,
                 grants: DataGrantLedger | None = None):
        self.reputation = reputation if reputation is not None else ArtifactReputationLedger(ReputationLedger())
        self._reputation_source = "caller-provided in-memory ledger" if reputation is not None else "empty scenario ledger"
        self.workspace = Path(workspace)
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.record_path = self.workspace / "record.json"
        if self.record_path.exists():
            self._state = json.loads(self.record_path.read_text(encoding="utf-8"))
            if self._state.get("schema") != "aap-exchange-workflow/1":
                raise ValueError("workspace is not an AAP exchange workflow")
        else:
            if any(self.workspace.iterdir()):
                raise ValueError("workflow requires an empty or existing workflow workspace")
            self._state = {
                "schema": "aap-exchange-workflow/1",
                "simulation": {
                    "identity": "self-declared; no real identity verification",
                    "human_actions": "explicit scripted inputs",
                    "recommendation": "explicit Query rules; no learned interests or continuous push",
                },
                "drafts": {},
                "attention": [],
                "steps": [],
            }
        self.registry = Registry(self.workspace / "registry")
        self._grants = grants if grants is not None else DataGrantLedger(self.workspace / "private")
        self._verification = PrivateVerifications(self.workspace / "private", self.registry, grants=self._grants)
        self._sharing = ReportSharing(self._verification, self._state, self.reputation)
        self._persist()

    def _persist(self) -> None:
        self.record_path.write_text(
            json.dumps(self.record(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def _event(self, kind: str, **details: Any) -> None:
        self._state["steps"].append({
            "step": len(self._state["steps"]) + 1,
            "at": datetime.now(timezone.utc).isoformat(),
            "kind": kind,
            **deepcopy(details),
        })
        self._persist()

    def prepare(self, material: AuthorMaterial) -> Draft:
        """Map only supplied fields; model errors become explicit draft gaps."""
        material = AuthorMaterial.model_validate(material.model_dump(mode="json"))
        gaps = _material_gaps(material)
        draft_id = hashlib.sha256(canonical_json(material.model_dump(mode="json")).encode()).hexdigest()
        draft = Draft(draft_id=draft_id, material=material, gaps=gaps)
        self._state["drafts"][draft_id] = draft.model_dump(mode="json")
        self._event("draft-prepared", draft_id=draft_id, gaps=gaps)
        return draft

    def publish(self, draft_id: str, *, confirmed: bool, by: PrincipalRef) -> dict[str, Any]:
        """Only an explicit confirmation can place a valid draft in Registry."""
        draft = Draft.model_validate(self._state["drafts"][draft_id])
        result: dict[str, Any]
        if confirmed is not True:
            result = {"status": "awaiting-confirmation", "draft_id": draft_id}
        elif _principal_key(by) != _principal_key(draft.material.provided_by):
            result = {"status": "blocked", "draft_id": draft_id,
                      "gaps": [{"field": "confirmation.by",
                                "reason": "confirmation must come from the self-declared provider"}]}
        elif draft.gaps:
            result = {"status": "blocked", "draft_id": draft_id, "gaps": draft.gaps}
        else:
            artifact = Artifact.model_validate(draft.material.fields)
            aid = self.registry.register(artifact)
            for asset_id, content in draft.material.inline_contents.items():
                self.registry.put_asset_content(aid, asset_id, content)
            result = {"status": "published", "draft_id": draft_id, "aid": aid}
        self._event("author-confirmation", by=by.model_dump(mode="json"),
                    confirmed=confirmed, result=result)
        return result

    def discover(self, owner: PrincipalRef, interest: Query) -> list[dict[str, Any]]:
        """Discover formal artifacts through the real structured query evaluator."""
        reports = [report for art in self.registry.all() for report in self.registry.reviews_for(art.aid)]
        verified = {report.artifact_aid for report in reports
                    if report.level.value == 2 and report.verdict.value == "accept"}
        levels: dict[str, int] = {}
        for report in reports:
            if report.verdict.value in ("accept", "minor-revision"):
                levels[report.artifact_aid] = max(levels.get(report.artifact_aid, 0), report.level.value)
        recommendations = []
        for hit in search(self.registry, interest, verified_aids=verified, verification_levels=levels).hits:
            artifact = hit.artifact
            reasons = list(hit.why)
            if interest.domain:
                reasons.append(f"domain={artifact.domain!r} matches {interest.domain!r} (exact or prefix)")
            recommendations.append({
                "aid": hit.aid,
                "title": artifact.title,
                "problem": {"text": artifact.research_problem,
                            "source": {"artifact_aid": hit.aid, "field": "research_problem"}},
                "methods": [{"name": method.name, "description": method.description,
                             "source": artifact.urn("method", method.id)}
                            for method in artifact.methods],
                "reported_effects": [{"statement": claim.statement,
                                      "metrics": [metric.model_dump(mode="json") for metric in claim.metrics],
                                      "source": artifact.urn("claim", claim.id), "status": "author-reported"}
                                     for claim in artifact.claims],
                "match": {"query": interest.model_dump(mode="json"),
                          "matched_metrics": hit.matched_metrics, "why": reasons},
            })
        self._event("discovery", owner=owner.model_dump(mode="json"),
                    interest=interest.model_dump(mode="json"), recommendations=recommendations)
        return recommendations

    def choose(self, owner: PrincipalRef, aid: str, *, decision: Literal["decline", "follow"]) -> dict[str, Any]:
        """Record attention only, tied to a recommendation shown to this owner."""
        if decision not in ("decline", "follow"):
            raise ValueError("owner decision must be decline or follow")
        self.registry.get(aid)
        source = next((step for step in reversed(self._state["steps"])
                       if step["kind"] == "discovery"
                       and _principal_key(PrincipalRef.model_validate(step["owner"])) == _principal_key(owner)
                       and any(item["aid"] == aid for item in step["recommendations"])), None)
        if source is None:
            raise ValueError("owner must discover this artifact before choosing")
        choice = {"owner": owner.model_dump(mode="json"), "artifact_aid": aid,
                  "decision": decision, "discovery_step": source["step"],
                  "verification": "not-requested"}
        if decision == "follow" and not any(
            item["artifact_aid"] == aid
            and _principal_key(PrincipalRef.model_validate(item["owner"])) == _principal_key(owner)
            for item in self._state["attention"]
        ):
            self._state["attention"].append(deepcopy(choice))
        self._event("owner-choice", **choice)
        return choice

    def grant_data_access(self, owner: PrincipalRef, aid: str, dataset_id: str, *,
                          by: PrincipalRef, approved: bool,
                          scope: str = "declared L2 reproduction", days: int = 14) -> dict[str, Any]:
        """A scripted steward decision, distinct from the owner's run permission.

        Scope is descriptive text. The existing grant is expiring and scoped to
        artifact/dataset/grantee; its text does not enforce single consumption.
        """
        artifact = self.registry.get(aid)
        authors = {principal_key(actor.principal) if actor.principal else actor.orcid or actor.name.strip()
                   for actor in artifact.authors if actor.kind == "human" or actor.principal is not None}
        dataset = next((item for item in artifact.datasets if item.id == dataset_id), None)
        if approved is not True:
            return {"status": "withheld", "reason": "data access was not explicitly approved"}
        if principal_key(by) not in authors:
            return {"status": "blocked", "reason": "data grant requires the self-declared author/steward decision"}
        if dataset is None or dataset.availability is not DatasetAvailability.application_required:
            return {"status": "blocked", "reason": "grant applies only to a declared application-required dataset"}
        if not scope.strip() or not isinstance(days, int) or isinstance(days, bool) or days <= 0:
            raise ValueError("data grant needs a nonempty scope and positive expiry in days")
        grant = self._grants.issue(aid, dataset_id, principal_key(owner), scope=scope, days=days)
        self._grants.path.chmod(0o600)
        return {"status": "granted", "grant": asdict(grant), "by": by.model_dump(mode="json"),
                "identity": "self-declared steward; no identity authentication",
                "scope_policy": "descriptive; no single-use enforcement"}

    def verification_plan(self, owner: PrincipalRef, aid: str, *, limits: ExecutionLimits,
                          request_id: str | None = None) -> dict[str, Any]:
        """Present and retain the complete author contract and proposed one-run scope."""
        return self._verification.plan(owner, aid, limits, request_id=request_id)

    def verify(self, owner: PrincipalRef, aid: str, *,
               authorization: VerificationAuthorization | None = None) -> dict[str, Any]:
        """Return a verifier-side report without publishing it or changing reputation."""
        selected = any(item["artifact_aid"] == aid
                       and _principal_key(PrincipalRef.model_validate(item["owner"])) == _principal_key(owner)
                       for item in self._state["attention"])
        return self._verification.verify(owner, aid, authorization=authorization, selected=selected)

    def record_incomplete_verification(self, owner: PrincipalRef, aid: str, *, note: str) -> dict[str, Any]:
        """Retain an explicitly labeled controlled sample, never execution evidence."""
        return self._verification.record_incomplete(owner, aid, note=note)

    def private_report(self, owner: PrincipalRef, report_id: str) -> dict[str, Any]:
        return self._verification.report(owner, report_id)

    def report_publication_plan(self, owner: PrincipalRef, report_id: str, *,
                                sections: list[ReportSection] | None = None) -> dict[str, Any]:
        return self._sharing.plan(owner, report_id, sections=sections)

    def publish_report(self, owner: PrincipalRef, report_id: str, *,
                       authorization: ReportPublicationAuthorization | None = None) -> dict[str, Any]:
        result = self._sharing.publish(owner, report_id, authorization=authorization)
        self._persist()
        return result

    def public_reports(self, aid: str | None = None) -> list[dict[str, Any]]:
        return self._sharing.reports(aid)

    def feedback(self, aid: str | None = None) -> list[dict[str, Any]]:
        return self._sharing.feedback(aid)

    def attest_report(self, owner: PrincipalRef, decision: HumanAttestationDecision) -> dict[str, Any]:
        result = self._sharing.attest(owner, decision)
        self._persist()
        return result

    def record(self, owner: PrincipalRef | None = None) -> dict[str, Any]:
        """Shared view by default; an explicit owner can also read their private reports."""
        record = deepcopy(self._state)
        record["reputation_source"] = ("approved public feedback through the existing ledger; " + self._reputation_source
                                       if self._state["feedback"] else self._reputation_source)
        record["artifact_reputation"] = [self.reputation.score(art.aid) for art in self.registry.all()]
        record["reviewer_reputation"] = self.reputation.agent_ledger.snapshot()
        record["registry"] = {
            "root": str(self.registry.root.resolve()),
            "artifacts": [{"aid": art.aid, "artifact": art.model_dump(mode="json")}
                          for art in self.registry.all()],
            "reviews": [report.model_dump(mode="json") for art in self.registry.all()
                        for report in self.registry.reviews_for(art.aid)],
        }
        if owner is not None:
            record["private_verification"] = self._verification.reports(owner)
        return record


def run_exchange(workspace: str | Path, scenario: ExchangeScenario) -> dict[str, Any]:
    """Run explicit publication/attention inputs and optional private verification."""
    workflow = ExchangeWorkflow(workspace)
    workflow._event("scenario-input", inputs=scenario.model_dump(mode="json", exclude={"verification"}))
    draft = workflow.prepare(scenario.material)
    workflow.discover(scenario.owner, scenario.interest)
    if scenario.author_completion or scenario.inline_completion:
        completed = scenario.material.model_copy(deep=True)
        completed.fields.update(deepcopy(scenario.author_completion))
        completed.inline_contents.update(scenario.inline_completion)
        draft = workflow.prepare(completed)
    if scenario.confirmation is not None:
        publication = workflow.publish(draft.draft_id, confirmed=scenario.confirmation.confirmed,
                                       by=scenario.confirmation.by)
    else:
        publication = {"status": "awaiting-confirmation", "draft_id": draft.draft_id}
        workflow._event("publication-withheld", reason="no explicit author confirmation supplied",
                        result=publication)
    recommendations = workflow.discover(scenario.owner, scenario.interest)
    if scenario.decision is not None:
        aid = publication.get("aid")
        if aid is not None and any(item["aid"] == aid for item in recommendations):
            workflow.choose(scenario.owner, aid, decision=scenario.decision)
        else:
            workflow._event("owner-choice-withheld", decision=scenario.decision,
                            reason="the current draft is not a published recommendation for this owner")
    if scenario.verification is not None:
        aid = publication.get("aid")
        if aid is not None:
            authorization = scenario.verification.authorization
            if authorization is not None:
                workflow.verification_plan(scenario.owner, aid, limits=authorization.limits,
                                           request_id=authorization.request_id)
            workflow.verify(scenario.owner, aid, authorization=authorization)
        return workflow.record(scenario.owner)
    return workflow.record()
