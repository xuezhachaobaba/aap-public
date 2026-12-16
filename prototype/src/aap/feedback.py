"""Explicit disclosure of selected report content in the controlled workflow.

Decisions name self-declared principals. Checksums bind reviewed content; they
are not identity authentication or cryptographic human signatures.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from typing import Any, Literal

from pydantic import Field, StrictBool, model_validator

from .ids import canonical_json
from .models import PrincipalRef
from .models.artifact import StrictModel
from .trust.attestation import ArtifactReputationLedger, AttestationOutcome, ReproAttestation
from .verification import PrivateVerifications, principal_key


ReportSection = Literal["checks", "execution"]


class ReportPublicationScope(StrictModel):
    report_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    artifact_aid: str = Field(pattern=r"^aap:[0-9a-f]{16}$")
    report_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    sections: list[ReportSection] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_sections(self) -> ReportPublicationScope:
        if len(set(self.sections)) != len(self.sections):
            raise ValueError("report sections must be unique")
        self.sections.sort()
        return self


class ReportPublicationAuthorization(ReportPublicationScope):
    by: PrincipalRef
    approved: StrictBool


class HumanAttestationDecision(StrictModel):
    publication_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    by: PrincipalRef
    approved: StrictBool
    follower: str = Field(min_length=1, pattern=r"^\S+$")
    outcome: Literal["confirmed", "contradicted"]


def _digest(value: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


class ReportSharing:
    """One workflow's approved public snapshots; private plans stay private."""

    def __init__(self, private: PrivateVerifications, state: dict[str, Any],
                 ledger: ArtifactReputationLedger):
        self.private = private
        self.state = state
        self.ledger = ledger
        self.state.setdefault("public_verification", [])
        self.state.setdefault("feedback", [])
        # Replay approved public events through the existing ledger rules. A
        # supplied live ledger may already contain them; never count them twice.
        for event in self.state["feedback"]:
            attestation = ReproAttestation.model_validate(event["attestation"])
            latest = next((item for item in ledger.attestations(attestation.artifact_aid)
                           if item.principal_key == attestation.principal_key), None)
            if latest is None or latest.attested_at < attestation.attested_at:
                ledger.apply(attestation)

    def reports(self, aid: str | None = None) -> list[dict[str, Any]]:
        return deepcopy([item for item in self.state["public_verification"]
                         if aid is None or item["content"]["artifact_aid"] == aid])

    def feedback(self, aid: str | None = None) -> list[dict[str, Any]]:
        return deepcopy([item for item in self.state["feedback"]
                         if aid is None or item["attestation"]["artifact_aid"] == aid])

    def plan(self, owner: PrincipalRef, report_id: str, *,
             sections: list[ReportSection] | None = None) -> dict[str, Any]:
        report = self.private.report(owner, report_id)
        selected: list[ReportSection] = sorted(sections if sections is not None else ["checks", "execution"])
        content = {key: deepcopy(report[key]) for key in (
            "report_id", "owner", "artifact_aid", "created_at", "author_contract",
            "contract_sha256", "claim_ids", "status", "verdict", "verified", "reason",
        )}
        content.update(schema="aap-public-verification/1",
                       artifact_version=report["author_contract"]["version"],
                       evidence_scope={"sections": selected,
                                       "meaning": "only the selected report and its declared checks/conditions"})
        if "evidence_kind" in report:
            content["evidence_kind"] = report["evidence_kind"]
            content["note"] = report["note"]
        if "checks" in selected:
            content["reports"] = deepcopy(report["reports"])
            content["comparison_evidence"] = deepcopy(report.get("comparison_evidence", {}))
        if "execution" in selected:
            content["execution"] = deepcopy(report["execution"])
            content["assets"] = deepcopy(report["assets"])
        scope = ReportPublicationScope(
            report_id=report_id, artifact_aid=report["artifact_aid"],
            report_sha256=_digest(report), content_sha256=_digest(content), sections=selected,
        )
        return {"scope": scope.model_dump(mode="json"), "content": content,
                "policy": "execution permission is separate; disclosure never creates an attestation"}

    def publish(self, owner: PrincipalRef, report_id: str, *,
                authorization: ReportPublicationAuthorization | None = None) -> dict[str, Any]:
        # A blocked decision is returned privately, never appended to shared steps.
        if authorization is None:
            return {"status": "withheld", "reason": "report publication authorization is missing"}
        authorization = ReportPublicationAuthorization.model_validate(authorization.model_dump(mode="json"))
        if not authorization.approved:
            return {"status": "withheld", "reason": "report publication was refused"}
        if principal_key(authorization.by) != principal_key(owner):
            return {"status": "blocked", "reason": "publication must be approved by this report owner"}
        plan = self.plan(owner, report_id, sections=authorization.sections)
        scope = authorization.model_dump(mode="json", exclude={"by", "approved"})
        if scope != plan["scope"]:
            return {"status": "blocked", "reason": "permission does not match this report, artifact or selected content"}
        publication_id = authorization.content_sha256
        existing = next((item for item in self.state["public_verification"]
                         if item["publication_id"] == publication_id), None)
        if existing is None:
            existing = {
                "publication_id": publication_id,
                "published_at": datetime.now(timezone.utc).isoformat(),
                "authorization": authorization.model_dump(mode="json"),
                "content": plan["content"],
            }
            self.state["public_verification"].append(existing)
        return {"status": "published", "publication": deepcopy(existing)}

    def attest(self, owner: PrincipalRef, decision: HumanAttestationDecision) -> dict[str, Any]:
        decision = HumanAttestationDecision.model_validate(decision.model_dump(mode="json"))
        if not decision.approved:
            return {"status": "withheld", "reason": "human attestation was not approved"}
        if principal_key(decision.by) != principal_key(owner):
            return {"status": "blocked", "reason": "attestation requires this human principal's explicit decision"}
        publication = next((item for item in self.state["public_verification"]
                            if item["publication_id"] == decision.publication_id), None)
        if publication is None:
            return {"status": "blocked", "reason": "attestation needs an explicitly published report"}
        content = publication["content"]
        if principal_key(PrincipalRef.model_validate(content["owner"])) != principal_key(owner):
            return {"status": "blocked", "reason": "only the report owner's principal can attest this reproduction"}
        if not {"checks", "execution"}.issubset(content["evidence_scope"]["sections"]):
            return {"status": "blocked", "reason": "attestation needs publication permission for checks and execution evidence"}
        report = self.private.report(owner, content["report_id"])
        if _digest(report) != publication["authorization"]["report_sha256"]:
            return {"status": "blocked", "reason": "the retained report no longer matches the published evidence"}
        execution = report["execution"]
        l2 = next((item for item in report["reports"] if item["level"] == 2), None)
        expected = {"supported": "confirmed", "contradicted": "contradicted"}.get(report["status"])
        if (expected is None or l2 is None or l2["verdict"] not in ("accept", "reject")
                or any(check["status"] in ("unsupported", "skipped") for check in l2["checks"])
                or not execution.get("ran") or not execution.get("started")
                or execution.get("returncode") != 0 or execution.get("timed_out")
                or not execution.get("deltas") or not execution.get("reproduced")):
            return {"status": "blocked", "reason": "only a completed reproduction with numeric results can be attested"}
        if decision.outcome != expected:
            return {"status": "blocked", "reason": "human outcome does not match the report's numeric evidence"}
        existing = next((event for event in self.state["feedback"]
                         if event["publication_id"] == decision.publication_id
                         and principal_key(PrincipalRef.model_validate(event["attestation"]["principal"]))
                         == principal_key(owner)), None)
        if existing is not None:
            return {"status": "recorded", "feedback": deepcopy(existing)}
        attestation = ReproAttestation(
            artifact_aid=report["artifact_aid"], outcome=AttestationOutcome(decision.outcome),
            follower=decision.follower,
            principal=owner.model_copy(update={"name": owner.name.strip()}),
            evidence_ref=f"publication:{decision.publication_id}",
            scope=[f"{report['artifact_aid']}#claim={claim}" for claim in report["claim_ids"]],
            attested_at=datetime.now(timezone.utc),
        )
        audit = self.ledger.apply(attestation)
        event = {"publication_id": decision.publication_id,
                 "content_sha256": publication["authorization"]["content_sha256"],
                 "attestation": attestation.model_dump(mode="json"),
                 "decision": decision.model_dump(mode="json"), "audit": audit,
                 "identity": "self-declared human principal; no cryptographic authentication"}
        self.state["feedback"].append(event)
        return {"status": "recorded", "feedback": deepcopy(event)}
