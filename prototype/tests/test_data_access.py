"""v1.3 — dataset availability declarations, data-access grants, L2 preconditions,
and the fail/unsupported semantic split."""

import hashlib

import pytest
from pydantic import ValidationError

from aap.models import (Actor, Artifact, Asset, AssetType, Claim, ClaimType,
                        DataAccessAuth, DatasetAvailability, DatasetDeclaration,
                        DatasetManifest, MetricReport, ReproSpec)
from aap.registry import Registry
from aap.trust import ReputationLedger, ReviewPipeline
from aap.trust.data_access import (DataGrantLedger, DataRequest,
                                   resolve_data_access)
from aap.verify.repro import check_l2


def _dataset(availability: DatasetAvailability, **kw) -> DatasetDeclaration:
    base = dict(id="d1", name="eval-set", role="eval",
                availability=availability)
    base.update(kw)
    if availability is DatasetAvailability.embedded:
        base.setdefault("location", "inline:eval.json")
        base.setdefault("sha256", "a" * 64)
    if availability is DatasetAvailability.downloadable:
        base.setdefault("location", "https://example.org/eval.parquet")
        base.setdefault("sha256", "b" * 64)
    if availability is DatasetAvailability.api:
        base.setdefault("location", "https://example.org/api/score")
    if availability is DatasetAvailability.application_required:
        base.setdefault("auth", DataAccessAuth(apply_to="mailto:steward@example.org"))
    if availability is DatasetAvailability.restricted:
        base.setdefault("manifest", DatasetManifest(
            content_hash="c" * 64, curator="hospital-x stewardship"))
    return DatasetDeclaration(**base)


def _script_artifact(script: str, datasets: list[DatasetDeclaration],
                     timeout: int = 60) -> Artifact:
    digest = hashlib.sha256(script.encode()).hexdigest()
    return Artifact(
        slug="private-data-paper", title="t", abstract_human="a",
        domain="cv.classification", research_problem="p", contributions=["c"],
        authors=[Actor(name="author")],
        claims=[Claim(id="c1", type=ClaimType.performance, statement="s",
                      metrics=[MetricReport(benchmark="bench", metric="acc", value=91.2)])],
        assets=[Asset(id="a1", type=AssetType.repro_script, uri="inline:repro.py",
                      sha256=digest)],
        limitations=["synthetic test artifact"],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        timeout_s=timeout, expect_metrics=["bench/acc"]),
        datasets=datasets,
    )


OK_SCRIPT = "import json; print(json.dumps({'bench/acc': 91.2}))"
CRASH_SCRIPT = "raise SystemExit(3)"
HANG_SCRIPT = "import time; time.sleep(30); print('{}')"
NOJSON_SCRIPT = "print('hello world')"


def _register(registry: Registry, art: Artifact, script: str) -> Artifact:
    aid = registry.register(art)
    registry.put_asset_content(aid, "a1", script)
    return registry.get(aid)


# ---- declaration shape ------------------------------------------------------

def test_availability_shape_requirements():
    with pytest.raises(ValidationError, match="location"):
        DatasetDeclaration(id="d1", name="x", availability=DatasetAvailability.downloadable)
    with pytest.raises(ValidationError, match="sha256"):
        DatasetDeclaration(id="d1", name="x", availability=DatasetAvailability.embedded,
                           location="inline:e.bin")
    with pytest.raises(ValidationError, match="auth"):
        DatasetDeclaration(id="d1", name="x",
                           availability=DatasetAvailability.application_required)
    _dataset(DatasetAvailability.restricted)  # manifest-only is well-formed


def test_aid_stable_across_extension():
    """Artifacts that do not use the new fields keep their pre-v1.3 identity."""
    plain = _script_artifact(OK_SCRIPT, [])
    assert "datasets" not in plain.core_payload()
    twin = plain.model_copy(deep=True)
    twin.datasets = []  # explicitly empty == absent (documented collision edge)
    assert plain.aid == twin.aid
    with_ds = plain.model_copy(deep=True)
    with_ds.datasets = [_dataset(DatasetAvailability.restricted)]
    assert with_ds.aid != plain.aid          # real declarations change identity


# ---- preconditions & routing ------------------------------------------------

def test_restricted_data_routes_to_human_not_reject(tmp_path):
    reg = Registry(tmp_path / "s")
    art = _register(reg, _script_artifact(OK_SCRIPT,
                     [_dataset(DatasetAvailability.restricted)]), OK_SCRIPT)
    res = ReviewPipeline(reg, ReputationLedger()).review(art, max_level=3)
    assert res.verdict.value == "needs-human"      # unsupported, NOT reject
    pre = next(c for c in res.reports[1].checks if c.name == "data-preconditions")
    assert pre.status.value == "unsupported" and "data-access:restricted" in pre.detail
    assert res.verified is False


def test_application_required_needs_grant_then_upgrades(tmp_path):
    reg = Registry(tmp_path / "s")
    grants = DataGrantLedger(tmp_path / "s")
    art = _register(reg, _script_artifact(OK_SCRIPT,
                     [_dataset(DatasetAvailability.application_required)]), OK_SCRIPT)
    pipe = ReviewPipeline(reg, ReputationLedger(), grants=grants)

    no_grant = pipe.review(art, max_level=3)
    assert no_grant.verdict.value == "needs-human"
    pre = next(c for c in no_grant.reports[1].checks if c.name == "data-preconditions")
    assert "application-required" in pre.detail

    grants.issue(art.aid, "d1", grantee="aap-agent:prover#1")
    with_grant = pipe.review(art, reviewer_ids={2: ["aap-agent:prover#1"]}, max_level=3)
    assert with_grant.verdict.value == "needs-human"   # honest → L4 triage
    assert with_grant.verified is True                 # contract ran and matched
    ev = next(c for c in with_grant.reports[1].checks if c.name == "repro-match::bench/acc")
    assert ev.status.value == "pass"


def test_expired_grant_does_not_unlock(tmp_path):
    from aap.trust.data_access import DataGrant
    reg = Registry(tmp_path / "s")
    grants = DataGrantLedger(tmp_path / "s")
    art = _register(reg, _script_artifact(OK_SCRIPT,
                     [_dataset(DatasetAvailability.application_required)]), OK_SCRIPT)
    stale = DataGrant(artifact_aid=art.aid, dataset_id="d1", grantee="aap-agent:prover#1",
                      scope="x", nonce="n", granted_at="2020-01-01T00:00:00+00:00",
                      expires_at="2020-02-01T00:00:00+00:00")
    grants.grants.append(stale)
    access = resolve_data_access(art, "aap-agent:prover#1", grants)
    assert access["d1"]["resolvable"] is False


def test_embedded_data_allows_normal_l2(tmp_path):
    reg = Registry(tmp_path / "s")
    art = _register(reg, _script_artifact(OK_SCRIPT,
                     [_dataset(DatasetAvailability.embedded)]), OK_SCRIPT)
    res = ReviewPipeline(reg, ReputationLedger()).review(art, max_level=3)
    assert res.verified is True and res.verdict.value == "needs-human"


# ---- the fail / unsupported split -------------------------------------------

def test_numeric_contradiction_still_rejects(tmp_path):
    reg = Registry(tmp_path / "s")
    lying = OK_SCRIPT.replace("91.2", "80.0")
    art = _register(reg, _script_artifact(lying,
                     [_dataset(DatasetAvailability.embedded)]), lying)
    res = ReviewPipeline(reg, ReputationLedger()).review(art, max_level=3)
    assert res.verdict.value == "reject"           # fabrication signal stays fatal


def test_timeout_escalates_instead_of_rejecting(tmp_path):
    reg = Registry(tmp_path / "s")
    art = _register(reg, _script_artifact(HANG_SCRIPT,
                     [_dataset(DatasetAvailability.embedded)], timeout=2), HANG_SCRIPT)
    res = ReviewPipeline(reg, ReputationLedger()).review(art, max_level=3)
    assert res.verdict.value == "needs-human"      # v1.3: was reject in v1.2
    run = next(c for c in res.reports[1].checks if c.name == "repro-run")
    assert run.status.value == "unsupported" and "execution not possible" in run.detail


def test_no_usable_metrics_escalates(tmp_path):
    reg = Registry(tmp_path / "s")
    art = _register(reg, _script_artifact(NOJSON_SCRIPT,
                     [_dataset(DatasetAvailability.embedded)]), NOJSON_SCRIPT)
    res = ReviewPipeline(reg, ReputationLedger()).review(art, max_level=3)
    assert res.verdict.value == "needs-human"


def test_declared_metric_not_produced_escalates(tmp_path):
    reg = Registry(tmp_path / "s")
    partial = "import json; print(json.dumps({'other/metric': 1.0}))"
    art = _register(reg, _script_artifact(partial,
                     [_dataset(DatasetAvailability.embedded)]), partial)
    checks, _ = check_l2(art, reg)
    match = next(c for c in checks if c.name == "repro-match::bench/acc")
    assert match.status.value == "unsupported"     # not produced ≠ contradicted


def test_undeclared_missing_data_crashes_contract_rejects(tmp_path):
    """Author ships a contract that crashes on undeclared data — that is a
    contract violation (dishonest availability), not an environmental gap."""
    reg = Registry(tmp_path / "s")
    art = _register(reg, _script_artifact(CRASH_SCRIPT,
                     [_dataset(DatasetAvailability.embedded)]), CRASH_SCRIPT)
    res = ReviewPipeline(reg, ReputationLedger()).review(art, max_level=3)
    assert res.verdict.value == "reject"


# ---- grants as protocol objects ---------------------------------------------

def test_grant_ledger_persists_and_request_renders(tmp_path):
    grants = DataGrantLedger(tmp_path / "g1")
    g = grants.issue("aap:abc", "d1", grantee="aap-agent:prover#1", days=7)
    assert g.active()
    reloaded = DataGrantLedger(tmp_path / "g1")
    assert reloaded.active_grant("aap:abc", "d1", "aap-agent:prover#1").nonce == g.nonce

    req = DataRequest(requester="aap-agent:prover#1", artifact_aid="aap:abc", dataset_id="d1")
    assert "data-access request" in req.render(
        _script_artifact(OK_SCRIPT, [_dataset(DatasetAvailability.application_required)]))


def test_l1_reports_dataset_declarations(registry):
    from aap.verify.static_checks import check_l1
    art = registry.by_slug("effnet-lite-v2")  # no declarations → check not emitted
    assert all(c.name != "dataset-declaration" for c in check_l1(art, registry))
