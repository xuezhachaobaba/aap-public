"""T06 blocked and resumed execution through the agreed workflow seam."""

import subprocess

import pytest

from aap.models import ReproResources
from aap.verification import ExecutionLimits, VerificationAuthorization
from aap.workflow import ExchangeWorkflow

from test_private_verification_workflow import (
    AUTHOR, OWNER, classifier_material, published_workflow,
)


def authorize(workflow, aid, *, capacity=None):
    plan = workflow.verification_plan(OWNER, aid, limits=ExecutionLimits(
        timeout_s=2, capacity=capacity or ReproResources(cpu_ram_gb=0.25, disk_gb=0.05)))
    return VerificationAuthorization(**plan["scope"], plan_id=plan["plan_id"], by=OWNER, approved=True)


def forbid_process(*args, **kwargs):
    raise AssertionError("blocked verification must not start a process")


def test_data_grant_restoration_still_requires_new_owner_authorization(tmp_path, monkeypatch):
    material = classifier_material()
    material.fields["datasets"][0].update(
        availability="application-required", auth={"apply_to": "mailto:synthetic@example.invalid"})
    workflow, aid = published_workflow(tmp_path, material)
    authorization = authorize(workflow, aid)
    before = workflow.record()["artifact_reputation"]
    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "Popen", forbid_process)
        blocked = workflow.verify(OWNER, aid, authorization=authorization)
    assert blocked["execution"]["ran"] is False
    assert blocked["status"] == "not-executed" and blocked["verdict"] == "needs-human"
    assert "application-required" in blocked["reason"]
    assert any(check["status"] == "unsupported" for report in blocked["reports"] for check in report["checks"])
    assert workflow.record()["artifact_reputation"] == before

    # This grant permits access to the synthetic inline dataset only. Its text
    # scope does not implement one-run consumption; owner authorization does.
    restored = ExchangeWorkflow(workflow.workspace)
    access = restored.grant_data_access(
        OWNER, aid, "d1", by=AUTHOR, approved=True, scope="synthetic dataset access")
    assert access["status"] == "granted"
    restored = ExchangeWorkflow(workflow.workspace)
    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "Popen", forbid_process)
        missing_owner = restored.verify(OWNER, aid)
        reused = restored.verify(OWNER, aid, authorization=authorization)
    assert missing_owner["status"] == reused["status"] == "not-executed"
    assert "authorization" in missing_owner["reason"]
    assert "consumed" in reused["reason"]
    resumed = restored.verify(OWNER, aid, authorization=authorize(restored, aid))
    assert resumed["artifact_aid"] == blocked["artifact_aid"] == aid
    assert resumed["author_contract"] == blocked["author_contract"]
    assert resumed["status"] == "supported" and resumed["execution"]["ran"] is True
    assert resumed["execution"]["reproduced"] == {"synthetic-four/accuracy": 0.75}
    assert resumed["execution"]["data_access"]["d1"]["resolvable"] is True
    assert restored.record()["artifact_reputation"] == before
    assert restored.record()["registry"]["reviews"] == []


def test_simulated_cpu_capacity_shortfall_is_reviewable_and_new_budget_resumes_same_contract(tmp_path, monkeypatch):
    # The CPU script is tiny; the 1 GB requirement is an explicit scenario input,
    # not a measurement or a GPU requirement.
    material = classifier_material()
    material.fields["repro"]["resources"]["cpu_ram_gb"] = 1
    material.source = "作者提供的 CPU 合成案例；容量不匹配为情景模拟"
    workflow, aid = published_workflow(tmp_path, material)
    limits = ExecutionLimits(timeout_s=2, capacity=ReproResources(cpu_ram_gb=0.25, disk_gb=0.05))
    plan = workflow.verification_plan(OWNER, aid, limits=limits)
    preconditions = plan["preconditions"]
    assert preconditions["author_resources"]["cpu_ram_gb"] == 1
    assert preconditions["verifier_capacity"]["cpu_ram_gb"] == 0.25
    assert preconditions["resource_shortfalls"] == ["cpu_ram_gb: declared 1.0 > capacity 0.25"]
    assert preconditions["data_access"]["d1"]["resolvable"] is True
    assert preconditions["effective_timeout_s"] == 2
    authorization = VerificationAuthorization(**plan["scope"], plan_id=plan["plan_id"], by=OWNER, approved=True)
    before = workflow.record()["artifact_reputation"]
    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "Popen", forbid_process)
        blocked = workflow.verify(OWNER, aid, authorization=authorization)
    assert blocked["execution"]["ran"] is False and blocked["execution"]["started"] is False
    assert blocked["status"] == "not-executed" and blocked["verdict"] == "needs-human"
    assert blocked["execution"]["author_resources"] == preconditions["author_resources"]
    assert blocked["execution"]["capacity"] == preconditions["verifier_capacity"]
    assert "cpu_ram_gb" in blocked["reason"]
    assert workflow.record()["artifact_reputation"] == before

    # Merely editing a previous authorization's capacity is not another owner
    # decision. A newly reviewed plan must carry the enlarged budget.
    authorization.limits.capacity.cpu_ram_gb = 2
    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "Popen", forbid_process)
        still_blocked = workflow.verify(OWNER, aid, authorization=authorization)
    assert still_blocked["execution"]["ran"] is False
    renewed = authorize(workflow, aid, capacity=ReproResources(cpu_ram_gb=2, disk_gb=0.05))
    resumed = workflow.verify(OWNER, aid, authorization=renewed)
    assert resumed["status"] == "supported"
    assert resumed["artifact_aid"] == aid and resumed["author_contract"] == blocked["author_contract"]
    assert resumed["execution"]["reproduced"] == {"synthetic-four/accuracy": 0.75}
    assert workflow.record()["artifact_reputation"] == before


@pytest.mark.parametrize("excess", ["claim", "contract", "budget"])
def test_scope_or_budget_refusal_seals_old_plan_until_new_owner_decision(tmp_path, monkeypatch, excess):
    workflow, aid = published_workflow(tmp_path)
    authorization = authorize(workflow, aid)
    beyond_scope = authorization.model_copy(deep=True)
    if excess == "claim":
        beyond_scope.claim_ids = ["c1", "c2"]
    elif excess == "contract":
        beyond_scope.contract_sha256 = "f" * 64
    else:
        beyond_scope.limits.timeout_s = 20
    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "Popen", forbid_process)
        refused = workflow.verify(OWNER, aid, authorization=beyond_scope)
        repaired_old = workflow.verify(OWNER, aid, authorization=authorization)
    assert refused["status"] == repaired_old["status"] == "not-executed"
    assert refused["execution"]["ran"] is False and refused["verdict"] == "needs-human"
    assert "consumed" in repaired_old["reason"]
    renewed = workflow.verify(OWNER, aid, authorization=authorize(workflow, aid))
    assert renewed["status"] == "supported" and renewed["execution"]["ran"] is True
    assert renewed["author_contract"] == refused["author_contract"]


def test_controlled_unfinished_sample_is_labeled_private_evidence_without_execution(tmp_path, monkeypatch):
    workflow, aid = published_workflow(tmp_path)
    before = workflow.record()["artifact_reputation"]
    with monkeypatch.context() as patch:
        patch.setattr(subprocess, "Popen", forbid_process)
        report = workflow.record_incomplete_verification(
            OWNER, aid, note="人工脚本明确提供的未完成样例；未进行真实计算")
    assert report["status"] == "incomplete" and report["verdict"] == "needs-human"
    assert report["verified"] is False and report["authorization"] is None
    assert report["execution"] == {"ran": False, "started": False}
    assert report["evidence_kind"] == "controlled-unfinished-sample"
    assert "sample" in report["reason"] and "未进行真实计算" in report["note"]
    assert report["reports"] == []
    assert workflow.record()["artifact_reputation"] == before
    assert ExchangeWorkflow(workflow.workspace).private_report(OWNER, report["report_id"]) == report
    with pytest.raises(ValueError, match="note"):
        workflow.record_incomplete_verification(OWNER, aid, note="  ")
