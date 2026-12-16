"""Typed continuation inputs for the same ``aap exchange`` workflow CLI."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field, StrictBool

from .feedback import HumanAttestationDecision, ReportPublicationAuthorization, ReportSection
from .models import PrincipalRef
from .models.artifact import StrictModel
from .verification import ExecutionLimits, VerificationAuthorization
from .workflow import ExchangeWorkflow


class ViewAction(StrictModel):
    action: Literal["view"]
    owner: PrincipalRef | None = None


class OwnerAction(StrictModel):
    owner: PrincipalRef


class VerificationPlanAction(OwnerAction):
    action: Literal["verification-plan"]
    artifact_aid: str
    limits: ExecutionLimits
    request_id: str | None = None


class VerifyAction(OwnerAction):
    action: Literal["verify"]
    artifact_aid: str
    authorization: VerificationAuthorization | None = None


class DataGrantAction(OwnerAction):
    action: Literal["data-grant"]
    artifact_aid: str
    dataset_id: str
    by: PrincipalRef
    approved: StrictBool
    scope: str = Field(default="declared L2 reproduction", min_length=1)
    days: int = Field(default=14, gt=0, strict=True)


class IncompleteAction(OwnerAction):
    action: Literal["record-incomplete"]
    artifact_aid: str
    note: str = Field(min_length=1)


class PublicationPlanAction(OwnerAction):
    action: Literal["publication-plan"]
    report_id: str
    sections: list[ReportSection] | None = None


class PublishReportAction(OwnerAction):
    action: Literal["publish-report"]
    report_id: str
    authorization: ReportPublicationAuthorization | None = None


class AttestReportAction(OwnerAction):
    action: Literal["attest-report"]
    decision: HumanAttestationDecision


ExchangeAction = Annotated[
    ViewAction | VerificationPlanAction | VerifyAction | DataGrantAction | IncompleteAction
    | PublicationPlanAction | PublishReportAction | AttestReportAction,
    Field(discriminator="action"),
]


def run_exchange_action(workspace: str | Path, inputs: ExchangeAction) -> dict[str, Any]:
    """Drive public operations; never put private decision inputs in shared steps."""
    if not (Path(workspace) / "record.json").is_file():
        raise ValueError("continuation requires an existing exchange workflow workspace")
    workflow = ExchangeWorkflow(workspace)
    if isinstance(inputs, ViewAction):
        result: dict[str, Any] = {"status": "view"}
    elif isinstance(inputs, VerificationPlanAction):
        result = workflow.verification_plan(inputs.owner, inputs.artifact_aid,
                                            limits=inputs.limits, request_id=inputs.request_id)
    elif isinstance(inputs, VerifyAction):
        result = workflow.verify(inputs.owner, inputs.artifact_aid, authorization=inputs.authorization)
    elif isinstance(inputs, DataGrantAction):
        result = workflow.grant_data_access(inputs.owner, inputs.artifact_aid, inputs.dataset_id,
                                            by=inputs.by, approved=inputs.approved,
                                            scope=inputs.scope, days=inputs.days)
    elif isinstance(inputs, IncompleteAction):
        result = workflow.record_incomplete_verification(inputs.owner, inputs.artifact_aid, note=inputs.note)
    elif isinstance(inputs, PublicationPlanAction):
        result = workflow.report_publication_plan(inputs.owner, inputs.report_id, sections=inputs.sections)
    elif isinstance(inputs, PublishReportAction):
        result = workflow.publish_report(inputs.owner, inputs.report_id, authorization=inputs.authorization)
    else:
        result = workflow.attest_report(inputs.owner, inputs.decision)
    return {"result": result, "record": workflow.record(inputs.owner)}
