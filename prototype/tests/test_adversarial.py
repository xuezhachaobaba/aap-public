"""Adversarial hardening: tolerance cap, scope-empty warning, sniffing divergence."""

import hashlib
import tempfile

from aap.models import (Actor, Artifact, Asset, AssetType, Claim, ClaimType,
                        MetricReport, ReproSpec)
from aap.registry import Registry
from aap.verify.comparison import check_l3
from aap.verify.repro import check_l2


def _art(script, value, sota=False, scope=None, tolerance=0.01):
    digest = hashlib.sha256(script.encode()).hexdigest()
    kw = dict(id="c1", type=ClaimType.performance, statement="s",
              metrics=[MetricReport(benchmark="b", metric="acc", value=value)])
    if sota:
        kw["sota"] = True
        kw["sota_scope"] = scope or {}
    return Artifact(
        slug="adv", title="t", abstract_human="a", domain="cv.c",
        research_problem="p", contributions=["c"], authors=[Actor(name="a")],
        claims=[Claim(**kw)],
        assets=[Asset(id="a1", type=AssetType.repro_script, uri="inline:repro.py",
                      sha256=digest)], limitations=["x"],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        timeout_s=30, expect_metrics=["b/acc"], tolerance=tolerance))


def test_tolerance_above_venue_cap_warns_but_matches(tmp_path):
    reg = Registry(tmp_path / "s")
    script = "import json\nprint(json.dumps({'b/acc': 80.0}))\n"
    art = _art(script, 91.2, tolerance=10.0)
    aid = reg.register(art); reg.put_asset_content(aid, "a1", script)
    checks, _ = check_l2(reg.get(aid), reg)
    warn = next(c for c in checks if c.name == "tolerance-plausibility")
    assert warn.status.value == "warn" and "exceeds the venue cap" in warn.detail
    match = next(c for c in checks if c.name == "repro-match::b/acc")
    assert match.status.value == "pass"          # semantics kept; weakness surfaced


def test_normal_tolerance_emits_no_warning(tmp_path):
    reg = Registry(tmp_path / "s")
    script = "import json\nprint(json.dumps({'b/acc': 91.2}))\n"
    art = _art(script, 91.2)
    aid = reg.register(art); reg.put_asset_content(aid, "a1", script)
    checks, _ = check_l2(reg.get(aid), reg)
    assert all(c.name != "tolerance-plausibility" for c in checks)


def test_scope_excluding_all_peers_warns(tmp_path):
    reg = Registry(tmp_path / "s")
    gamer = _art("import json\nprint(json.dumps({'b/acc': 90.0}))\n", 90.0,
                 sota=True, scope={"max_params_m": 0.001})
    peer = _art("import json\nprint(json.dumps({'b/acc': 92.0}))\n", 92.0)
    for a in (gamer, peer):
        aid = reg.register(a)
        reg.put_asset_content(
            aid, "a1",
            f"import json\nprint(json.dumps({{'b/acc': {a.all_metrics()[0].value}}}))\n")
    checks, _ = check_l3(reg.get(gamer.aid), reg)
    sota = next(c for c in checks if c.name.startswith("sota::"))
    assert sota.status.value == "pass"          # scoped semantics unchanged…
    warn = next(c for c in checks if c.name.startswith("sota-scope-empty"))
    assert "unfalsifiable" in warn.detail        # …but the empty scope is flagged


class TestFreshness:
    def test_ttl_and_growth_triggers(self):
        from aap.trust.freshness import FreshnessPolicy, VerdictStamp, is_stale
        s = VerdictStamp(aid="aap:x", key="k", issued_on="2025-01-01",
                         corpus_size=100, verdict="pass")
        stale, why = is_stale(s, now="2025-10-01")          # ~9 months
        assert stale and why.startswith("ttl")
        fresh, _ = is_stale(s, now="2025-03-01", corpus_size_now=110)
        assert not fresh                                       # within ttl & growth
        stale2, why2 = is_stale(s, now="2025-02-01", corpus_size_now=130)
        assert stale2 and why2.startswith("corpus-growth")     # +30% ≥ 20%
        # policy overrides
        _, why3 = is_stale(s, now="2025-02-01", corpus_size_now=130,
                           growth_trigger=0.5)
        assert why3 == "" or not why3.startswith("corpus-growth")

    def test_coverage_math(self):
        from aap.trust.freshness import coverage
        # reigns >= 5 → {5,10} of 3 → 0.6667
        assert abs(coverage([1.0, 5.0, 10.0], 5.0) - 0.6667) < 0.001
        assert coverage([], 3) == 0.0
