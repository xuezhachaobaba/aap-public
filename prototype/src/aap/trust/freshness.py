"""Verdict freshness (v1.5): verdicts decay, snapshots do not.

The temporal study showed 76.6% of historical SOTA records are eventually
beaten (median reign ~7 months) — an L3 verdict is a statement about a corpus
snapshot, and the snapshot ages.  This module gives that fact protocol shape:

- a verdict stamp carries when it was issued and the corpus version it saw;
- a TTL derived from the key's historical record-transition rate (or a global
  default) predicts when re-verification is due;
- corpus growth beyond a trigger ratio marks stamps stale even before the TTL.

Stale is a *status*, not a verdict change: stale verdicts re-enter the queue;
they are not silently flipped.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class VerdictStamp:
    aid: str
    key: str                     # benchmark/metric
    issued_on: str               # ISO date
    corpus_size: int             # registry size when issued
    verdict: str                 # e.g. "pass" | "falsified"


@dataclass
class FreshnessPolicy:
    ttl_days: int = 212          # ≈ 7 months — global median reign (PwC study)
    growth_trigger: float = 0.20  # corpus grew ≥20% → stale regardless of TTL


def is_stale(stamp: VerdictStamp, *, now: str, corpus_size_now: int | None = None,
             ttl_days: int | None = None,
             growth_trigger: float | None = None) -> tuple[bool, str]:
    """Returns (stale, reason).  Stale verdicts are queued for re-verification,
    never silently invalidated."""
    ttl = ttl_days if ttl_days is not None else FreshnessPolicy.ttl_days
    trigger = (growth_trigger if growth_trigger is not None
               else FreshnessPolicy.growth_trigger)
    age = (date.fromisoformat(now) - date.fromisoformat(stamp.issued_on)).days
    if age >= ttl:
        return True, f"ttl: {age}d ≥ {ttl}d"
    if corpus_size_now is not None and stamp.corpus_size > 0:
        growth = (corpus_size_now - stamp.corpus_size) / stamp.corpus_size
        if growth >= trigger:
            return True, f"corpus-growth: +{growth:.0%} ≥ {trigger:.0%}"
    return False, ""


def coverage(reigns: list[float], ttl_months: float) -> float:
    """Fraction of record transitions covered by a TTL: a verdict issued the
    day a record was set stays valid until the next transition; TTL covers it
    iff reign ≥ ttl.  (Censored reigns count as covered — never beaten.)"""
    if not reigns:
        return 0.0
    covered = sum(1 for r in reigns if r >= ttl_months)
    return round(covered / len(reigns), 4)


__all__ = ["VerdictStamp", "FreshnessPolicy", "is_stale", "coverage"]
