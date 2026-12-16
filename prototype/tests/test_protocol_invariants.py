"""Regression tests for the formal protocol invariants."""

import hashlib

import pytest
from pydantic import ValidationError

from aap.models import Actor, Artifact, Asset, AssetType, CheckResult, CheckStatus, Claim, ClaimType, Dispute, MetricReport, ReviewLevel, Verdict
from aap.search import search
from aap.models import Query
from aap.trust import ArbiterPool, ArbitrationService, ReputationLedger
from aap.trust.pipeline import ReviewPipeline, _verdict_from_checks
from aap.verify.repro import check_l2


def test_inline_asset_requires_digest():
    with pytest.raises(ValidationError):
        Asset(id="a1", type=AssetType.repro_script, uri="inline:run.py")


def test_empty_reproduction_contract_cannot_bypass_metrics(registry):
    art = registry.by_slug("ghostnet-x")
    broken = art.model_copy(deep=True)
    broken.repro.expect_metrics = []
    aid = registry.register(broken)
    registry.put_asset_content(aid, "a1", registry.asset_content(art.aid, "a1"))
    checks, _ = check_l2(broken, registry)
    assert any(c.name == "repro-consistency" and c.status.value == "fail" for c in checks)


def test_materialization_rejects_path_escape(registry, tmp_path):
    art = registry.by_slug("effnet-lite-v2")
    digest = hashlib.sha256(b"print('{}')").hexdigest()
    changed = art.model_copy(deep=True)
    changed.assets[0].uri = "inline:../escape.py"
    changed.assets[0].sha256 = digest
    aid = registry.register(changed)
    registry.put_asset_content(aid, "a1", "print('{}')")
    with pytest.raises(Exception, match="escapes"):
        registry.materialize_inline_assets(aid, tmp_path / "work")


def test_min_verification_filters_unreviewed_artifacts(registry):
    q = Query(min_verification=3)
    assert search(registry, q, verification_levels={}).hits == []


def test_lower_is_better_metric_sorts_ascending(registry):
    q = Query(metric_filters=[{"benchmark": "imagenet-1k", "metric": "params_m", "op": "lte", "value": 30}],
              sort_by="metric-value")
    slugs = [h.artifact.slug for h in search(registry, q).hits]
    assert slugs[0] == "mobilenet-eco"


def test_persisted_ledger_is_loaded(tmp_path):
    path = tmp_path / "reputation.json"
    first = ReputationLedger(path)
    first.record_event("aap-agent:x#1", "review.l2", True, weight=4)
    second = ReputationLedger.load(path)
    assert second.score("aap-agent:x#1", "review.l2") == first.score("aap-agent:x#1", "review.l2")


def test_arbitration_requires_disputant_identities():
    ledger = ReputationLedger()
    pool = ArbiterPool()
    for suffix in ("a", "b", "c"):
        aid = f"aap-agent:judge-{suffix}#0000000{suffix}"
        pool.add(aid, lambda _: Verdict.reject)
        ledger.record_event(aid, "review.l2", True, weight=8)
    service = ArbitrationService(ledger, pool, k=3)
    dispute = Dispute(artifact_aid="aap:0123456789abcdef", level=ReviewLevel.L2,
                      report_ids=["r1", "r2"], reason="unknown reviewers")
    outcome = service.arbitrate(dispute)
    assert outcome.escalated and outcome.decision is Verdict.needs_human


def test_arbitration_requires_qualified_panel():
    ledger = ReputationLedger()
    pool = ArbiterPool()
    pool.add("aap-agent:new#1", lambda _: Verdict.reject)
    service = ArbitrationService(ledger, pool, k=3)
    dispute = Dispute(artifact_aid="aap:0123456789abcdef", level=ReviewLevel.L2,
                      report_ids=["r1", "r2"],
                      disputant_ids=["aap-agent:reviewer1#00000001", "aap-agent:reviewer2#00000002"],
                      reason="insufficient panel")
    outcome = service.arbitrate(dispute)
    assert outcome.escalated and outcome.decision is Verdict.needs_human


def test_unsupported_check_escalates_even_with_other_passing_checks(registry, monkeypatch):
    import aap.trust.pipeline as pipeline_module

    def unavailable(_artifact, _registry, **kwargs):
        return ([CheckResult(name="external-validator", status=CheckStatus.unsupported,
                             detail="validator unavailable"),
                 CheckResult(name="repro-run", status=CheckStatus.pass_, detail="ran")],
                {"ran": True})

    monkeypatch.setattr(pipeline_module, "check_l2", unavailable)
    artifact = registry.by_slug("effnet-lite-v2")
    report = ReviewPipeline(registry, ReputationLedger()).run_l2(artifact, "reviewer")
    assert report.verdict is Verdict.needs_human
    assert report.status_of("external-validator") is CheckStatus.unsupported


def test_no_evidence_cannot_produce_an_accept_verdict():
    for checks in ([], [CheckResult(name="not-applicable", status=CheckStatus.skipped)]):
        assert _verdict_from_checks(checks, fail_is=Verdict.reject) is Verdict.needs_human
    assert _verdict_from_checks([
        CheckResult(name="unavailable", status=CheckStatus.unsupported),
        CheckResult(name="ready", status=CheckStatus.pass_),
    ], fail_is=Verdict.reject) is Verdict.needs_human


def test_zero_reported_metric_uses_documented_denominator(registry):
    artifact = registry.by_slug("effnet-lite-v2").model_copy(deep=True)
    metric = artifact.claims[0].metrics[0]
    metric.value = 0.0
    metric.ci_low = 0.0
    metric.ci_high = 0.0
    aid = registry.register(artifact)
    registry.put_asset_content(aid, "a1", registry.asset_content(registry.by_slug("effnet-lite-v2").aid, "a1"))
    checks, evidence = check_l2(artifact, registry)
    key = f"{metric.benchmark}/{metric.metric}"
    assert evidence["deltas"][key]["rel_delta"] > 1
    assert any(c.name == f"repro-match::{key}" and c.status is CheckStatus.fail for c in checks)


# ---- external-evidence ingestion (v1.2 semantics) -------------------------

def _external_artifact(slug="pwc-entry-1") -> Artifact:
    """Empirical claims without a repro contract — only legal as external evidence."""
    return Artifact(
        slug=slug, title="External leaderboard entry",
        abstract_human="Reported numbers from a third-party archive.",
        domain="cv.classification", research_problem="archived benchmark results",
        contributions=["archived leaderboard result"],
        authors=[Actor(name="PwC archive entrant (author list not in dump)",
                       contribution="numbers as reported in the archive")],
        claims=[Claim(id="c1", type=ClaimType.performance,
                      statement="Top-1 accuracy on ImageNet as archived",
                      metrics=[MetricReport(
                          benchmark="pwc--imagenet", metric="top1-accuracy", value=76.1)])],
        assets=[Asset(id="a1", type=AssetType.doc, uri="https://arxiv.org/abs/0000.0000")],
        limitations=["third-party reported value; no reproduction contract available"],
        evidence_provenance="external-evidence",
    )


def test_external_evidence_envelope_valid_without_repro():
    assert _external_artifact().evidence_provenance == "external-evidence"


def test_submission_without_repro_is_refused_by_schema():
    art = _external_artifact()
    payload = art.model_dump(mode="json")
    payload["evidence_provenance"] = "submission"  # model_copy skips validators
    with pytest.raises(ValidationError, match="reproduction contract"):
        Artifact.model_validate(payload)


def test_external_evidence_routes_to_human_and_never_verifies(registry, pipeline):
    aid = registry.register(_external_artifact())
    result = pipeline.review(registry.get(aid), max_level=3)
    assert result.verdict is Verdict.needs_human          # L2 escalates: no contract
    assert "L2 escalated" in result.rationale
    assert result.verified is False                       # external ≠ verifiable
    l1 = result.reports[0]
    ready = next(c for c in l1.checks if c.name == "reproducibility-readiness")
    assert ready.status is CheckStatus.warn               # visible, not fatal


def test_evidence_provenance_excluded_from_aid():
    art = _external_artifact()
    twin = art.model_copy(update={"evidence_provenance": "submission"},
                          deep=True)
    # submission twin is schema-invalid without a contract, but the *identity*
    # rule is what this test pins down: provenance is bookkeeping, not content.
    assert art.core_payload() == {**twin.core_payload()}


def test_external_evidence_persists_and_reloads(tmp_path):
    from aap.registry import Registry
    reg = Registry(tmp_path / "store")
    aid = reg.register(_external_artifact("pwc-entry-2"))
    reloaded = Registry(tmp_path / "store")
    assert reloaded.get(aid).evidence_provenance == "external-evidence"
