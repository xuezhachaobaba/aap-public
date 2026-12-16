"""Registry + structured search."""

from aap.models import AssetType, Comparator, MetricFilter, Query, SortKey
from aap.registry import DuplicateError, NotFoundError
from aap.search import search


class TestRegistry:
    def test_seeded_six_artifacts(self, registry):
        assert len(registry) == 6

    def test_get_by_aid(self, registry):
        art = registry.by_slug("effnet-lite-v2")
        fetched = registry.get(art.aid)
        assert fetched.slug == "effnet-lite-v2"

    def test_unknown_aid_raises(self, registry):
        with __import__("pytest").raises(NotFoundError):
            registry.get("aap:0000000000000000")

    def test_malformed_aid_raises(self, registry):
        import pytest
        with pytest.raises(Exception):
            registry.get("not-an-aid")

    def test_register_idempotent_on_identical_content(self, registry):
        art = registry.by_slug("resnet-lite-v1")
        aid = registry.register(art)
        assert aid == art.aid  # no-op, same content
        assert len(registry) == 6

    def test_inline_asset_roundtrip(self, registry):
        art = registry.by_slug("ghostnet-x")
        content = registry.asset_content(art.aid, "a1")
        assert content is not None and "json" in content

    def test_materialize_writes_files(self, registry, tmp_path):
        art = registry.by_slug("effnet-lite-v2")
        d = registry.materialize_inline_assets(art.aid, tmp_path / "w")
        assert (d / "repro.py").exists()

    def test_persistence_across_instances(self, store, registry):
        from aap.registry import Registry
        again = Registry(store)
        assert len(again) == 6
        assert again.by_slug("ghostnet-x") is not None


class TestSearch:
    def test_metric_filter_gte(self, registry):
        q = Query(metric_filters=[MetricFilter(benchmark="imagenet-1k", metric="top1_acc",
                                               op=Comparator.gte, value=84.0)],
                  sort_by=SortKey.metric_value)
        res = search(registry, q)
        values = [h.artifact.slug for h in res.hits]
        assert "resnet-lite-v1" not in values  # 78.5 < 84
        assert values[0] == "ghostnet-x"  # 86.0 (claimed) sorts first

    def test_domain_prefix_match(self, registry):
        res = search(registry, Query(domain="cv"))
        assert len(res.hits) == 6
        res2 = search(registry, Query(domain="nlp"))
        assert len(res2.hits) == 0

    def test_requires_assets(self, registry):
        res = search(registry, Query(requires_assets=[AssetType.weights]))
        assert res.hits == []  # seeded artifacts ship repro scripts, not weights

    def test_text_search(self, registry):
        res = search(registry, Query(text="distillation"))
        assert {h.artifact.slug for h in res.hits} == {"vit-tiny-distill"}

    def test_verified_only(self, registry):
        art = registry.by_slug("effnet-lite-v2")
        res = search(registry, Query(verified_only=True), verified_aids={art.aid})
        assert [h.aid for h in res.hits] == [art.aid]

    def test_combined_query(self, registry):
        q = Query(
            domain="cv.classification",
            metric_filters=[MetricFilter(benchmark="cifar-10", metric="top1_acc",
                                         op=Comparator.gt, value=97.0)],
        )
        slugs = {h.artifact.slug for h in search(registry, q).hits}
        assert "ghostnet-x" not in slugs  # 96.5
        assert {"resnet-lite-v1", "effnet-lite-v2", "mobilenet-eco",
                "repro-study-2026"} <= slugs

    def test_hits_carry_matched_metrics(self, registry):
        q = Query(metric_filters=[MetricFilter(benchmark="imagenet-1k", metric="top1_acc",
                                               op=Comparator.gte, value=80.0)])
        for h in search(registry, q).hits:
            assert "imagenet-1k/top1_acc" in h.matched_metrics
