"""L3 — comparative verification.

Checks the artifact's claims against the *corpus* of registered peers:

- explicit SOTA assertions are tested against every other artifact that
  reports the same (benchmark, metric);
- values must lie inside their declared confidence intervals;
- contradictions between explicitly reproducing works are flagged.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..models import Artifact, CheckResult, CheckStatus, Claim
from ..registry import Registry

if TYPE_CHECKING:  # runtime import would be circular for the index module
    from .index import MetricIndex


def _peers_on(registry: Registry, art: Artifact, benchmark: str, metric: str,
              scope: dict[str, float | str] | None = None) -> list[tuple[str, float]]:
    """Peers reporting (benchmark, metric) as (slug, value), linear scan."""
    out: list[tuple[str, float]] = []
    scope = scope or {}
    max_params = scope.get("max_params_m")
    for other in registry.all():
        if other.aid == art.aid:
            continue
        if max_params is not None:
            params = next((m.value for m in other.all_metrics()
                           if m.benchmark == benchmark and m.metric == "params_m"), None)
            if params is None or params >= float(max_params):
                continue
        for m in other.all_metrics():
            if m.benchmark == benchmark and m.metric == metric:
                out.append((other.slug, m.value))
                break
    return out


def check_l3(artifact: Artifact, registry: Registry, *,
             index: "MetricIndex | None" = None) -> tuple[list[CheckResult], dict]:
    """Compare claims against the corpus.  ``index`` (an inverted index over
    (benchmark, metric)) yields the identical peers as the linear scan."""
    checks: list[CheckResult] = []
    evidence: dict = {"sota_checks": [], "ci_checks": [], "corpus_size": len(registry)}

    for claim in artifact.claims:
        for m in claim.metrics:
            key = f"{m.benchmark}/{m.metric}"

            # CI sanity: value inside its own interval
            if m.has_uncertainty:
                inside = m.ci_low <= m.value <= m.ci_high
                checks.append(CheckResult(
                    name=f"ci-sanity::{key}", status=CheckStatus.pass_ if inside else CheckStatus.fail,
                    detail=f"value={m.value} ci=[{m.ci_low}, {m.ci_high}]",
                ))
                evidence["ci_checks"].append({"key": key, "inside": inside})

            # SOTA assertion vs corpus
            if claim.sota:
                peers = (index.peers_on(artifact.aid, m.benchmark, m.metric, claim.sota_scope)
                         if index is not None else
                         _peers_on(registry, artifact, m.benchmark, m.metric, claim.sota_scope))
                if claim.sota_scope and not peers:
                    # adversarial hardening: a scope that filters out the entire
                    # peer set makes the assertion unfalsifiable by construction;
                    # flag it for humans instead of awarding an empty-set pass
                    unscoped = (index.peers_on(artifact.aid, m.benchmark, m.metric)
                                if index is not None else
                                _peers_on(registry, artifact, m.benchmark, m.metric))
                    if unscoped:
                        checks.append(CheckResult(
                            name=f"sota-scope-empty::{key}", status=CheckStatus.warn,
                            detail=f"sota_scope excludes all {len(unscoped)} peer(s); "
                                   "assertion unfalsifiable as scoped"))
                better = [(slug, v) for slug, v in peers
                          if ((v > m.value) if m.higher_is_better else (v < m.value))]
                ok = not better
                checks.append(CheckResult(
                    name=f"sota::{key}", status=CheckStatus.pass_ if ok else CheckStatus.fail,
                    detail=(f"SOTA holds over {len(peers)} peer(s)" if ok
                            else f"SOTA falsified by {better}"),
                ))
                evidence["sota_checks"].append({
                    "key": key, "value": m.value, "peers": len(peers), "beaten_by": better,
                })

    contradictions = contradicting_peers(registry, artifact)
    evidence["citation_contradictions"] = contradictions
    checks.append(CheckResult(
        name="citation-consistency",
        status=CheckStatus.fail if contradictions else CheckStatus.pass_,
        detail=f"contradictory cited metrics: {contradictions}" if contradictions
        else "reproduces citations are numerically consistent",
    ))

    if not checks:
        checks.append(CheckResult(name="l3-noop", status=CheckStatus.skipped,
                                  detail="no SOTA assertions or CI-bearing metrics"))
    return checks, evidence


def contradicting_peers(registry: Registry, art: Artifact) -> list[tuple[str, str]]:
    """Return cited metrics whose reported uncertainty regions disagree.

    When both artifacts provide intervals, disagreement means the intervals are
    disjoint.  Without two intervals, use a conservative one-percent relative
    threshold so deterministic bookkeeping values can still be compared while
    avoiding the previous asymmetric ``2*high-low`` heuristic.
    """
    out = []
    for cite in art.citations:
        if cite.relation.value != "reproduces":
            continue
        target_aid = "aap:" + cite.target.removeprefix("aap:").split("#")[0]
        try:
            target = registry.get(target_aid)
        except Exception:
            continue
        for claim in art.claims:
            for m in claim.metrics:
                key = (m.benchmark, m.metric)
                tm = target.metric_index().get(key)
                if tm is None:
                    continue
                if m.has_uncertainty and tm.has_uncertainty:
                    disagrees = (m.ci_high < tm.ci_low) or (tm.ci_high < m.ci_low)
                else:
                    scale = max(abs(m.value), abs(tm.value), 1e-9)
                    disagrees = abs(tm.value - m.value) / scale > 0.01
                if disagrees:
                    out.append((target.slug, f"{m.benchmark}/{m.metric}"))
    return out


__all__ = ["check_l3", "contradicting_peers", "_peers_on"]
