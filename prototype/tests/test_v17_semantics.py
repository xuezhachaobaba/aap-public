"""v1.7 semantics: generation provenance (§4.9), reading requirements (§4.10),
lineage supersedes (§4.11), usage policy (§4.12) and repro resources (§5.3).

Pins the AID rules (supersedes participates in the hash; every other v1.7
addition is equivalence-eliminated), the L1 lineage/processing warnings, the
L2 capacity precondition (existing unsupported exit, no new routing), and the
opt-in unsuperseded search view."""

import hashlib

import pytest
from pydantic import ValidationError

from aap.models import (
    Actor,
    Artifact,
    Asset,
    AssetType,
    Claim,
    ClaimType,
    GenerationBlock,
    Guide,
    GuideProcessing,
    MetricReport,
    ReproResources,
    ReproSpec,
    UsagePolicy,
)
from aap.registry import Registry
from aap.search import search
from aap.models.query import Query
from aap.trust import ReputationLedger, ReviewPipeline
from aap.verify.repro import check_l2
from aap.verify.static_checks import check_l1


# ---------------------------------------------------------------- helpers ---

def _art(slug="v17", supersedes=None, usage_policy=None, guide=None, repro=None,
         resources=None, metrics=None):
    claims = [Claim(id="c1", type=ClaimType.performance, statement="s",
                    metrics=metrics or [MetricReport(benchmark="b", metric="acc", value=90.0)])]
    return Artifact(
        slug=slug, title="t", abstract_human="a", domain="cv.c",
        research_problem="p", contributions=["c"], authors=[Actor(name="A")],
        claims=claims,
        assets=[Asset(id="a1", type=AssetType.code, uri="https://example.invalid/r.py")],
        limitations=["x"],
        repro=repro or ReproSpec(command=["python", "r.py"], entrypoint_asset="a1",
                                 timeout_s=30, expect_metrics=["b/acc"],
                                 resources=resources),
        supersedes=supersedes, usage_policy=usage_policy, guide=guide)


def _script_art(resources=None):
    script = "import json\nprint(json.dumps({'b/acc': 90.0}))\n"
    digest = hashlib.sha256(script.encode()).hexdigest()
    art = _art(repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                               timeout_s=30, expect_metrics=["b/acc"], resources=resources),
               )
    # rebuild with the repro-script inline asset (needs digest before construction)
    art = art.model_copy(deep=True)
    art.assets = [Asset(id="a1", type=AssetType.repro_script, uri="inline:repro.py",
                        sha256=digest)]
    return art, script


# ------------------------------------------------------------- §4.9 gen ----

def test_generation_block_is_agent_only():
    gen = GenerationBlock(model_id="glm-5.3", params={"temperature": 0.2})
    Actor(name="bot", kind="agent", agent_id="aap-agent:b1", generation=gen)
    with pytest.raises(ValidationError, match="generation"):
        Actor(name="A", generation=gen)                 # humans are their own provenance


def test_generation_aid_eliminates_when_absent():
    authors_plain = [Actor(name="A"),
                     Actor(name="bot", kind="agent", agent_id="aap-agent:b1")]
    authors_gen = [Actor(name="A"),
                   Actor(name="bot", kind="agent", agent_id="aap-agent:b1",
                         generation=GenerationBlock(model_id="glm-5.3"))]
    base = _art()                                        # no v1.7 fields at all
    unset = _art()                                       # nothing declared
    assert base.aid == unset.aid
    with_gen = _art()
    with_gen.authors = authors_gen
    without_gen = _art()
    without_gen.authors = authors_plain
    assert with_gen.aid != without_gen.aid               # declared → content


# ------------------------------------------------- §4.10 processing/guide ---

def test_guide_processing_participates_only_when_nonempty():
    assert _art().aid == _art(guide=Guide(processing=GuideProcessing())).aid          # empty == absent
    assert _art().aid != _art(guide=Guide(processing=GuideProcessing(
        min_context_tokens=100, required_skills=["image-training"]))).aid            # content
    with pytest.raises(ValidationError):
        GuideProcessing(min_context_tokens=0)             # ge=1: zero tokens is not a bound


# --------------------------------------------------- §4.11 supersedes -------

def test_supersedes_participates_in_hash_and_validates_entries():
    target = "aap:" + "3" * 16
    assert _art().aid == _art(supersedes=None).aid == _art(supersedes=[]).aid
    assert _art().aid != _art(supersedes=[target]).aid    # lineage is a content claim
    with pytest.raises(ValidationError, match="AID"):
        _art(supersedes=["not-an-aid"])


def test_l1_lineage_checks(tmp_path):
    reg = Registry(tmp_path / "s")
    base = _art(slug="v17lineage")
    reg.register(base)

    ok = _art(slug="v17lineage", supersedes=[base.aid])
    aid = reg.register(ok)
    check = next(c for c in check_l1(reg.get(aid), reg) if c.name == "lineage-resolution")
    assert check.status.value == "pass"

    dangling = _art(slug="v17lineage", supersedes=["aap:" + "f" * 16])
    aid = reg.register(dangling)
    check = next(c for c in check_l1(reg.get(aid), reg) if c.name == "lineage-resolution")
    assert check.status.value == "warn" and "lineage-dangling" in check.detail

    mismatch = _art(slug="v17-other", supersedes=[base.aid])
    aid = reg.register(mismatch)
    check = next(c for c in check_l1(reg.get(aid), reg) if c.name == "lineage-resolution")
    assert check.status.value == "warn" and "lineage-mismatch" in check.detail

    # artifacts that declare no lineage get no new obligation (R5/E2 discipline)
    assert all(c.name != "lineage-resolution" for c in check_l1(reg.get(base.aid), reg))


def test_l1_processing_consistency(tmp_path):
    reg = Registry(tmp_path / "s")
    tiny = _art(guide=Guide(processing=GuideProcessing(min_context_tokens=10)))
    aid = reg.register(tiny)
    check = next(c for c in check_l1(reg.get(aid), reg) if c.name == "processing-requirements")
    assert check.status.value == "warn" and "chars/4" in check.detail

    roomy = _art(guide=Guide(processing=GuideProcessing(min_context_tokens=10_000_000)))
    aid = reg.register(roomy)
    check = next(c for c in check_l1(reg.get(aid), reg) if c.name == "processing-requirements")
    assert check.status.value == "pass"


def test_search_exclude_superseded_is_opt_in(tmp_path):
    reg = Registry(tmp_path / "s")
    old = _art(slug="v17lineage")
    reg.register(old)
    new = _art(slug="v17lineage", supersedes=[old.aid])
    reg.register(new)

    default = search(reg, Query(domain="cv.c", limit=50))
    assert set(default.aids()) == {old.aid, new.aid}       # corpus untouched by default
    unsuperseded = search(reg, Query(domain="cv.c", limit=50, exclude_superseded=True))
    assert unsuperseded.aids() == [new.aid]                # explicit policy flag


# ---------------------------------------------------- §4.12 usage_policy ----

def test_usage_policy_defaults_ask_and_participates_when_declared():
    policy = UsagePolicy()
    assert policy.machine_training == "ask" and policy.redistribution == "ask"
    with pytest.raises(ValidationError):
        UsagePolicy(machine_training="maybe")
    assert _art().aid == _art(usage_policy=None).aid        # absent → eliminated
    assert _art().aid != _art(usage_policy=UsagePolicy(machine_training="deny")).aid


def test_usage_policy_never_enters_routing(tmp_path):
    reg = Registry(tmp_path / "s")
    plain, script = _script_art()
    policy, _ = _script_art()
    policy = policy.model_copy(deep=True)
    policy.usage_policy = UsagePolicy(machine_training="deny", redistribution="deny")
    pipeline = ReviewPipeline(reg, ReputationLedger())
    a1 = reg.register(plain)
    reg.put_asset_content(a1, "a1", script)
    a2 = reg.register(policy)
    reg.put_asset_content(a2, "a1", script)
    r1, r2 = pipeline.review(reg.get(a1)), pipeline.review(reg.get(a2))
    assert r1.verdict == r2.verdict and r1.rationale == r2.rationale
    assert r1.verified == r2.verified


# ---------------------------------------------------- §5.3 repro resources --

def test_l2_resource_capacity_precondition(tmp_path):
    reg = Registry(tmp_path / "s")
    heavy, script = _script_art(resources=ReproResources(vram_gb=80, gpus=8))
    aid = reg.register(heavy)
    reg.put_asset_content(aid, "a1", script)
    art = reg.get(aid)

    # verifier knows it is too small → execution impossible → unsupported
    checks, evidence = check_l2(art, reg, capacity=ReproResources(vram_gb=24, gpus=1))
    cap = next(c for c in checks if c.name == "repro-resource-capacity")
    assert cap.status.value == "unsupported" and "vram_gb" in cap.detail
    assert "gpus" in cap.detail and evidence["ran"] is False

    # verifier without capacity knowledge proceeds exactly as before
    checks, evidence = check_l2(art, reg, capacity=None)
    assert all(c.name != "repro-resource-capacity" for c in checks)
    assert evidence["ran"] is True

    # undeclared resources: capacity information alone changes nothing
    light, script2 = _script_art()
    aid2 = reg.register(light)
    reg.put_asset_content(aid2, "a1", script2)
    checks, evidence = check_l2(reg.get(aid2), reg,
                                capacity=ReproResources(vram_gb=1))
    assert all(c.name != "repro-resource-capacity" for c in checks)
    assert evidence["ran"] is True
