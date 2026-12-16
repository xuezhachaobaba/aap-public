"""Layer 2 — Interaction: the structured query DSL.

Agents do not keyword-search and skim; they issue typed queries with
constraints on metrics, assets, and verification state, e.g. ::

    Query(
        domain="cv.classification",
        metric_filters=[MetricFilter(benchmark="imagenet-1k", metric="top1_acc", gte=85.0)],
        requires_assets=[AssetType.code, AssetType.weights],
        verified_only=True,
    )
"""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import Field, field_validator

from .artifact import AssetType, StrictModel


class Comparator(str, Enum):
    eq = "eq"
    gt = "gt"
    gte = "gte"
    lt = "lt"
    lte = "lte"


class MetricFilter(StrictModel):
    benchmark: str
    metric: str
    op: Comparator = Comparator.gte
    value: float

    def passes(self, v: float, higher_is_better: bool = True) -> bool:
        """Evaluate the operator against the reported numeric value.

        ``higher_is_better`` is intentionally unused here; it belongs to
        ranking semantics, not to a caller's explicit inequality.
        """
        op = self.op
        return {
            Comparator.eq: v == self.value,
            Comparator.gt: v > self.value,
            Comparator.gte: v >= self.value,
            Comparator.lt: v < self.value,
            Comparator.lte: v <= self.value,
        }[op]


class SortKey(str, Enum):
    relevance = "relevance"
    metric_value = "metric-value"
    newest = "newest"


class Query(StrictModel):
    """A machine-readable literature query."""

    text: str | None = None  # keyword fallback over title/keywords/problem
    domain: str | None = None  # exact or prefix ("cv" matches "cv.classification")
    keywords: list[str] = Field(default_factory=list)
    metric_filters: list[MetricFilter] = Field(default_factory=list)
    requires_assets: list[AssetType] = Field(default_factory=list)
    verified_only: bool = False  # only artifacts with a passing L2 report
    min_verification: Literal[0, 1, 2, 3] = 0
    # v1.7 §4.11 — opt-in "unsuperseded" corpus view: artifacts declared
    # superseded (by any registered envelope) are excluded from the results.
    # Off by default: lineage-based filtering is an explicit policy choice.
    exclude_superseded: bool = False
    sort_by: SortKey = SortKey.relevance
    limit: int = Field(default=20, ge=1, le=500)

    @field_validator("domain")
    @classmethod
    def _domain_lower(cls, v: str | None) -> str | None:
        return v.strip().lower() if v else v


__all__ = ["Comparator", "MetricFilter", "Query", "SortKey"]
