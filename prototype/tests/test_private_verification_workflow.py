"""Authorization and private execution observed at the agreed workflow seam."""

import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from aap.models import PrincipalRef, Query
from aap.workflow import AuthorMaterial, ExchangeWorkflow


AUTHOR = PrincipalRef(name="合成分类器作者")
OWNER = PrincipalRef(name="验证方主人")
OTHER = PrincipalRef(name="另一位主人")
MATERIALS = Path(__file__).resolve().parents[1] / "materials/frozen-classifier-v1"


def classifier_material(variant="base", *, script=None):
    sensitive = variant == "sensitive"
    benchmark = "synthetic-four-sensitive" if sensitive else "synthetic-four"
    reported = 1.0 if variant in ("sensitive", "wrong-claim") else 0.75
    contents = {
        "a1": script if script is not None else (MATERIALS / "classify.py").read_text(encoding="utf-8"),
        "a2": (MATERIALS / ("samples-sensitive.json" if sensitive else "samples.json")).read_text(encoding="utf-8"),
        "a3": (MATERIALS / "weights.json").read_text(encoding="utf-8"),
    }
    digests = {key: hashlib.sha256(value.encode()).hexdigest() for key, value in contents.items()}
    return AuthorMaterial(
        provided_by=AUTHOR, source="作者提供；合成数据；人为错误声明" if variant == "wrong-claim" else "作者提供的合成计算案例",
        fields={
            "slug": f"frozen-classifier-{variant}", "title": f"冻结分类器合成案例 {variant}",
            "abstract_human": "冻结权重 CPU 推理和指标计算；无训练，无外部论文复现。",
            "domain": "ml.classification", "research_problem": "固定公式在声明的合成样本上得到什么准确率？",
            "contributions": ["声明合成样本上的冻结分类结果"],
            "authors": [{"name": AUTHOR.name}],
            "claims": [{"id": "c1", "type": "performance", "statement": f"作者声明 accuracy={reported}；{variant}",
                        "metrics": [{"benchmark": benchmark, "metric": "accuracy", "value": reported,
                                     "environment": {"python": ">=3.11", "device": "CPU",
                                                     "dependencies": "Python standard library only"}}], "evidence": ["a1", "a2", "a3"]}],
            "methods": [{"id": "m1", "name": "冻结线性分类器", "description": "score=2*x1-x2-0.5; prediction=int(score>=0); accuracy=correct/n"}],
            "assets": [{"id": key, "type": kind, "uri": f"inline:{filename}", "sha256": digests[key]}
                       for key, kind, filename in (("a1", "repro-script", "classify.py"), ("a2", "dataset", "samples.json"), ("a3", "weights", "weights.json"))],
            "datasets": [{"id": "d1", "name": "明确合成的四个样本", "availability": "embedded", "location": "inline:samples.json", "sha256": digests["a2"]}],
            "repro": {"command": ["python", "classify.py", "samples.json", "weights.json"], "entrypoint_asset": "a1",
                      "timeout_s": 30, "tolerance": 0.001, "expect_metrics": [f"{benchmark}/accuracy"],
                      "resources": {"cpu_ram_gb": 0.01, "disk_gb": 0.001}},
            "limitations": ["仅合成样本与冻结系数；不证明科学真实性或泛化。"],
        }, inline_contents=contents,
    )


def published_workflow(tmp_path, material=None, *, reputation=None):
    workflow = ExchangeWorkflow(tmp_path / "exchange", reputation=reputation)
    draft = workflow.prepare(material or classifier_material())
    assert draft.gaps == []
    aid = workflow.publish(draft.draft_id, confirmed=True, by=AUTHOR)["aid"]
    workflow.discover(OWNER, Query(domain="ml"))
    workflow.choose(OWNER, aid, decision="follow")
    return workflow, aid


def test_missing_authorization_returns_private_not_executed_report(tmp_path, monkeypatch):
    workflow, aid = published_workflow(tmp_path)
    def forbid_process(*args, **kwargs):
        raise AssertionError("no verification process without authorization")
    monkeypatch.setattr(subprocess, "Popen", forbid_process)

    report = workflow.verify(OWNER, aid)
    assert report["status"] == "not-executed"
    assert report["verdict"] == "needs-human"
    assert report["execution"]["started"] is False
    assert "authorization" in report["reason"]
    assert workflow.private_report(OWNER, report["report_id"]) == report
    assert workflow.record()["registry"]["reviews"] == []
    assert "private_verification" not in workflow.record()
    assert report["report_id"] not in json.dumps(workflow.record())


def approved_authorization(workflow, aid, *, timeout_s=2):
    from aap.models import ReproResources
    from aap.verification import ExecutionLimits, VerificationAuthorization
    plan = workflow.verification_plan(OWNER, aid, limits=ExecutionLimits(
        timeout_s=timeout_s, capacity=ReproResources(cpu_ram_gb=0.25, disk_gb=0.05)))
    return VerificationAuthorization(**plan["scope"], plan_id=plan["plan_id"], by=OWNER, approved=True)


def test_authorized_real_inference_retains_private_report_and_human_exit(tmp_path):
    workflow, aid = published_workflow(tmp_path)
    authorization = approved_authorization(workflow, aid)
    report = workflow.verify(OWNER, aid, authorization=authorization)
    assert report["status"] == "supported"
    assert report["verdict"] == "needs-human"
    assert report["verified"] is True
    assert "L4" in report["reason"]
    execution = report["execution"]
    assert execution["started"] is True
    assert execution["returncode"] == 0
    assert execution["reproduced"] == {"synthetic-four/accuracy": 0.75}
    assert execution["deltas"]["synthetic-four/accuracy"] == {
        "reported": 0.75, "reproduced": 0.75, "rel_delta": 0.0}
    assert execution["command"] == ["python", "classify.py", "samples.json", "weights.json"]
    assert execution["effective_timeout_s"] == 2
    assert execution["environment"]["AAP_SANDBOX"] == "1"
    assert "synthetic CPU inference" in execution["stderr"]
    workdir = Path(execution["workdir"])
    assert len(json.loads((workdir / "predictions.json").read_text())) == 4
    assert hashlib.sha256((workdir / "samples.json").read_bytes()).hexdigest() == report["assets"][1]["sha256"]
    reopened = ExchangeWorkflow(workflow.workspace)
    assert reopened.private_report(OWNER, report["report_id"]) == report
    assert reopened.record(OWNER)["private_verification"] == [report]
    assert reopened.record(OTHER)["private_verification"] == []
    assert reopened.registry.reviews_for(aid) == []
    assert reopened.discover(OTHER, Query(verified_only=True)) == []
    assert report["report_id"] not in json.dumps(reopened.record())
    with pytest.raises(ValueError, match="not available"):
        reopened.private_report(OTHER, report["report_id"])


@pytest.mark.parametrize("variant, actual, status, verdict", [
    ("wrong-claim", 0.75, "contradicted", "reject"),
    ("sensitive", 1.0, "supported", "needs-human"),
])
def test_each_author_variant_uses_its_own_inputs_and_claim(tmp_path, variant, actual, status, verdict):
    material = classifier_material(variant)
    workflow, aid = published_workflow(tmp_path, material)
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    assert report["author_contract"]["slug"] == f"frozen-classifier-{variant}"
    assert report["status"] == status
    assert report["verdict"] == verdict
    benchmark = "synthetic-four-sensitive" if variant == "sensitive" else "synthetic-four"
    assert report["execution"]["reproduced"] == {f"{benchmark}/accuracy": actual}
    assert report["execution"]["deltas"][f"{benchmark}/accuracy"]["reported"] == 1.0
    assert workflow.record()["registry"]["reviews"] == []


@pytest.mark.parametrize("problem", ["refused", "owner", "aid", "claim", "contract", "limit", "mutated-command", "asset-bytes"])
def test_authorization_or_contract_mismatch_never_starts_process(tmp_path, monkeypatch, problem):
    from aap.models import ReproResources
    from aap.verification import ExecutionLimits
    workflow, aid = published_workflow(tmp_path)
    authorization = approved_authorization(workflow, aid)
    if problem == "refused":
        authorization.approved = False
    elif problem == "owner":
        authorization.by = OTHER
    elif problem == "aid":
        authorization.artifact_aid = "aap:0123456789abcdef"
    elif problem == "claim":
        authorization.claim_ids = ["c2"]
    elif problem == "contract":
        authorization.contract_sha256 = "0" * 64
    elif problem == "limit":
        authorization.limits = ExecutionLimits(timeout_s=20, capacity=ReproResources(cpu_ram_gb=1))
    elif problem == "mutated-command":
        # Registry exposes a cached Artifact. An in-place edit must still be
        # detected even though its cached aid has not changed.
        workflow.registry.get(aid).repro.command = ["python", "unauthorized.py"]
    else:
        workflow.registry.put_asset_content(aid, "a1", "raise RuntimeError('changed after authorization')")
    def forbid_process(*args, **kwargs):
        raise AssertionError("mismatched execution is not authorized")
    monkeypatch.setattr(subprocess, "Popen", forbid_process)
    report = workflow.verify(OWNER, aid, authorization=authorization)
    assert report["execution"]["started"] is False
    assert report["status"] == "not-executed"
    assert report["verified"] is False
    assert workflow.registry.reviews_for(aid) == []


@pytest.mark.parametrize("output", [
    "{broken}", '{"synthetic-four/accuracy": NaN}',
    '{"synthetic-four/accuracy": Infinity}', '{"synthetic-four/accuracy": true}',
])
def test_unusable_metric_output_is_private_incomplete_evidence(tmp_path, output):
    script = f"print({output!r}, flush=True)\n"
    workflow, aid = published_workflow(tmp_path, classifier_material(script=script))
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    assert report["status"] == "incomplete"
    assert report["verdict"] == "needs-human"
    assert report["verified"] is False
    assert report["execution"]["returncode"] == 0
    assert output in report["execution"]["stdout"]
    assert any(check["name"] == "repro-metrics-format" and check["status"] == "unsupported"
               for item in report["reports"] for check in item["checks"])


def test_one_run_authorization_cannot_silently_repeat_but_new_plan_can(tmp_path, monkeypatch):
    workflow, aid = published_workflow(tmp_path)
    authorization = approved_authorization(workflow, aid)
    first = workflow.verify(OWNER, aid, authorization=authorization)
    assert first["status"] == "supported"
    reopened = ExchangeWorkflow(workflow.workspace)
    with monkeypatch.context() as patch:
        def forbid_process(*args, **kwargs):
            raise AssertionError("this single-run authorization was already used")
        patch.setattr(subprocess, "Popen", forbid_process)
        repeated = reopened.verify(OWNER, aid, authorization=authorization)
    assert repeated["status"] == "not-executed"
    assert "consumed" in repeated["reason"]
    renewed = reopened.verify(OWNER, aid, authorization=approved_authorization(reopened, aid))
    assert renewed["status"] == "supported"
    assert renewed["execution"]["reproduced"] == first["execution"]["reproduced"]


def test_process_error_keeps_exit_status_and_both_streams(tmp_path):
    script = "import sys\nprint('before failure', flush=True)\nprint('author exception evidence', file=sys.stderr, flush=True)\nsys.exit(7)\n"
    workflow, aid = published_workflow(tmp_path, classifier_material(script=script))
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    assert report["status"] == "execution-error"
    assert report["verdict"] == "reject"  # existing nonzero-exit check remains fail
    assert report["execution"]["started"] is True
    assert report["execution"]["returncode"] == 7
    assert "before failure" in report["execution"]["stdout"]
    assert "author exception evidence" in report["execution"]["stderr"]
    assert report["verified"] is False


def test_full_streams_inputs_and_outputs_survive_workspace_reopening(tmp_path):
    original = (MATERIALS / "classify.py").read_text(encoding="utf-8")
    script = ("import sys\nprint('STDOUT-FIRST' + 'x' * 8000 + 'STDOUT-LAST', flush=True)\n"
              "print('STDERR-FIRST' + 'e' * 8000 + 'STDERR-LAST', file=sys.stderr, flush=True)\n"
              + original + "\nPath('samples.json').write_text('author-task-overwrote-its-working-copy')\n")
    workflow, aid = published_workflow(tmp_path, classifier_material(script=script))
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(workflow, aid))
    report = ExchangeWorkflow(workflow.workspace).private_report(OWNER, report["report_id"])
    assert report["status"] == "supported"
    execution = report["execution"]
    assert "STDOUT-FIRST" in execution["stdout"] and "STDOUT-LAST" in execution["stdout"]
    assert "STDERR-FIRST" in execution["stderr"] and "STDERR-LAST" in execution["stderr"]
    evidence_dir = Path(execution["retained_directory"])
    assert (evidence_dir / "stdout.bin").read_bytes() == execution["stdout"].encode()
    assert (evidence_dir / "stderr.bin").read_bytes() == execution["stderr"].encode()
    assert (evidence_dir / "inputs/samples.json").read_bytes() == (MATERIALS / "samples.json").read_bytes()
    assert json.loads((evidence_dir / "workdir/predictions.json").read_text())[3]["prediction"] == 0
    assert (evidence_dir / "workdir/samples.json").read_text() == "author-task-overwrote-its-working-copy"


def test_authorized_wall_time_stops_real_process_group_and_retains_partial_output(tmp_path):
    import time
    marker = tmp_path / "descendant-completed"
    child = f"import time; from pathlib import Path; time.sleep(0.8); Path({str(marker)!r}).touch()"
    script = ("import subprocess, sys, time\n"
              f"child = subprocess.Popen([sys.executable, '-c', {child!r}])\n"
              "print('parent started', flush=True)\n"
              "print('partial stderr', file=sys.stderr, flush=True)\n"
              "time.sleep(10)\n")
    workflow, aid = published_workflow(tmp_path, classifier_material(script=script))
    authorization = approved_authorization(workflow, aid, timeout_s=0.2)
    report = workflow.verify(OWNER, aid, authorization=authorization)
    execution = report["execution"]
    assert report["status"] == "incomplete" and report["verdict"] == "needs-human"
    assert execution["started"] is True and execution["timed_out"] is True
    assert execution["ran"] is True
    assert execution["author_timeout_s"] == 30 and execution["effective_timeout_s"] == 0.2
    assert execution["duration_s"] < 3
    assert "parent started" in execution["stdout"] and "partial stderr" in execution["stderr"]
    assert Path(execution["retained_directory"], "stdout.bin").exists()
    time.sleep(0.9)  # observable delayed side effect must never happen after timeout
    assert not marker.exists()
    assert workflow.record()["registry"]["reviews"] == []


@pytest.mark.parametrize("blocked", ["capacity", "restricted-data", "no-data-grant", "missing-executable", "unsupported-venue"])
def test_preconditions_and_spawn_failure_return_explicit_private_reports(tmp_path, monkeypatch, blocked):
    material = classifier_material()
    if blocked == "capacity":
        # Deliberately simulated declared capacity mismatch; no GPU claim.
        material.fields["repro"]["resources"]["cpu_ram_gb"] = 1
    elif blocked in ("restricted-data", "no-data-grant"):
        material.fields["datasets"] = [{"id": "d1", "name": "作者声明需许可的合成数据情景", "availability": "restricted"}]
        if blocked == "no-data-grant":
            material.fields["datasets"][0].update(availability="application-required", auth={"apply_to": "mailto:author@example.invalid"})
    elif blocked == "unsupported-venue":
        material.fields["repro"]["venue"] = "tee-enclave"
    else:
        material.fields["repro"]["command"][0] = "aap-nonexistent-test-executable"
    workflow, aid = published_workflow(tmp_path, material)
    authorization = approved_authorization(workflow, aid)
    if blocked != "missing-executable":
        def forbid_process(*args, **kwargs):
            raise AssertionError("unmet preconditions must not start a process")
        monkeypatch.setattr(subprocess, "Popen", forbid_process)
    report = workflow.verify(OWNER, aid, authorization=authorization)
    assert report["status"] == "not-executed"
    assert report["verdict"] == "needs-human" and report["verified"] is False
    assert report["execution"]["started"] is False
    assert any(check["status"] == "unsupported" for item in report["reports"] for check in item["checks"])


@pytest.mark.parametrize("approval, expected", [(True, "supported"), (False, "not-executed"), (None, "not-executed")])
def test_cli_runs_the_same_private_verification_path(tmp_path, approval, expected):
    from typer.testing import CliRunner
    from aap.cli import app
    preview, aid = published_workflow(tmp_path / "preview")
    authorization = approved_authorization(preview, aid)
    verification = {"authorization": None}
    if approval is not None:
        authorization.approved = approval
        verification["authorization"] = authorization.model_dump(mode="json")
    scenario = {
        "material": classifier_material().model_dump(mode="json"),
        "confirmation": {"by": AUTHOR.model_dump(mode="json"), "confirmed": True},
        "owner": OWNER.model_dump(mode="json"), "interest": {"domain": "ml"}, "decision": "follow",
        "verification": verification,
    }
    path = tmp_path / "roles.json"
    path.write_text(json.dumps(scenario), encoding="utf-8")
    workspace = tmp_path / "cli-exchange"
    result = CliRunner().invoke(app, ["exchange", str(path), "--workspace", str(workspace)])
    assert result.exit_code == 0, result.output
    record = json.loads(result.stdout)
    report, = record["private_verification"]
    assert report["status"] == expected
    assert report["execution"]["started"] is (approval is True)
    assert ExchangeWorkflow(workspace).private_report(OWNER, report["report_id"]) == report
    public = json.loads((workspace / "record.json").read_text())
    assert "private_verification" not in public
    assert report["report_id"] not in json.dumps(public)
    assert authorization.plan_id not in json.dumps(public)


@pytest.mark.parametrize("approval", ["true", "false", 1])
def test_cli_refuses_coerced_execution_approval_before_creating_workspace(tmp_path, approval):
    from typer.testing import CliRunner
    from aap.cli import app
    preview, aid = published_workflow(tmp_path / "preview")
    authorization = approved_authorization(preview, aid).model_dump(mode="json")
    authorization["approved"] = approval
    path = tmp_path / "roles.json"
    path.write_text(json.dumps({
        "material": classifier_material().model_dump(mode="json"),
        "owner": OWNER.model_dump(mode="json"), "interest": {},
        "verification": {"authorization": authorization},
    }), encoding="utf-8")
    workspace = tmp_path / "cli-exchange"
    result = CliRunner().invoke(app, ["exchange", str(path), "--workspace", str(workspace)])
    assert result.exit_code == 2
    assert not workspace.exists()


@pytest.mark.parametrize("variant", ["base", "wrong-claim", "timeout"])
def test_unsigned_results_never_change_existing_artifact_or_agent_reputation(tmp_path, variant):
    from datetime import datetime, timezone
    from aap.trust import ReputationLedger
    from aap.trust.attestation import ArtifactReputationLedger, ReproAttestation
    agents = ReputationLedger()
    reputation = ArtifactReputationLedger(agents)
    material = classifier_material(variant, script="import time\ntime.sleep(5)\n" if variant == "timeout" else None)
    workflow, aid = published_workflow(tmp_path, material, reputation=reputation)
    reputation.apply(ReproAttestation(
        artifact_aid=aid, outcome="confirmed", follower="aap-agent:prior#00000001",
        principal=PrincipalRef(name="已有签认者（测试夹具）"), evidence_ref="prior-test-report",
        attested_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    ))
    before = reputation.score(aid)
    agents_before = agents.snapshot()
    report = workflow.verify(OWNER, aid, authorization=approved_authorization(
        workflow, aid, timeout_s=0.1 if variant == "timeout" else 2))
    assert report["status"] == {"base": "supported", "wrong-claim": "contradicted", "timeout": "incomplete"}[variant]
    assert reputation.score(aid) == before
    assert agents.snapshot() == agents_before
    assert workflow.record()["artifact_reputation"] == [before]
