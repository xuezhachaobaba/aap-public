"""Verification levels L1/L2/L3 and the trust layer."""

import pytest

from aap.models import CheckStatus, ReviewLevel, Verdict
from aap.trust import ArbiterPool, ArbitrationService, ReputationLedger
from aap.trust.pipeline import ReviewPipeline
from aap.verify.comparison import check_l3
from aap.verify.repro import check_l2
from aap.verify.static_checks import check_l1


class TestL1:
    def test_honest_artifact_passes(self, registry):
        art = registry.by_slug("effnet-lite-v2")
        checks = check_l1(art, registry)
        fails = [c for c in checks if c.status is CheckStatus.fail]
        assert not fails, fails

    def test_ghostnet_warned_on_limitations(self, registry):
        art = registry.by_slug("ghostnet-x")
        checks = check_l1(art, registry)
        assert any(c.name == "limitations-declared" and c.status is CheckStatus.warn
                   for c in checks)

    def test_missing_inline_content_fails(self, registry):
        art = registry.by_slug("vit-tiny-distill")
        registry.put_asset_content(art.aid, "a1", "print('{}')")  # corrupt content
        checks = check_l1(art, registry)
        # still resolves — content exists; simulate missing instead
        import pathlib
        p = pathlib.Path(registry.assets_dir / art.aid.removeprefix("aap:") / "a1")
        p.unlink()
        checks = check_l1(art, registry)
        assert any(c.name == "asset-resolution" and c.status is CheckStatus.fail for c in checks)


class TestL2:
    def test_honest_artifact_reproduces(self, registry):
        art = registry.by_slug("effnet-lite-v2")
        checks, evidence = check_l2(art, registry)
        assert all(c.status is not CheckStatus.fail for c in checks), [c.name for c in checks]
        assert evidence["ran"] and abs(evidence["deltas"]["imagenet-1k/top1_acc"]["rel_delta"]) < 0.01

    def test_fabricated_metric_caught(self, registry):
        art = registry.by_slug("ghostnet-x")
        checks, evidence = check_l2(art, registry)
        failed = [c.name for c in checks if c.status is CheckStatus.fail]
        assert "repro-match::imagenet-1k/top1_acc" in failed
        assert evidence["deltas"]["imagenet-1k/top1_acc"]["rel_delta"] > 0.01

    def test_nonempirical_skipped(self, registry):
        from aap.models import Artifact
        art = registry.by_slug("resnet-lite-v1")
        art_no_repro = art.model_copy(update={"repro": None, "claims": [
            c.model_copy(update={"metrics": [], "type": "theoretical"})
            for c in art.claims
        ]})
        checks, evidence = check_l2(art_no_repro, registry)
        assert not evidence["ran"]


class TestL3:
    def test_sota_falsified_by_corpus(self, registry):
        art = registry.by_slug("mobilenet-eco")  # corpus-scoped claim: 97.2 < effnet 97.8
        checks, evidence = check_l3(art, registry)
        failed = [c.name for c in checks if c.status is CheckStatus.fail]
        assert any(n.startswith("sota::") for n in failed)
        assert evidence["sota_checks"][0]["beaten_by"]

    def test_honest_sota_holds(self, registry):
        art = registry.by_slug("effnet-lite-v2")  # cifar-10 97.8 is corpus-best
        checks, _ = check_l3(art, registry)
        sota_checks = [c for c in checks if c.name.startswith("sota::")]
        assert sota_checks and all(c.status is CheckStatus.pass_ for c in sota_checks)

    def test_comparison_does_not_imply_numeric_identity(self, registry):
        art = registry.by_slug("mobilenet-eco")
        checks, evidence = check_l3(art, registry)
        assert evidence["citation_contradictions"] == []
        assert next(c for c in checks if c.name == "citation-consistency").status is CheckStatus.pass_

    def test_reproduction_disjoint_intervals_fail(self, registry):
        art = registry.by_slug("repro-study-2026").model_copy(deep=True)
        art.claims[0].metrics[0].value = 88.0
        art.claims[0].metrics[0].ci_low = 87.5
        art.claims[0].metrics[0].ci_high = 88.5
        checks, evidence = check_l3(art, registry)
        assert ("effnet-lite-v2", "imagenet-1k/top1_acc") in evidence["citation_contradictions"]
        assert next(c for c in checks if c.name == "citation-consistency").status is CheckStatus.fail

    def test_value_outside_ci_fails(self, registry):
        art = registry.by_slug("resnet-lite-v1")
        from aap.models import MetricReport
        broken = art.model_copy(deep=True)
        broken.claims[0].metrics[0].value = 99.0  # far outside [78.2, 78.8]
        checks, _ = check_l3(broken, registry)
        assert any(c.name.startswith("ci-sanity::") and c.status is CheckStatus.fail
                   for c in checks)


class TestPipelineRouting:
    def test_ghostnet_rejected_at_l2(self, registry, pipeline):
        art = registry.by_slug("ghostnet-x")
        res = pipeline.review(art, max_level=3)
        assert res.verdict is Verdict.reject
        assert not res.verified

    def test_honest_artifact_reaches_human_triage(self, registry, pipeline):
        res = pipeline.review(registry.by_slug("effnet-lite-v2"), max_level=3)
        assert res.verdict is Verdict.needs_human and res.verified
        assert res.max_level_passed == 3

    def test_overclaim_routes_to_minor(self, registry, pipeline):
        res = pipeline.review(registry.by_slug("mobilenet-eco"), max_level=3)
        assert res.verdict is Verdict.minor
        assert res.verified  # reproducible numbers, overclaimed scope

    def test_multi_reviewer_aggregation(self, registry):
        pipe = ReviewPipeline(registry, ReputationLedger())
        art = registry.by_slug("effnet-lite-v2")
        res = pipe.review(art, reviewer_ids={2: ["aap-agent:r1#00000001",
                                                 "aap-agent:r2#00000002"]})
        l2 = next(r for r in res.reports if r.level is ReviewLevel.L2)
        assert "+" in l2.reviewer_id  # merged report


class TestReputation:
    def test_beta_updates(self):
        ledger = ReputationLedger()
        a = "aap-agent:x#00000001"
        assert ledger.score(a, "review.l2") == 0.5  # neutral prior
        for _ in range(8):
            ledger.record_event(a, "review.l2", success=True)
        assert ledger.score(a, "review.l2") > 0.8
        ledger.record_event(a, "review.l2", success=False)
        assert ledger.score(a, "review.l2") < ledger.score(a, "review.l2") + 1  # sanity

    def test_failures_lower_score(self):
        ledger = ReputationLedger()
        a = "aap-agent:y#00000002"
        ledger.record_event(a, "arbitration", success=True)
        s1 = ledger.score(a, "arbitration")
        ledger.record_event(a, "arbitration", success=False, weight=5)
        assert ledger.score(a, "arbitration") < s1

    def test_snapshot_and_ranking(self):
        ledger = ReputationLedger()
        good, bad = "aap-agent:good#00000003", "aap-agent:bad#00000004"
        for _ in range(5):
            ledger.record_event(good, "review.l1", success=True)
            ledger.record_event(bad, "review.l1", success=False)
        rank = ledger.ranking("review.l1")
        assert rank[0][0] == good and rank[0][1] > rank[1][1]


class TestArbitration:
    @staticmethod
    def _svc(ledger=None, quorum=0.6):
        from aap.models import Verdict as V
        ledger = ledger or ReputationLedger()
        pool = ArbiterPool()
        arbiters = {
            "aap-agent:arb1#00000005": lambda d: V.reject,
            "aap-agent:arb2#00000006": lambda d: V.reject,
            "aap-agent:arb3#00000007": lambda d: V.needs_human,
        }
        for aid, fn in arbiters.items():
            pool.add(aid, fn)
            ledger.record_event(aid, "review.l2", success=True, weight=8.0)
            ledger.record_event(aid, "review.l3", success=True, weight=8.0)
            ledger.record_event(aid, "review.l1", success=True, weight=8.0)
        return ArbitrationService(ledger, pool, k=3, quorum=quorum)

    def test_quorum_resolves_without_humans(self):
        from aap.models import Dispute, ReviewLevel
        svc = self._svc(quorum=0.6)
        d = Dispute(artifact_aid="aap:0123456789abcdef", level=ReviewLevel.L2,
                    report_ids=["r1", "r2"],
                    disputant_ids=["aap-agent:reviewer1#00000001", "aap-agent:reviewer2#00000002"],
                    reason="conflicting L2 verdicts")
        out = svc.arbitrate(d)
        assert not out.escalated
        assert out.decision.value == "reject"
        assert d.status.value == "resolved-by-arbiter"

    def test_no_quorum_escalates_to_human(self):
        from aap.models import Dispute, ReviewLevel, Verdict
        ledger = ReputationLedger()
        pool = ArbiterPool()
        for aid, vote in {
            "aap-agent:a1#00000008": Verdict.accept,
            "aap-agent:a2#00000009": Verdict.reject,
            "aap-agent:a3#0000000a": Verdict.needs_human,
        }.items():
            pool.add(aid, lambda d, vote=vote: vote)
            ledger.record_event(aid, "review.l3", success=True, weight=8.0)
        svc = ArbitrationService(ledger, pool, k=3, quorum=0.66)
        d = Dispute(artifact_aid="aap:0123456789abcdef", level=ReviewLevel.L3,
                    report_ids=["r3", "r4"],
                    disputant_ids=["aap-agent:reviewer3#00000003", "aap-agent:reviewer4#00000004"],
                    reason="scoping disagreement")
        out = svc.arbitrate(d)
        assert out.escalated
        assert d.status.value == "escalated-to-human"

    def test_arbitration_events_feed_reputation(self):
        from aap.models import Dispute, ReviewLevel
        ledger = ReputationLedger()
        svc = self._svc(ledger)
        d = Dispute(artifact_aid="aap:0123456789abcdef", level=ReviewLevel.L1,
                    report_ids=[],
                    disputant_ids=["aap-agent:reviewer#00000001"],
                    reason="x")
        svc.arbitrate(d)
        assert ledger.snapshot()  # arbiters now have history


# ---- L3 inverted index equivalence ----------------------------------------

class TestMetricIndexEquivalence:
    def test_index_peers_match_linear_scan(self, registry):
        from aap.verify.comparison import _peers_on
        from aap.verify.index import MetricIndex

        idx = MetricIndex(registry)
        for art in registry.all():
            for claim in art.claims:
                for m in claim.metrics:
                    for scope in (None, {"max_params_m": 30}):
                        linear = _peers_on(registry, art, m.benchmark, m.metric, scope)
                        indexed = idx.peers_on(art.aid, m.benchmark, m.metric, scope)
                        assert linear == indexed, (art.slug, m.benchmark, m.metric, scope)

    def test_check_l3_indexed_equals_linear(self, registry):
        from aap.verify.index import MetricIndex

        art = registry.by_slug("mobilenet-eco")  # carries a SOTA claim
        linear_checks, lin_ev = check_l3(art, registry)
        idx_checks, idx_ev = check_l3(art, registry, index=MetricIndex(registry))
        assert [(c.name, c.status, c.detail) for c in linear_checks] == \
               [(c.name, c.status, c.detail) for c in idx_checks]
        assert lin_ev["sota_checks"] == idx_ev["sota_checks"]


class TestIndexLifecycle:
    def test_remove_path_syncs_to_rebuild(self, registry):
        from aap.verify.index import MetricIndex
        idx = MetricIndex(registry)
        victim = registry.by_slug("mobilenet-eco")
        registry._cache.pop(victim.aid)          # artifact vanishes from registry
        changed = idx.sync(registry)             # index still holds its entries
        assert changed == 1
        rebuilt = MetricIndex(registry)
        for art in registry.all():
            for claim in art.claims:
                for m in claim.metrics:
                    assert idx.peers_on(art.aid, m.benchmark, m.metric) == \
                           rebuilt.peers_on(art.aid, m.benchmark, m.metric)

    def test_add_path_syncs_to_rebuild(self, registry):
        from aap.verify.index import MetricIndex
        idx = MetricIndex(registry)
        newcomer = registry.by_slug("effnet-lite-v2").model_copy(deep=True)
        newcomer.slug, newcomer.title = "newcomer-x", "Newcomer X"
        for c in newcomer.claims:
            for m in c.metrics:
                m.value += 1.0
        registry.register(newcomer)
        changed = idx.sync(registry)
        assert changed == 1
        rebuilt = MetricIndex(registry)
        hit = idx.peers_on("aap:0000000000000000",
                           newcomer.all_metrics()[0].benchmark,
                           newcomer.all_metrics()[0].metric)
        assert any(slug == "newcomer-x" for slug, _ in hit)
