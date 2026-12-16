"""v1.6 semantics: authorship accountability (§4.7), typed environments and
run records (§4.8), artifact reputation via principal-attested reproduction
(§6.8).  These tests pin the draft semantics now implemented in the
prototype — including the anti-abuse rules (principal dedup, follower
weighting, negative events, anti-Goodhart routing exclusion)."""

import hashlib
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from aap.models import (
    CONTRIBUTION_ROLES,
    Actor,
    Artifact,
    Asset,
    AssetType,
    Claim,
    ClaimType,
    EnvironmentBlock,
    EnvironmentHardware,
    EnvironmentSoftware,
    MetricReport,
    PrincipalRef,
    ReproSpec,
    RunRecordDetail,
    SoftwarePackage,
)
from aap.registry import Registry
from aap.trust.attestation import (
    REPRO_ATTEST_ACTIVITY,
    ArtifactReputationLedger,
    AttestationOutcome,
    ReproAttestation,
    refresh_on_attestation,
)
from aap.trust.freshness import VerdictStamp
from aap.trust.reputation import ReputationLedger
from aap.verify.static_checks import check_l1


# ---------------------------------------------------------------- helpers ---

def _metric(env=..., value=90.0):
    kwargs = {} if env is ... else {"environment": env}
    return MetricReport(benchmark="b", metric="acc", value=value, **kwargs)


def _art(metrics=None, authors=None, claims_responsible=None, assets=None):
    claims = [Claim(id="c1", type=ClaimType.performance, statement="s",
                    metrics=metrics or [_metric()],
                    responsible=claims_responsible)]
    if assets is None:
        assets = [Asset(id="a1", type=AssetType.code, uri="https://example.invalid/r.py")]
    return Artifact(
        slug="v16", title="t", abstract_human="a", domain="cv.c",
        research_problem="p", contributions=["c"],
        authors=authors or [Actor(name="A")],
        claims=claims, assets=assets or [], limitations=["x"],
        repro=ReproSpec(command=["python", "r.py"], entrypoint_asset="a1",
                        timeout_s=30, expect_metrics=["b/acc"]))


def _rr_asset(env_snapshot=None, environment_ref="b/acc", sha256=None):
    return Asset(
        id="a2", type=AssetType.run_record, uri="https://logs/x.json",
        sha256=sha256,
        run_record=RunRecordDetail(environment_ref=environment_ref,
                                   config_digest="deadbeef",
                                   env_snapshot=env_snapshot or {}))


def _att(aid, outcome=AttestationOutcome.confirmed, follower="aap-agent:f1",
         principal="P. Incipal", orcid=None, when="2026-04-01T10:00:00+00:00",
         evidence="urn:x"):
    return ReproAttestation(
        artifact_aid=aid, outcome=outcome, follower=follower,
        principal=PrincipalRef(name=principal, orcid=orcid),
        evidence_ref=evidence, attested_at=datetime.fromisoformat(when))


# ----------------------------------------------------------------- §4.7 ----

def test_contribution_vocabulary_and_free_text_supplement():
    assert "experiment-execution" in CONTRIBUTION_ROLES
    assert "reproduction" in CONTRIBUTION_ROLES
    assert len(CONTRIBUTION_ROLES) == 13
    # SHOULD-level: a controlled token and free text both validate
    Actor(name="A", contribution="methodology")
    Actor(name="A", contribution="ran the ablations on GPU nodes")


def test_principal_is_agent_only():
    Actor(name="bot", kind="agent", agent_id="aap-agent:b1",
          principal=PrincipalRef(name="P. Incipal"))
    with pytest.raises(ValidationError, match="principal"):
        Actor(name="A", principal=PrincipalRef(name="A"))


def test_claim_responsibility_must_resolve_to_an_author():
    authors = [Actor(name="A", orcid="0000-0000-0000-0001"),
               Actor(name="bot", kind="agent", agent_id="aap-agent:b1")]
    _art(authors=authors, claims_responsible=["0000-0000-0000-0001"])   # orcid
    _art(authors=authors, claims_responsible=["aap-agent:b1"])          # agent_id
    _art(authors=authors, claims_responsible=["0", "1"])                # indices
    with pytest.raises(ValidationError, match="responsible"):
        _art(authors=authors, claims_responsible=["nobody"])


def test_v16_optional_fields_leave_aid_unchanged():
    """R5/AID equivalence: unset principal / empty responsible / empty
    EnvironmentBlock hash identically to the v1.5 envelope; using them
    changes the AID (they are content once declared)."""
    authors = [Actor(name="A", orcid="0000-0000-0000-0001"),
               Actor(name="bot", kind="agent", agent_id="aap-agent:b1",
                     principal=PrincipalRef(name="P. Incipal"))]
    base = _art()                                                        # no v1.6 fields
    explicit_unset = _art(claims_responsible=None)                       # declared-but-empty
    empty_block = _art(metrics=[_metric(env=EnvironmentBlock())])        # all-empty block
    assert base.aid == explicit_unset.aid == empty_block.aid

    without_principal = _art(authors=[Actor(name="A"),
                                      Actor(name="bot", kind="agent",
                                            agent_id="aap-agent:b1")])
    with_principal = _art(authors=[Actor(name="A"),
                                   Actor(name="bot", kind="agent",
                                         agent_id="aap-agent:b1",
                                         principal=PrincipalRef(name="P"))])
    assert without_principal.aid != with_principal.aid

    typed_env = _art(metrics=[_metric(env=EnvironmentBlock(
        software=EnvironmentSoftware(packages=[SoftwarePackage(name="torch", version="2.4.0")]),
        hardware=EnvironmentHardware(model="jetson-orin-nano", firmware_version="36.2")))])
    assert typed_env.aid != base.aid


# ----------------------------------------------------------------- §4.8 ----

def test_environment_union_forms_and_summary():
    m_dict = _metric(env={"gpu": "A100"})
    assert m_dict.environment_summary() == {"gpu": "A100"}
    block = EnvironmentBlock(
        software=EnvironmentSoftware(container_digest="sha256:1f2e"),
        hardware=EnvironmentHardware(model="jetson-orin-nano", firmware_version="36.2"))
    m_block = _metric(env=block)
    summary = m_block.environment_summary()
    assert summary["software:container_digest"] == "sha256:1f2e"
    assert summary["hardware:model"] == "jetson-orin-nano"
    assert summary["hardware:firmware_version"] == "36.2"


def test_run_record_asset_type_pairing():
    with pytest.raises(ValidationError, match="run-record"):
        Asset(id="a2", type=AssetType.run_record, uri="https://logs")   # no payload
    with pytest.raises(ValidationError, match="run-record"):
        Asset(id="a2", type=AssetType.code, uri="https://code",          # payload elsewhere
              run_record=RunRecordDetail(environment_ref="b/acc", config_digest="d"))


def _l1_with_run_records(tmp_path, rr_assets, metrics):
    reg = Registry(tmp_path / "s")
    script = "print('doc')"
    digest = hashlib.sha256(script.encode()).hexdigest()
    assets = [Asset(id="a1", type=AssetType.repro_script, uri="inline:r.py",
                    sha256=digest)] + rr_assets
    art = _art(metrics=metrics, assets=assets)
    aid = reg.register(art)
    reg.put_asset_content(aid, "a1", script)
    return check_l1(reg.get(aid), reg)


def test_l1_run_record_consistency_pass(tmp_path):
    block = EnvironmentBlock(hardware=EnvironmentHardware(model="jetson-orin-nano",
                                                          firmware_version="36.2"))
    rr = _rr_asset(env_snapshot={"hardware:model": "jetson-orin-nano",
                                 "hardware:firmware_version": "36.2",
                                 "os": "linux-6.6"},                    # extra keys fine
                   sha256="a" * 64)
    checks = _l1_with_run_records(tmp_path, [rr], [_metric(env=block)])
    check = next(c for c in checks if c.name == "run-record-consistency")
    assert check.status.value == "pass"


def test_l1_run_record_consistency_warns_on_mismatch_and_gaps(tmp_path):
    block = EnvironmentBlock(hardware=EnvironmentHardware(model="jetson-orin-nano"))
    # (a) overlapping key disagrees with the declared environment
    mismatch = _rr_asset(env_snapshot={"hardware:model": "rpi-5"}, sha256="b" * 64)
    checks = _l1_with_run_records(tmp_path, [mismatch], [_metric(env=block)])
    check = next(c for c in checks if c.name == "run-record-consistency")
    assert check.status.value == "warn" and "environment mismatch" in check.detail

    # (b) environment_ref names a key the artifact does not declare
    dangling = _rr_asset(environment_ref="b/missing", sha256="c" * 64)
    checks = _l1_with_run_records(tmp_path, [dangling], [_metric(env=block)])
    check = next(c for c in checks if c.name == "run-record-consistency")
    assert check.status.value == "warn" and "unresolved environment_ref" in check.detail

    # (c) run-record asset without any content digest
    no_digest = _rr_asset(sha256=None)
    checks = _l1_with_run_records(tmp_path, [no_digest], [_metric(env=block)])
    check = next(c for c in checks if c.name == "run-record-consistency")
    assert check.status.value == "warn" and "without sha256" in check.detail


def test_l1_without_run_records_has_no_run_record_check(tmp_path):
    """Old artifacts (no run-record assets) get no new obligation — the R5/E2
    discipline: additive checks must not fire on artifacts that don't use them."""
    reg = Registry(tmp_path / "s")
    script = "print('doc')"
    digest = hashlib.sha256(script.encode()).hexdigest()
    art = _art(assets=[Asset(id="a1", type=AssetType.repro_script,
                             uri="inline:r.py", sha256=digest)])
    aid = reg.register(art)
    reg.put_asset_content(aid, "a1", script)
    assert all(c.name != "run-record-consistency" for c in check_l1(reg.get(aid), reg))


# ----------------------------------------------------------------- §6.8 ----

def test_attestation_shape_requires_principal_and_valid_aid():
    aid = "aap:" + "0" * 16
    with pytest.raises(ValidationError):
        ReproAttestation(artifact_aid=aid, outcome=AttestationOutcome.confirmed,
                         follower="aap-agent:f1", evidence_ref="urn:x",
                         attested_at=datetime.now(timezone.utc))        # no principal
    with pytest.raises(ValidationError, match="AID"):
        _att("not-an-aid")


def test_ledger_dedups_per_principal_latest_wins():
    aid = "aap:" + "1" * 16
    ledger = ArtifactReputationLedger(ReputationLedger())
    # two agents of the SAME principal, latest attestation is contradicted
    ledger.apply(_att(aid, follower="aap-agent:f1", principal="P",
                      when="2026-04-01T10:00:00+00:00"))
    ledger.apply(_att(aid, follower="aap-agent:f2", principal="P",
                      outcome=AttestationOutcome.contradicted,
                      when="2026-05-01T10:00:00+00:00"))
    score = ledger.score(aid)
    assert score["n_principals"] == 1                       # Sybil agents: no gain
    assert score["confirmed"] == 0 and score["contradicted"] == 1
    assert score["score"] < 0.5                             # latest (negative) wins

    # an older attestation arriving later changes nothing
    out = ledger.apply(_att(aid, follower="aap-agent:f3", principal="P",
                            when="2026-03-01T10:00:00+00:00"))
    assert out["applied"] is False and out["reason"] == "superseded"
    assert ledger.score(aid)["n_principals"] == 1


def test_ledger_weights_by_follower_reputation():
    """A high-reputation follower's confirmation moves the score more than a
    fresh (0.5-neutral) follower's — weight captured at signing time."""
    agents = ReputationLedger()
    for _ in range(30):
        agents.record_event("aap-agent:senior", REPRO_ATTEST_ACTIVITY, success=True)
    ledger = ArtifactReputationLedger(agents)
    x, y = "aap:" + "2" * 16, "aap:" + "3" * 16
    ledger.apply(_att(x, follower="aap-agent:senior", principal="Senior's PI"))
    ledger.apply(_att(y, follower="aap-agent:rookie", principal="Rookie's PI"))
    assert ledger.score(x)["score"] > ledger.score(y)["score"] > 0.5

    # the signing event also writes back to the follower's own ledger
    assert agents.score("aap-agent:rookie", REPRO_ATTEST_ACTIVITY) > 0.5


def test_ledger_negative_events_are_symmetric():
    ledger = ArtifactReputationLedger(ReputationLedger())
    a, b = "aap:" + "4" * 16, "aap:" + "5" * 16
    ledger.apply(_att(a, principal="P1"))
    ledger.apply(_att(b, principal="P1"))
    ledger.apply(_att(b, principal="P2", outcome=AttestationOutcome.contradicted))
    sa, sb = ledger.score(a), ledger.score(b)
    assert sb["score"] < sa["score"]          # a contradiction is a failure event
    assert sb["n_principals"] == 2 and sb["contradicted"] == 1
    # provenance always ships with the score (anti-Goodhart clause)
    assert set(sb) >= {"score", "n_principals", "confirmed", "contradicted",
                       "follower_reputation"}


def test_confirmed_attestation_refreshes_verdict_stamp():
    aid = "aap:" + "6" * 16
    stamp = VerdictStamp(aid=aid, key="b/acc", issued_on="2026-01-01",
                         corpus_size=100, verdict="pass")
    att = _att(aid, when="2026-04-01T10:00:00+00:00")
    refreshed = refresh_on_attestation(stamp, att)
    assert refreshed.issued_on == "2026-04-01"              # TTL clock restarts
    assert refreshed.corpus_size == 100 and refreshed.verdict == "pass"
    # an attestation older than the stamp never rewinds the clock
    older = refresh_on_attestation(refreshed, _att(aid, when="2025-06-01T10:00:00+00:00"))
    assert older.issued_on == "2026-04-01"
    # contradicted attestations do not refresh — they belong on the dispute path
    with pytest.raises(ValueError, match="dispute"):
        refresh_on_attestation(stamp, _att(aid, outcome=AttestationOutcome.contradicted))


def test_artifact_reputation_never_enters_routing(pipeline, registry):
    """Anti-Goodhart (§6.8 rule 4): attestations may accumulate while the
    review pipeline's verdict stays byte-identical — routing reads only
    check evidence, never reputation aggregates."""
    target = next(a for a in registry.all() if a.slug == "resnet-lite-v1")
    before = pipeline.review(target)
    agents = ReputationLedger()
    ledger = ArtifactReputationLedger(agents)
    for i, outcome in enumerate([AttestationOutcome.confirmed,
                                 AttestationOutcome.confirmed,
                                 AttestationOutcome.contradicted]):
        ledger.apply(_att(target.aid, outcome=outcome, principal=f"P{i}",
                          follower=f"aap-agent:f{i}"))
    assert ledger.score(target.aid)["n_principals"] == 3
    after = pipeline.review(registry.get(target.aid))
    assert after.verdict == before.verdict
    assert after.rationale == before.rationale
    assert after.verified == before.verified


# ------------------------------------------- §6.8 ring-visibility query ----

def _ring_setup(principals, attest_pairs):
    """principals: principal_key -> its artifact aid; attest_pairs: (attester,
    author) tuples meaning the attester's agent confirmed the author's artifact."""
    ledger = ArtifactReputationLedger(ReputationLedger())
    artifact_principals = {aid: {p} for p, aid in principals.items()}
    for i, (attester, author) in enumerate(attest_pairs):
        ledger.apply(_att(principals[author], principal=attester,
                          follower=f"aap-agent:ring{i}",
                          when=f"2026-04-{i + 1:02d}T10:00:00+00:00"))
    return ledger, artifact_principals


def test_ring_query_detects_mutual_cluster():
    principals = {f"R{i}": "aap:" + f"{i}" * 16 for i in range(3)}
    pairs = [(a, b) for a in principals for b in principals if a != b]
    ledger, mapping = _ring_setup(principals, pairs)
    clusters = ledger.mutual_attestation_clusters(mapping)
    assert len(clusters) == 1
    ring = clusters[0]
    assert ring["size"] == 3 and set(ring["members"]) == set(principals)
    assert ring["internal_attestations"] == 6            # every ordered pair
    assert ring["artifacts"] == sorted(principals.values())


def test_ring_query_ignores_honest_star():
    star_center = "aap:" + "7" * 16
    principals = {"Popular": star_center}
    principals.update({f"H{i}": "aap:" + f"{8 + i}" * 16 for i in range(5)})
    # five admirers confirm the popular author's work; the author never
    # attests theirs — a star, not a cycle, must not be flagged
    pairs = [(f"H{i}", "Popular") for i in range(5)]
    ledger, mapping = _ring_setup(principals, pairs)
    assert ledger.mutual_attestation_clusters(mapping) == []


def test_ring_query_flags_self_attestation_but_no_cluster():
    solo = "aap:" + "9" * 16
    ledger, mapping = _ring_setup({"Solo": solo}, [("Solo", "Solo")])
    clusters = ledger.mutual_attestation_clusters(mapping)
    assert len(clusters) == 1
    assert "self_attestations" in clusters[0]
    assert clusters[0]["self_attestations"] == [f"Solo -> {solo}"]


def test_ring_query_skips_artifacts_without_principal_mapping():
    unknown = "aap:" + "a" * 16
    ledger = ArtifactReputationLedger(ReputationLedger())
    ledger.apply(_att(unknown, principal="Ghost"))
    # no mapping entry: the query reports nothing instead of crashing
    assert ledger.mutual_attestation_clusters({}) == []


def test_simulation_reproducible_smoke():
    """The archived demos/attestation/attestation-sim-v1.json must be reproducible from
    the committed script (evidence-first discipline)."""
    import json
    import subprocess
    import sys
    from pathlib import Path
    repo = Path(__file__).resolve().parents[1]
    out = repo / "demos" / "attestation/attestation-sim-v1.json"
    if not out.exists():            # script not run yet — nothing to pin
        pytest.skip("attestation-sim-v1.json not generated yet")
    scratch = repo.parent / "scratch"   # process outputs stay in the project tree, not /tmp
    scratch.mkdir(exist_ok=True)
    rerun_out = scratch / "attestation-sim-rerun.json"
    rerun = subprocess.run(
        [sys.executable, str(repo / "scripts" / "run_attestation_simulation.py"),
         "--out", str(rerun_out)],
        capture_output=True, text=True, timeout=120)
    assert rerun.returncode == 0, rerun.stderr
    fresh = json.loads(rerun_out.read_text())
    archived = json.loads(out.read_text())
    assert fresh["arms"] == archived["arms"]         # numbers must not drift
