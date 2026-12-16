"""Role-observable publication and attention through the controlled workflow."""

import hashlib
import json
import subprocess
from datetime import datetime, timezone

import pytest

from aap.models import MetricFilter, PrincipalRef, Query
from aap.workflow import AuthorMaterial, ExchangeWorkflow
from aap.trust import ReputationLedger
from aap.trust.attestation import ArtifactReputationLedger, ReproAttestation


AUTHOR = PrincipalRef(name="演示作者甲")
OWNER = PrincipalRef(name="演示研究者乙")


def author_material():
    # This command is deliberately never executed by publication/discovery.
    script = "from pathlib import Path\nPath('EXECUTED').touch()\n"
    return AuthorMaterial(
        provided_by=AUTHOR,
        source="作者主动提供的合成分类示例；身份与人类动作由脚本模拟",
        fields={
            "slug": "controlled-classifier",
            "title": "合成分类示例",
            "abstract_human": "固定参数分类的受控演示，不是外部论文结果。",
            "domain": "ml.classification",
            "research_problem": "固定阈值能否区分这组合成输入？",
            "contributions": ["明确记录合成输入上的作者报告值"],
            "authors": [{"name": AUTHOR.name}],
            "keywords": ["synthetic", "classifier"],
            "claims": [{
                "id": "c1", "type": "performance",
                "statement": "作者报告合成样本上的 accuracy 为 0.75；尚未验证。",
                "metrics": [{"benchmark": "synthetic-four", "metric": "accuracy", "value": 0.75}],
                "evidence": ["a1"],
            }],
            "methods": [{"id": "m1", "name": "固定阈值", "description": "按作者给定阈值分类。"}],
            "assets": [{"id": "a1", "type": "repro-script", "uri": "inline:repro.py",
                        "sha256": hashlib.sha256(script.encode()).hexdigest()}],
            "repro": {"command": ["python", "repro.py"], "entrypoint_asset": "a1",
                      "expect_metrics": ["synthetic-four/accuracy"]},
        },
        inline_contents={"a1": script},
    )


def test_author_confirmation_controls_formal_discovery(tmp_path):
    workspace = tmp_path / "exchange"
    workflow = ExchangeWorkflow(workspace)
    query = Query(domain="ml")
    draft = workflow.prepare(author_material())
    assert draft.gaps == []
    assert workflow.discover(OWNER, query) == []

    pending = workflow.publish(draft.draft_id, confirmed=False, by=AUTHOR)
    assert pending["status"] == "awaiting-confirmation"
    assert workflow.discover(OWNER, query) == []

    published = workflow.publish(draft.draft_id, confirmed=True, by=AUTHOR)
    assert published["status"] == "published"
    aid = published["aid"]
    assert workflow.registry.get(aid).research_problem == "固定阈值能否区分这组合成输入？"
    assert [item["aid"] for item in workflow.discover(OWNER, query)] == [aid]

    reopened = ExchangeWorkflow(workspace)
    assert [item["aid"] for item in reopened.discover(OWNER, query)] == [aid]


@pytest.mark.parametrize("gap", ["authors", "metric-value", "repro", "external-evidence",
                                 "identity", "missing-inline", "wrong-inline", "unknown-inline"])
def test_unpublishable_material_stays_a_draft(tmp_path, gap):
    material = author_material()
    if gap == "authors":
        del material.fields["authors"]
    elif gap == "metric-value":
        del material.fields["claims"][0]["metrics"][0]["value"]
    elif gap == "repro":
        del material.fields["repro"]
    elif gap == "external-evidence":
        del material.fields["repro"]
        material.fields["evidence_provenance"] = "external-evidence"
    elif gap == "identity":
        material.fields["authors"] = [{"name": "其他作者"}]
    elif gap == "missing-inline":
        material.inline_contents.clear()
    elif gap == "wrong-inline":
        material.inline_contents["a1"] = "different bytes"
    else:
        material.inline_contents["unattached"] = "undeclared asset"

    original = material.model_dump(mode="json")
    workflow = ExchangeWorkflow(tmp_path / "exchange")
    draft = workflow.prepare(material)
    assert draft.gaps
    assert draft.material.model_dump(mode="json") == original
    assert workflow.publish(draft.draft_id, confirmed=True, by=AUTHOR)["status"] == "blocked"
    assert workflow.discover(OWNER, Query()) == []
    assert workflow.record()["registry"]["artifacts"] == []


def test_confirmation_must_come_from_the_material_provider(tmp_path):
    workflow = ExchangeWorkflow(tmp_path / "exchange")
    material = author_material()
    draft = workflow.prepare(material)
    # Editing caller-owned snapshots must not alter what the author confirms.
    material.fields["title"] = "changed after drafting"
    draft.material.fields["title"] = "changed returned draft"
    refused = workflow.publish(draft.draft_id, confirmed=True, by=OWNER)
    assert refused["status"] == "blocked"
    assert workflow.discover(OWNER, Query()) == []
    published = workflow.publish(draft.draft_id, confirmed=True, by=AUTHOR)
    assert workflow.registry.get(published["aid"]).title == "合成分类示例"


def test_discovery_traces_problem_methods_reported_effects_and_interest(tmp_path):
    workflow = ExchangeWorkflow(tmp_path / "exchange")
    draft = workflow.prepare(author_material())
    aid = workflow.publish(draft.draft_id, confirmed=True, by=AUTHOR)["aid"]
    query = Query(domain="ml", keywords=["synthetic"], metric_filters=[
        MetricFilter(benchmark="synthetic-four", metric="accuracy", value=0.7),
    ])
    recommendation, = workflow.discover(OWNER, query)
    assert recommendation["problem"] == {
        "text": "固定阈值能否区分这组合成输入？",
        "source": {"artifact_aid": aid, "field": "research_problem"},
    }
    assert recommendation["methods"] == [{
        "name": "固定阈值", "description": "按作者给定阈值分类。",
        "source": f"{aid}#method=m1",
    }]
    effect, = recommendation["reported_effects"]
    assert effect["source"] == f"{aid}#claim=c1"
    assert effect["status"] == "author-reported"
    assert effect["metrics"][0]["value"] == 0.75
    assert recommendation["match"]["query"] == query.model_dump(mode="json")
    assert recommendation["match"]["matched_metrics"] == {"synthetic-four/accuracy": 0.75}
    assert any("domain" in reason for reason in recommendation["match"]["why"])
    assert workflow.discover(OWNER, Query(domain="nlp")) == []
    assert workflow.discover(OWNER, Query(metric_filters=[
        MetricFilter(benchmark="synthetic-four", metric="accuracy", value=0.8),
    ])) == []
    assert workflow.discover(OWNER, Query(verified_only=True)) == []


@pytest.mark.parametrize("decision, expected_attention", [("decline", 0), ("follow", 1)])
def test_owner_choice_never_executes_or_changes_reputation(tmp_path, monkeypatch, decision, expected_attention):
    agents = ReputationLedger()
    reputation = ArtifactReputationLedger(agents)
    workflow = ExchangeWorkflow(tmp_path / "exchange", reputation=reputation)
    draft = workflow.prepare(author_material())
    aid = workflow.publish(draft.draft_id, confirmed=True, by=AUTHOR)["aid"]
    # Pre-existing synthetic evidence makes an accidental reset visible, too.
    reputation.apply(ReproAttestation(
        artifact_aid=aid, outcome="confirmed", follower="aap-agent:prior#00000001",
        principal=PrincipalRef(name="已有签认者（测试夹具）"), evidence_ref="prior-test-report",
        attested_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    ))
    before = reputation.score(aid)
    agents_before = agents.snapshot()
    spawned = []

    def forbid_process(*args, **kwargs):
        spawned.append(args)
        raise AssertionError("publication and attention must not start a reproduction process")

    monkeypatch.setattr(subprocess, "Popen", forbid_process)
    workflow.discover(OWNER, Query(domain="ml"))
    result = workflow.choose(OWNER, aid, decision=decision)
    record = workflow.record()
    assert result["decision"] == decision
    assert result["verification"] == "not-requested"
    assert len(record["attention"]) == expected_attention
    if expected_attention:
        assert record["attention"][0]["artifact_aid"] == aid
        assert record["attention"][0]["owner"] == OWNER.model_dump(mode="json")
        workflow.choose(OWNER, aid, decision="follow")
        assert len(workflow.record()["attention"]) == 1
    assert spawned == []
    assert workflow.registry.reviews_for(aid) == []
    assert reputation.score(aid) == before
    assert agents.snapshot() == agents_before
    assert record["artifact_reputation"] == [before]
    assert ExchangeWorkflow(workflow.workspace).record()["attention"] == record["attention"]


@pytest.mark.parametrize("confirmed, decision, published, followed", [
    (None, "follow", 0, 0), (False, "follow", 0, 0),
    (True, "decline", 1, 0), (True, "follow", 1, 1), (True, None, 1, 0),
])
def test_cli_drives_explicit_roles_and_exports_steps(tmp_path, confirmed, decision, published, followed):
    from typer.testing import CliRunner
    from aap.cli import app

    material = author_material().model_dump(mode="json")
    repro = material["fields"].pop("repro")
    scenario = {"material": material, "author_completion": {"repro": repro},
                "owner": OWNER.model_dump(mode="json"), "interest": {"domain": "ml"},
                "decision": decision}
    if confirmed is not None:
        scenario["confirmation"] = {"by": AUTHOR.model_dump(mode="json"), "confirmed": confirmed}
    path = tmp_path / "roles.json"
    path.write_text(json.dumps(scenario), encoding="utf-8")
    workspace = tmp_path / "exchange"
    result = CliRunner().invoke(app, ["exchange", str(path), "--workspace", str(workspace)])
    assert result.exit_code == 0, result.output
    record = json.loads(result.stdout)
    assert json.loads((workspace / "record.json").read_text(encoding="utf-8")) == record
    assert len(record["registry"]["artifacts"]) == published
    assert len(record["attention"]) == followed
    drafts = list(record["drafts"].values())
    assert drafts[0]["gaps"]  # absent author conditions were not guessed
    assert drafts[1]["gaps"] == []  # only the explicit author supplement supplies them
    discoveries = [step for step in record["steps"] if step["kind"] == "discovery"]
    assert discoveries[0]["recommendations"] == []
    assert len(discoveries[-1]["recommendations"]) == published
    assert "no real identity verification" in record["simulation"]["identity"]
    assert all(score["n_principals"] == 0 for score in record["artifact_reputation"])


@pytest.mark.parametrize("use_existing_store", [False, True])
def test_cli_preserves_existing_user_store(tmp_path, registry, store, monkeypatch, use_existing_store):
    from typer.testing import CliRunner
    from aap.cli import app
    from aap.registry import Registry

    before = registry.dump_index()
    monkeypatch.setenv("AAP_STORE", str(store))
    path = tmp_path / "roles.json"
    path.write_text(json.dumps({
        "material": author_material().model_dump(mode="json"),
        "confirmation": {"by": AUTHOR.model_dump(mode="json"), "confirmed": True},
        "owner": OWNER.model_dump(mode="json"), "interest": {"domain": "ml"}, "decision": "follow",
    }), encoding="utf-8")
    workspace = store if use_existing_store else tmp_path / "exchange"
    result = CliRunner().invoke(app, ["exchange", str(path), "--workspace", str(workspace)])
    assert result.exit_code == (2 if use_existing_store else 0), result.output
    assert Registry(store).dump_index() == before
    assert all(Registry(store).verify_asset_digest(art.aid, "a1") for art in registry.all())


@pytest.mark.parametrize("value", ["true", "false", 1])
def test_cli_rejects_coerced_author_confirmation(tmp_path, value):
    from typer.testing import CliRunner
    from aap.cli import app

    path = tmp_path / "roles.json"
    path.write_text(json.dumps({
        "material": author_material().model_dump(mode="json"),
        "confirmation": {"by": AUTHOR.model_dump(mode="json"), "confirmed": value},
        "owner": OWNER.model_dump(mode="json"), "interest": {},
    }), encoding="utf-8")
    workspace = tmp_path / "exchange"
    result = CliRunner().invoke(app, ["exchange", str(path), "--workspace", str(workspace)])
    assert result.exit_code == 2
    assert not workspace.exists()
