"""Inverted index over (benchmark, metric) for L3 corpus comparisons.

The linear scan in :mod:`aap.verify.comparison` costs O(N·M_max) per SOTA
assertion; this index answers the same peer query in O(C) for C candidates on
the key, at the price of an O(N·M) build and maintenance on registration.
Results are bit-identical to the linear path (pinned by an equivalence test):
same peers, same order (registration order within a key).
"""

from __future__ import annotations

from ..models import Artifact
from ..registry import Registry

Entry = tuple[str, str, float, float | None]  # (aid, slug, value, params_m)


class MetricIndex:
    """Maps (benchmark, metric) → peers that report that key."""

    def __init__(self, registry: Registry | None = None,
                 artifacts: list[Artifact] | None = None):
        self._entries: dict[tuple[str, str], list[Entry]] = {}
        source = registry.all() if registry is not None else (artifacts or [])
        for art in source:              # registration order → stable peer order
            self.add(art)

    def add(self, art: Artifact) -> None:
        aid = art.aid  # property: full payload hash — compute once per artifact
        # params bookkeeping per benchmark, mirroring the scope filter in
        # comparison._peers_on (peer's params_m *on the same benchmark*)
        params_by_bench: dict[str, float] = {
            m.benchmark: m.value for m in art.all_metrics() if m.metric == "params_m"}
        for m in art.all_metrics():
            self._entries.setdefault((m.benchmark, m.metric), []).append(
                (aid, art.slug, m.value, params_by_bench.get(m.benchmark)))

    def remove(self, aid: str) -> None:
        """Drop every entry of ``aid`` (unregistration / replacement)."""
        for key in list(self._entries):
            kept = [e for e in self._entries[key] if e[0] != aid]
            if kept:
                self._entries[key] = kept
            else:
                del self._entries[key]

    def sync(self, registry: "Registry") -> int:
        """Incrementally align with the registry: adds unseen aids, removes
        vanished ones.  Returns the number of artifacts whose entries changed."""
        have = {a.aid for a in registry.all()}
        indexed = {e[0] for entries in self._entries.values() for e in entries}
        changed = 0
        for gone in indexed - have:
            self.remove(gone); changed += 1
        for art in registry.all():
            if art.aid not in indexed:
                self.add(art); changed += 1
        return changed

    def peers_on(self, aid: str, benchmark: str, metric: str,
                 scope: dict[str, float | str] | None = None) -> list[tuple[str, float]]:
        """Peers reporting (benchmark, metric), excluding ``aid`` itself,
        honouring the ``max_params_m`` scope — same semantics as the scan."""
        out: list[tuple[str, float]] = []
        scope = scope or {}
        max_params = scope.get("max_params_m")
        for peer_aid, slug, value, params_m in self._entries.get((benchmark, metric), ()):
            if peer_aid == aid:
                continue
            if max_params is not None:
                if params_m is None or params_m >= float(max_params):
                    continue
            out.append((slug, value))
        return out

    def __len__(self) -> int:
        return len(self._entries)


__all__ = ["MetricIndex"]
