"""Disclosure and principal-attested feedback at the agreed workflow seam."""

import json

import pytest

from aap.models import Query
from aap.workflow import ExchangeWorkflow
from test_private_verification_workflow import (
    OTHER, OWNER, approved_authorization, classifier_material, published_workflow,
)


def test_only_the_explicitly_approved_report_content_becomes_public(tmp_path):
    from aap.feedback import ReportPublicationAuthorization

    workflow, aid = published_workflow(tmp_path)
    first = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    second = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    before = workflow.record()["artifact_reputation"]
    assert workflow.public_reports(aid) == []
    assert workflow.feedback(aid) == []
    assert first["report_id"] not in json.dumps(workflow.record(OTHER))

    plan = workflow.report_publication_plan(OWNER, first["report_id"], sections=["checks"])
    permission = ReportPublicationAuthorization(**plan["scope"], by=OWNER, approved=True)
    assert workflow.public_reports(aid) == []  # reviewing content is private
    result = workflow.publish_report(OWNER, first["report_id"], authorization=permission)
    assert result["status"] == "published"
    public, = workflow.public_reports(aid)
    assert public["content"] == plan["content"]
    assert public["content"]["artifact_aid"] == aid
    assert public["content"]["artifact_version"] == first["author_contract"]["version"]
    assert public["content"]["claim_ids"] == ["c1"]
    assert public["content"]["author_contract"]["repro"] == first["author_contract"]["repro"]
    assert public["content"]["reports"] == first["reports"]
    assert "execution" not in public["content"]
    assert "authorization" not in public["content"]
    assert second["report_id"] not in json.dumps(workflow.record())
    assert workflow.feedback(aid) == []  # disclosure does not create a human attestation
    assert workflow.record()["artifact_reputation"] == before
    reopened = ExchangeWorkflow(workflow.workspace)
    assert reopened.public_reports(aid) == [public]
    assert reopened.record(OTHER)["public_verification"] == [public]
    assert reopened.discover(OTHER, Query(verified_only=True)) == []


def disclose(workflow, report, *, sections=None):
    from aap.feedback import ReportPublicationAuthorization
    plan = workflow.report_publication_plan(OWNER, report["report_id"], sections=sections)
    permission = ReportPublicationAuthorization(**plan["scope"], by=OWNER, approved=True)
    return workflow.publish_report(OWNER, report["report_id"], authorization=permission)["publication"]


@pytest.mark.parametrize("variant, outcome, score", [
    ("base", "confirmed", 0.5556), ("wrong-claim", "contradicted", 0.4444),
])
def test_explicit_human_attestation_records_real_positive_and_negative_evidence(tmp_path, variant, outcome, score):
    from aap.feedback import HumanAttestationDecision
    workflow, aid = published_workflow(tmp_path, classifier_material(variant))
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    public = disclose(workflow, report)
    assert workflow.record()["artifact_reputation"][0]["n_principals"] == 0
    assert workflow.feedback(aid) == []
    decision = HumanAttestationDecision(
        publication_id=public["publication_id"], by=OWNER, approved=True,
        follower="aap-agent:controlled-follower#00000001", outcome=outcome,
    )
    result = workflow.attest_report(OWNER, decision)
    assert result["status"] == "recorded"
    event, = workflow.feedback(aid)
    assert event["publication_id"] == public["publication_id"]
    assert event["attestation"]["principal"] == OWNER.model_dump(mode="json")
    assert event["attestation"]["outcome"] == outcome
    assert event["attestation"]["scope"] == [f"{aid}#claim=c1"]
    assert event["attestation"]["evidence_ref"] == f"publication:{public['publication_id']}"
    record = workflow.record()
    assert record["artifact_reputation"][0]["score"] == score
    assert record["artifact_reputation"][0]["n_principals"] == 1
    activity = record["reviewer_reputation"]["aap-agent:controlled-follower#00000001|repro.attest"]
    assert activity["score"] == (0.6 if outcome == "confirmed" else 0.4)
    assert activity["events"] == 1
    assert len(record["attention"]) == 1
    # Both disclosure and human feedback survive reopening without changing weights.
    reopened = ExchangeWorkflow(workflow.workspace)
    assert reopened.record()["artifact_reputation"] == record["artifact_reputation"]
    assert reopened.record()["reviewer_reputation"] == record["reviewer_reputation"]
    assert reopened.feedback(aid) == [event]
    assert reopened.attest_report(OWNER, decision)["status"] == "recorded"
    assert reopened.record()["reviewer_reputation"] == record["reviewer_reputation"]


def test_cli_continues_the_same_workflow_for_separate_disclosure_and_attestation(tmp_path):
    from typer.testing import CliRunner
    from aap.cli import app
    workflow, aid = published_workflow(tmp_path)
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    runner = CliRunner()
    serial = 0

    def action(value):
        nonlocal serial
        serial += 1
        path = tmp_path / f"action-{serial}.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        result = runner.invoke(app, ["exchange", str(path), "--workspace", str(workflow.workspace)])
        assert result.exit_code == 0, result.output
        return json.loads(result.stdout)

    public_before = action({"action": "view"})
    assert report["report_id"] not in json.dumps(public_before)
    plan = action({"action": "publication-plan", "owner": OWNER.model_dump(mode="json"),
                   "report_id": report["report_id"]})["result"]
    permission = {**plan["scope"], "by": OWNER.model_dump(mode="json"), "approved": True}
    publication = action({"action": "publish-report", "owner": OWNER.model_dump(mode="json"),
                          "report_id": report["report_id"], "authorization": permission})
    assert publication["result"]["status"] == "published"
    assert publication["record"]["feedback"] == []
    publication_id = publication["result"]["publication"]["publication_id"]
    signed = action({"action": "attest-report", "owner": OWNER.model_dump(mode="json"),
                     "decision": {"publication_id": publication_id, "by": OWNER.model_dump(mode="json"),
                                  "approved": True, "outcome": "confirmed", "follower": "aap-agent:cli#00000001"}})
    assert signed["result"]["status"] == "recorded"
    public_after = action({"action": "view"})["record"]
    assert public_after["artifact_reputation"][0]["n_principals"] == 1
    assert len(public_after["public_verification"]) == 1
    assert len(public_after["feedback"]) == 1


@pytest.mark.parametrize("problem", ["missing", "refused", "owner", "artifact", "report", "report-hash", "content", "sections"])
def test_disclosure_permission_cannot_expand_to_other_content_or_reports(tmp_path, problem):
    from aap.feedback import ReportPublicationAuthorization
    workflow, aid = published_workflow(tmp_path)
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    plan = workflow.report_publication_plan(OWNER, report["report_id"], sections=["checks"])
    permission = ReportPublicationAuthorization(**plan["scope"], by=OWNER, approved=True)
    if problem == "missing":
        permission = None
    elif problem == "refused":
        permission.approved = False
    elif problem == "owner":
        permission.by = OTHER
    elif problem == "artifact":
        permission.artifact_aid = "aap:0123456789abcdef"
    elif problem == "report":
        permission.report_id = "0" * 32
    elif problem == "report-hash":
        permission.report_sha256 = "0" * 64
    elif problem == "content":
        permission.content_sha256 = "0" * 64
    else:
        permission.sections = ["checks", "execution"]
    result = workflow.publish_report(OWNER, report["report_id"], authorization=permission)
    assert result["status"] in ("blocked", "withheld")
    assert workflow.public_reports(aid) == []
    assert workflow.feedback(aid) == []
    assert report["report_id"] not in json.dumps(ExchangeWorkflow(workflow.workspace).record())
    assert workflow.record()["artifact_reputation"][0]["n_principals"] == 0


@pytest.mark.parametrize("problem", ["refused", "owner", "not-public", "opposite-outcome", "private-execution"])
def test_disclosure_and_human_attestation_are_distinct_permissions(tmp_path, problem):
    from aap.feedback import HumanAttestationDecision
    workflow, aid = published_workflow(tmp_path)
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    public = disclose(workflow, report, sections=["checks"] if problem == "private-execution" else None)
    decision = HumanAttestationDecision(
        publication_id=public["publication_id"], by=OWNER, approved=True,
        follower="aap-agent:negative-permission#00000001", outcome="confirmed",
    )
    if problem == "refused":
        decision.approved = False
    elif problem == "owner":
        decision.by = OTHER
    elif problem == "not-public":
        decision.publication_id = "0" * 64
    elif problem == "opposite-outcome":
        decision.outcome = "contradicted"
    assert workflow.attest_report(OWNER, decision)["status"] in ("blocked", "withheld")
    assert workflow.feedback(aid) == []
    assert workflow.record()["reviewer_reputation"] == {}
    assert workflow.record()["artifact_reputation"][0]["n_principals"] == 0


@pytest.mark.parametrize("sample", ["refused", "no-result", "controlled-unfinished"])
def test_attention_and_unfinished_records_never_become_reliability_evidence(tmp_path, sample):
    from aap.feedback import HumanAttestationDecision
    material = classifier_material(script="print('{}')\n" if sample == "no-result" else None)
    workflow, aid = published_workflow(tmp_path, material)
    if sample == "controlled-unfinished":
        report = workflow.record_incomplete_verification(OWNER, aid, note="明确的人为未完成受控样例；没有真实执行")
    else:
        permission = approved_authorization(workflow, aid)
        permission.approved = sample != "refused"
        report = workflow.verify(OWNER, aid, authorization=permission)
    public = disclose(workflow, report)
    if sample == "controlled-unfinished":
        assert public["content"]["evidence_kind"] == "controlled-unfinished-sample"
        assert public["content"]["execution"] == {"ran": False, "started": False}
    assert workflow.attest_report(OWNER, HumanAttestationDecision(
        publication_id=public["publication_id"], by=OWNER, approved=True,
        follower="aap-agent:unfinished#00000001", outcome="confirmed",
    ))["status"] == "blocked"
    record = ExchangeWorkflow(workflow.workspace).record()
    assert len(record["attention"]) == 1
    assert record["feedback"] == []
    assert record["artifact_reputation"][0]["score"] == 0.5
    assert record["artifact_reputation"][0]["n_principals"] == 0
    assert record["reviewer_reputation"] == {}


@pytest.mark.parametrize("variant,outcome", [("base", "confirmed"), ("wrong-claim", "contradicted")])
def test_principal_dedup_and_reputation_do_not_change_deterministic_routing(tmp_path, variant, outcome):
    from aap.feedback import HumanAttestationDecision
    workflow, aid = published_workflow(tmp_path, classifier_material(variant))
    before = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    public = disclose(workflow, before)
    first = HumanAttestationDecision(publication_id=public["publication_id"], by=OWNER,
                                    approved=True, follower="aap-agent:first#00000001", outcome=outcome)
    workflow.attest_report(OWNER, first)
    assert workflow.record()["artifact_reputation"][0]["score"] != 0.5
    after = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    assert after["status"] == before["status"]
    assert after["verdict"] == before["verdict"]
    assert after["verified"] == before["verified"]
    assert after["execution"]["deltas"] == before["execution"]["deltas"]
    def checks(report):
        return [(item["level"], item["verdict"], [(check["name"], check["status"]) for check in item["checks"]])
                for item in report["reports"]]
    assert checks(after) == checks(before)
    # A second genuine report by another follower of the same human counts once.
    second_public = disclose(workflow, after)
    second = first.model_copy(update={"publication_id": second_public["publication_id"],
                                      "follower": "aap-agent:second#00000002"})
    workflow.attest_report(OWNER, second)
    record = workflow.record()
    assert len(record["feedback"]) == 2  # retain the full audit trail
    assert record["artifact_reputation"][0]["n_principals"] == 1
    assert record["artifact_reputation"][0]["confirmed"] == (outcome == "confirmed")
    assert record["artifact_reputation"][0]["contradicted"] == (outcome == "contradicted")
    assert ExchangeWorkflow(workflow.workspace).record()["artifact_reputation"] == record["artifact_reputation"]


def test_partial_numeric_contradiction_cannot_attest_the_unfinished_full_scope(tmp_path):
    from aap.feedback import HumanAttestationDecision
    material = classifier_material("wrong-claim")
    material.source = "作者单独提供的受控部分输出样例：accuracy 矛盾且 auxiliary 未产出"
    material.fields["claims"].append({
        "id": "c2", "type": "performance", "statement": "另声明 auxiliary=1，脚本故意不输出，以演示未完成范围",
        "metrics": [{"benchmark": "synthetic-four", "metric": "auxiliary", "value": 1}], "evidence": ["a1"],
    })
    material.fields["repro"]["expect_metrics"].append("synthetic-four/auxiliary")
    workflow, aid = published_workflow(tmp_path, material)
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    assert report["status"] == "contradicted" and report["verdict"] == "needs-human"
    assert report["execution"]["deltas"]["synthetic-four/accuracy"]["reproduced"] == 0.75
    public = disclose(workflow, report)
    result = workflow.attest_report(OWNER, HumanAttestationDecision(
        publication_id=public["publication_id"], by=OWNER, approved=True,
        follower="aap-agent:partial-evidence#00000001", outcome="contradicted",
    ))
    assert result["status"] == "blocked"
    assert workflow.feedback(aid) == []
    assert workflow.record()["artifact_reputation"][0]["n_principals"] == 0
