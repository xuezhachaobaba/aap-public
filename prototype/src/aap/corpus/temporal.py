"""SOTA temporal analysis over dated (benchmark, metric, value) entries.

Pure functions so the "record setter / reign duration" logic is unit-testable;
the experiment scripts feed them real archive rows and combine the results
with the protocol's L3 comparison rule (via :class:`aap.verify.index.MetricIndex`)
for the "would L3 still pass it today" half.
"""

from __future__ import annotations

from dataclasses import dataclass

Entry = tuple[str, float, bool, str]  # (aid, value, higher_is_better, date)


@dataclass
class Record:
    setter: str            # aid of the entry that set the record
    date: str              # ISO date it was set
    value: float
    beaten_on: str | None    # ISO date a strictly better entry appeared; None = still reigning
    reign_months: float      # until beaten, censored at `snapshot` otherwise


def strictly_better(candidate: float, base: float, higher_is_better: bool) -> bool:
    return candidate > base if higher_is_better else candidate < base


def record_setters(entries: list[Entry], snapshot: str) -> list[Record]:
    """Entries that strictly improved the running best at their date.

    Ties do not set records (an equal value does not beat the incumbent).
    ``reign_months`` is censored at ``snapshot`` for still-reigning records.
    """
    dated = sorted((e for e in entries if e[3]), key=lambda e: (e[3], e[0]))
    out: list[Record] = []
    best: float | None = None
    current: Record | None = None
    for aid, value, hib, date in dated:
        if best is None or strictly_better(value, best, hib):
            if current is not None:      # a new record closes the old one's reign
                current.beaten_on = date
                current.reign_months = _months(current.date, date)
                out.append(current)
            best = value
            current = Record(setter=aid, date=date, value=value,
                             beaten_on=None, reign_months=_months(date, snapshot))
    if current is not None:
        out.append(current)
    return out


def _months(d1: str, d2: str) -> float:
    import datetime as _dt
    a = _dt.date.fromisoformat(d1[:10])
    b = _dt.date.fromisoformat(d2[:10])
    return round((b - a).days / 30.44, 1)


__all__ = ["Record", "Entry", "record_setters", "strictly_better"]
