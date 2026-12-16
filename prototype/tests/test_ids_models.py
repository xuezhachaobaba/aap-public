"""IDs and representation-layer model invariants."""

import pytest
from pydantic import ValidationError

from aap.ids import canonical_json, compute_aid, is_aid, parse_urn, urn_for
from aap.models import Actor, Artifact, Asset, AssetType, Claim, ClaimType, MetricReport, SemanticCitation
from aap.demo.seed import T0


def _minimal_artifact(**overrides) -> Artifact:
    base = dict(
        slug="test-art", title="Test", abstract_human="a", domain="x.y",
        research_problem="p", contributions=["c"],
        authors=[Actor(name="A")],
        claims=[Claim(id="c1", type=ClaimType.capability, statement="does X")],
        assets=[Asset(id="a1", type=AssetType.code, uri="https://github.com/x/y")],
        created_at=T0,
    )
    base.update(overrides)
    return Artifact(**base)


class TestIds:
    def test_canonical_json_is_deterministic(self):
        assert canonical_json({"b": 1, "a": 2}) == canonical_json({"a": 2, "b": 1})

    def test_aid_stable_and_wellformed(self):
        art = _minimal_artifact()
        assert art.aid == art.aid
        assert is_aid(art.aid)
        assert art.aid == compute_aid(art.core_payload())

    def test_aid_changes_with_content(self):
        a = _minimal_artifact()
        b = _minimal_artifact(title="Changed")
        assert a.aid != b.aid

    def test_aid_ignores_created_at(self):
        from datetime import datetime, timezone
        a = _minimal_artifact(created_at=T0)
        b = _minimal_artifact(created_at=datetime(2030, 1, 1, tzinfo=timezone.utc))
        assert a.aid == b.aid

    def test_urn_roundtrip(self):
        urn = "aap:0123456789abcdef#method=m1"
        parsed = parse_urn(urn)
        assert parsed.aid == "aap:0123456789abcdef"
        assert parsed.anchor == "method"
        assert str(parsed) == urn

    def test_invalid_urn_rejected(self):
        for bad in ("aap:xyz", "aap:0123456789abcdef#wrong=k", "not-a-urn", "aap:0123"):
            with pytest.raises(ValueError):
                parse_urn(bad)

    def test_urn_for_helper(self):
        assert urn_for("aap:0123456789abcdef") == "aap:0123456789abcdef"


class TestArtifactModel:
    def test_performance_claim_requires_metrics(self):
        with pytest.raises(ValidationError):
            Claim(id="c1", type=ClaimType.performance, statement="SOTA")

    def test_citation_target_must_be_urn(self):
        with pytest.raises(ValidationError):
            SemanticCitation(target="https://arxiv.org/abs/2401.00001", relation="extends")

    def test_valid_citation_parses(self):
        c = SemanticCitation(target="aap:0123456789abcdef#claim=c2", relation="reproduces")
        assert c.relation.value == "reproduces"

    def test_slug_pattern_enforced(self):
        with pytest.raises(ValidationError):
            _minimal_artifact(slug="Bad Slug")

    def test_metric_uncertainty_helper(self):
        m = MetricReport(benchmark="b", metric="m", value=1.0)
        assert not m.has_uncertainty
        m2 = MetricReport(benchmark="b", metric="m", value=1.0, ci_low=0.9, ci_high=1.1)
        assert m2.has_uncertainty

    def test_agent_author_requires_agent_id_field_optional(self):
        art = _minimal_artifact(
            authors=[Actor(name="Bot", kind="agent", agent_id="aap-agent:bot#00000001")])
        assert art.authors[0].kind == "agent"

    def test_model_roundtrip_json(self):
        art = _minimal_artifact()
        again = Artifact.model_validate_json(art.model_dump_json())
        assert again.aid == art.aid
