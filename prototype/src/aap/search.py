"""Layer 2 — Interaction: query evaluation over the registry.

Search results are structured records, not ranked URLs: each hit carries the
artifact plus the *specific metrics* that matched, so the calling agent can
decide without re-reading anything.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import Artifact, MetricFilter, Query, SortKey
from .registry import Registry


@dataclass
class Hit:
    artifact: Artifact
    matched_metrics: dict[str, float] = field(default_factory=dict)  # "benchmark/metric" -> value
    why: list[str] = field(default_factory=list)  # human-readable match trace

    @property
    def aid(self) -> str:
        return self.artifact.aid


@dataclass
class SearchResult:
    query: Query
    hits: list[Hit]

    def aids(self) -> list[str]:
        return [h.aid for h in self.hits]


def _domain_matches(query_domain: str, artifact_domain: str) -> bool:
    return artifact_domain == query_domain or artifact_domain.startswith(query_domain + ".")


def _artifact_passes(art: Artifact, q: Query, verified: set[str], verification_levels: dict[str, int]) -> Hit | None:
    why: list[str] = []

    if q.text:
        needle = q.text.lower()
        haystack = " ".join([art.title, art.research_problem, *art.keywords,
                             *art.contributions]).lower()
        if needle not in haystack:
            return None
        why.append(f"text~{needle!r}")

    if q.domain and not _domain_matches(q.domain, art.domain):
        return None

    if q.keywords:
        kws = {k.lower() for k in art.keywords}
        if not all(any(kw == k or kw in k for k in kws) for kw in map(str.lower, q.keywords)):
            return None
        why.append(f"keywords={q.keywords}")

    if not q.metric_filters and q.sort_by is SortKey.metric_value:
        return None  # metric-value sort needs at least one metric filter

    matched: dict[str, float] = {}
    for mf in q.metric_filters:
        found = False
        for m in art.all_metrics():
            if m.benchmark == mf.benchmark and m.metric == mf.metric:
                if mf.passes(m.value, m.higher_is_better):
                    matched[f"{m.benchmark}/{m.metric}"] = m.value
                    found = True
                break
        if not found:
            return None
    if matched:
        why.append(f"metrics={matched}")

    if q.requires_assets:
        have = {a.type for a in art.assets}
        missing = [t.value for t in q.requires_assets if t not in have]
        if missing:
            return None
        why.append(f"assets⊇{[t.value for t in q.requires_assets]}")

    if q.verified_only and art.aid not in verified:
        return None
    if q.min_verification and verification_levels.get(art.aid, 0) < q.min_verification:
        return None
    if q.verified_only:
        why.append("L2-verified")
    if q.min_verification:
        why.append(f"verification>=L{q.min_verification}")

    return Hit(artifact=art, matched_metrics=matched, why=why)


def _sort_key(hit: Hit, q: Query):
    if q.sort_by is SortKey.metric_value and hit.matched_metrics:
        first = next(iter(q.metric_filters))
        key = f"{first.benchmark}/{first.metric}"
        metric = next((m for m in hit.artifact.all_metrics()
                       if f"{m.benchmark}/{m.metric}" == key), None)
        value = hit.matched_metrics.get(key, float("inf"))
        return ((-value if metric is None or metric.higher_is_better else value),)
    if q.sort_by is SortKey.newest:
        return (-(hit.artifact.created_at.timestamp()),)
    # relevance: number of matched constraints as a cheap proxy
    return (-len(hit.why),)


def search(registry: Registry, query: Query, *, verified_aids: set[str] | None = None,
           verification_levels: dict[str, int] | None = None) -> SearchResult:
    verified = verified_aids if verified_aids is not None else set()
    levels = verification_levels if verification_levels is not None else {}
    hits = []
    # v1.7 §4.11 — opt-in "unsuperseded" view: lineage-based filtering is an
    # explicit policy choice (query flag), never a silent corpus mutation.
    superseded = registry.superseded_aids() if query.exclude_superseded else set()
    for art in registry.all():
        if art.aid in superseded:
            continue
        hit = _artifact_passes(art, query, verified, levels)
        if hit is not None:
            hits.append(hit)
    hits.sort(key=lambda h: _sort_key(h, query))
    return SearchResult(query=query, hits=hits[: query.limit])


__all__ = ["Hit", "SearchResult", "search"]
