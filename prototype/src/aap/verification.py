"""Verifier-side authorization and reports for the controlled workflow.

Principal names are scripted role inputs, not authentication. These local files
are not a permission system for the legacy REST service or arbitrary host code.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any, Literal
from uuid import uuid4

from pydantic import Field, StrictBool, model_validator

from .ids import canonical_json
from .models import Artifact, CheckStatus, PrincipalRef, ReproResources, ReviewLevel, Verdict
from .models.artifact import StrictModel
from .registry import Registry
from .trust.data_access import DataGrantLedger, resolve_data_access
from .trust.pipeline import ReviewPipeline
from .trust.reputation import ReputationLedger


class ExecutionLimits(StrictModel):
    """One run; wall time is enforced, capacity is a declared precondition."""

    timeout_s: float = Field(gt=0, le=3600, allow_inf_nan=False)
    capacity: ReproResources
    max_runs: Literal[1] = 1

    @model_validator(mode="after")
    def _finite_capacity(self) -> ExecutionLimits:
        if any(value is not None and not math.isfinite(value)
               for value in self.capacity.model_dump().values()):
            raise ValueError("capacity must be finite when declared")
        return self


class VerificationScope(StrictModel):
    request_id: str = Field(default_factory=lambda: uuid4().hex, pattern=r"^[0-9a-f]{32}$")
    artifact_aid: str = Field(pattern=r"^aap:[0-9a-f]{16}$")
    claim_ids: list[str] = Field(min_length=1)
    contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    limits: ExecutionLimits


class VerificationAuthorization(VerificationScope):
    plan_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    by: PrincipalRef
    approved: StrictBool


class VerificationInput(StrictModel):
    """An explicit request may intentionally have no execution authorization."""

    authorization: VerificationAuthorization | None = None


def principal_key(owner: PrincipalRef) -> str:
    key = owner.orcid or owner.name.strip()
    if not key:
        raise ValueError("a nonempty owner identity is required")
    return key


def contract_digest(artifact: Artifact) -> str:
    # Include bookkeeping provenance as well; recompute from actual fields,
    # never trust Artifact's cached AID after a caller mutates Registry.get().
    payload = artifact.model_dump(mode="json", exclude={"created_at"})
    return hashlib.sha256(canonical_json(payload).encode()).hexdigest()


class PrivateVerifications:
    def __init__(self, root: Path, registry: Registry, *,
                 grants: DataGrantLedger | None = None):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.root.chmod(0o700)
        self.registry = registry
        self.grants = grants

    def _owner_root(self, owner: PrincipalRef) -> Path:
        return self.root / hashlib.sha256(principal_key(owner).encode()).hexdigest()

    def _save(self, owner: PrincipalRef, report: dict[str, Any]) -> dict[str, Any]:
        directory = self._owner_root(owner) / "reports"
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / f'{report["report_id"]}.json'
        with path.open("x", encoding="utf-8") as output:
            path.chmod(0o600)
            output.write(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        return json.loads(path.read_text(encoding="utf-8"))

    def report(self, owner: PrincipalRef, report_id: str) -> dict[str, Any]:
        if not re.fullmatch(r"[0-9a-f]{32}", report_id):
            raise ValueError("invalid private report id")
        path = self._owner_root(owner) / "reports" / f"{report_id}.json"
        if not path.is_file():
            raise ValueError("private report is not available for this owner")
        return json.loads(path.read_text(encoding="utf-8"))

    def reports(self, owner: PrincipalRef) -> list[dict[str, Any]]:
        return [self.report(owner, path.stem) for path in
                sorted((self._owner_root(owner) / "reports").glob("*.json"))]

    def plan(self, owner: PrincipalRef, aid: str, limits: ExecutionLimits, *,
             request_id: str | None = None) -> dict[str, Any]:
        artifact = Artifact.model_validate(self.registry.get(aid).model_dump(mode="json"))
        scope = VerificationScope(
            request_id=request_id or uuid4().hex,
            artifact_aid=aid, claim_ids=[claim.id for claim in artifact.claims],
            contract_sha256=contract_digest(artifact), limits=limits,
        ).model_dump(mode="json")
        plan_id = hashlib.sha256(canonical_json({"owner": principal_key(owner), "scope": scope}).encode()).hexdigest()
        resources = artifact.repro.resources if artifact.repro is not None else None
        plan = {"plan_id": plan_id, "scope": scope,
                "author_contract": artifact.model_dump(mode="json"),
                "preconditions": {
                    "data_access": resolve_data_access(artifact, principal_key(owner), self.grants),
                    "author_resources": resources.model_dump(mode="json") if resources is not None else None,
                    "verifier_capacity": limits.capacity.model_dump(mode="json"),
                    "resource_shortfalls": resources.exceeds(limits.capacity) if resources is not None else [],
                    "effective_timeout_s": min(artifact.repro.timeout_s, limits.timeout_s) if artifact.repro is not None else None,
                },
                "resource_policy": "wall time enforced; capacity is self-declared, no memory/disk/GPU isolation; data grant is separate from owner execution authorization and its text scope is not a single-use counter"}
        directory = self._owner_root(owner) / "plans"
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = directory / f"{plan_id}.json"
        if not path.exists():
            path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            path.chmod(0o600)
        return json.loads(path.read_text(encoding="utf-8"))

    def record_incomplete(self, owner: PrincipalRef, aid: str, *, note: str) -> dict[str, Any]:
        """Retain an explicitly labeled unfinished sample, without executing it."""
        if not isinstance(note, str) or not note.strip():
            raise ValueError("an explicit nonempty note is required for an unfinished sample")
        artifact = Artifact.model_validate(self.registry.get(aid).model_dump(mode="json"))
        report = {
            "schema": "aap-private-verification/1", "report_id": uuid4().hex,
            "owner": owner.model_dump(mode="json"), "artifact_aid": aid,
            "created_at": datetime.now(timezone.utc).isoformat(), "visibility": "private",
            "author_contract": artifact.model_dump(mode="json"),
            "contract_sha256": contract_digest(artifact),
            "claim_ids": [claim.id for claim in artifact.claims],
            "assets": [asset.model_dump(mode="json") for asset in artifact.assets],
            "authorization": None, "status": "incomplete", "verdict": "needs-human",
            "verified": False, "execution": {"ran": False, "started": False}, "reports": [],
            "evidence_kind": "controlled-unfinished-sample", "note": note,
            "reason": f"controlled unfinished sample; no execution was attempted: {note}",
        }
        return self._save(owner, report)

    def verify(self, owner: PrincipalRef, aid: str, *,
               authorization: VerificationAuthorization | None = None,
               selected: bool = False) -> dict[str, Any]:
        artifact = Artifact.model_validate(self.registry.get(aid).model_dump(mode="json"))
        authorization = (VerificationAuthorization.model_validate(authorization.model_dump(mode="json"))
                         if authorization is not None else None)
        report: dict[str, Any] = {
            "schema": "aap-private-verification/1", "report_id": uuid4().hex,
            "owner": owner.model_dump(mode="json"), "artifact_aid": aid,
            "created_at": datetime.now(timezone.utc).isoformat(), "visibility": "private",
            "author_contract": artifact.model_dump(mode="json"),
            "contract_sha256": contract_digest(artifact),
            "claim_ids": [claim.id for claim in artifact.claims],
            "authorization": authorization.model_dump(mode="json") if authorization is not None else None,
            "assets": [{**asset.model_dump(mode="json"), "actual_sha256": (
                hashlib.sha256(content.encode()).hexdigest() if content is not None else None)}
                for asset in artifact.assets
                for content in [self.registry.asset_content(aid, asset.id)]],
            "status": "not-executed", "verdict": "needs-human", "verified": False,
            "reason": "verification authorization is missing",
            "execution": {"ran": False, "started": False}, "reports": [],
        }
        if authorization is None:
            return self._save(owner, report)
        plan_path = self._owner_root(owner) / "plans" / f"{authorization.plan_id}.json"
        scope = VerificationScope.model_validate(authorization.model_dump(exclude={"plan_id", "by", "approved"}))
        # An approved owner decision is closed even when its proposed scope is
        # refused. Repairing a refused request cannot silently revive that plan.
        # Missing/refused permission and another owner's input never consume it.
        if (authorization.approved and principal_key(authorization.by) == principal_key(owner)
                and selected and plan_path.is_file()):
            uses = self._owner_root(owner) / "uses"
            uses.mkdir(parents=True, exist_ok=True, mode=0o700)
            try:
                with (uses / authorization.plan_id).open("x", encoding="utf-8") as used:
                    used.write(report["report_id"])
            except FileExistsError:
                report["reason"] = "single-run authorization has already been consumed; review a new plan"
                return self._save(owner, report)
        if not authorization.approved:
            report["reason"] = "verification authorization was refused"
        elif principal_key(authorization.by) != principal_key(owner):
            report["reason"] = "authorization must come from this verification owner"
        elif not selected:
            report["reason"] = "owner must discover and follow this artifact before verification"
        elif (authorization.artifact_aid != aid or artifact.aid != aid
              or authorization.contract_sha256 != contract_digest(artifact)
              or authorization.claim_ids != [claim.id for claim in artifact.claims]):
            report["reason"] = "authorization does not match artifact, full claim scope or author contract"
        elif not plan_path.is_file() or json.loads(plan_path.read_text(encoding="utf-8"))["scope"] != scope.model_dump(mode="json"):
            report["reason"] = "authorization does not match the reviewed plan and resource limits"
        else:
            evidence_dir = self._owner_root(owner) / "runs" / report["report_id"]
            pipeline = ReviewPipeline(self.registry, ReputationLedger(), grants=self.grants)
            result = pipeline.review_private(
                artifact, principal_key(owner), capacity=authorization.limits.capacity,
                timeout_s=authorization.limits.timeout_s, evidence_dir=evidence_dir,
            )
            execution = result.evidence.get("L2", {"ran": False, "started": False})
            execution.setdefault("started", execution.get("ran", False))
            l2 = next((item for item in result.reports if item.level is ReviewLevel.L2), None)
            if l2 is not None and l2.verdict is Verdict.accept:
                status = "supported"
            elif any(check.name.startswith("repro-match::") and check.status is CheckStatus.fail
                     and check.name.removeprefix("repro-match::") in execution.get("deltas", {})
                     for check in (l2.checks if l2 is not None else [])):
                status = "contradicted"
            elif not execution["started"]:
                status = "not-executed"
            elif execution.get("returncode") != 0 and not execution.get("timed_out"):
                status = "execution-error"
            else:
                status = "incomplete"
            report.update(status=status, verdict=result.verdict.value, verified=result.verified,
                          reason=result.rationale, execution=execution,
                          reports=[item.model_dump(mode="json") for item in result.reports],
                          comparison_evidence=result.evidence.get("L3", {}))
        return self._save(owner, report)
