"""Semantic citation graph over the registry.

Edges are typed by citation relation and anchored to claim/method URNs, so the
graph answers questions keyword search cannot:

- *evolution path*: the ``extends``/``uses-method`` chain behind a module;
- *confirmation*: who reproduces whom, and do the numbers agree;
- *research gaps*: (method × benchmark) cells that nobody has filled.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from ..ids import parse_urn
from ..models import Artifact, CitationRelation
from ..registry import Registry


@dataclass(frozen=True)
class Edge:
    src: str  # artifact AID
    dst: str  # artifact AID
    relation: CitationRelation
    anchor: str | None  # "claim=c2" / "method=m1" on the target side


@dataclass
class KnowledgeGraph:
    registry: Registry
    edges: list[Edge] = field(default_factory=list)

    def build(self) -> "KnowledgeGraph":
        self.edges = []
        by_aid = {a.aid: a for a in self.registry.all()}
        for art in self.registry.all():
            for cite in art.citations:
                try:
                    urn = parse_urn(cite.target)
                except ValueError:
                    continue
                if urn.aid in by_aid:
                    anchor = f"{urn.anchor}={urn.key}" if urn.anchor else None
                    self.edges.append(Edge(art.aid, urn.aid, cite.relation, anchor))
        return self

    # ---- queries -----------------------------------------------------------

    def citations_of(self, aid: str) -> list[Edge]:
        return [e for e in self.edges if e.src == aid]

    def cited_by(self, aid: str) -> list[Edge]:
        return [e for e in self.edges if e.dst == aid]

    def method_ancestry(self, aid: str, method_id: str) -> list[str]:
        """Walk `extends` edges backwards from (aid, method) to its roots."""
        chain = [f"{aid}#{method_id}"]
        current = aid
        seen = {aid}
        while True:
            nxt = None
            for e in self.edges:
                if e.src == current and e.relation in (
                    CitationRelation.extends, CitationRelation.uses_method
                ) and e.dst not in seen:
                    nxt = e.dst
                    break
            if nxt is None:
                return chain
            seen.add(nxt)
            chain.append(nxt)
            current = nxt

    def confirmations(self, aid: str) -> list[dict]:
        """Reproduction edges pointing at `aid`, with numeric agreement."""
        out = []
        target = self.registry.get(aid)
        tindex = target.metric_index()
        for e in self.cited_by(aid):
            if e.relation not in (CitationRelation.reproduces, CitationRelation.confirms):
                continue
            src = self.registry.get(e.src)
            agreement = {}
            for m in src.all_metrics():
                t = tindex.get((m.benchmark, m.metric))
                if t:
                    denom = max(abs(t.value), 1e-9)
                    agreement[f"{m.benchmark}/{m.metric}"] = round(
                        abs(m.value - t.value) / denom, 4)
            out.append({"by": src.slug, "relation": e.relation.value,
                        "rel_delta": agreement})
        return out

    def contradictions(self) -> list[dict]:
        out = []
        for art in self.registry.all():
            for cite in art.citations:
                if cite.relation is not CitationRelation.contradicts:
                    continue
                out.append({"who": art.slug, "against": cite.target, "note": cite.note})
        return out

    # ---- gap detection -------------------------------------------------------

    def coverage_matrix(self, domain: str | None = None) -> dict[str, dict[str, float]]:
        """method slug → benchmark/metric → value, restricted to a domain."""
        matrix: dict[str, dict[str, float]] = defaultdict(dict)
        for art in self.registry.all():
            if domain and not (art.domain == domain or art.domain.startswith(domain + ".")):
                continue
            for m in art.all_metrics():
                matrix[art.slug][f"{m.benchmark}/{m.metric}"] = m.value
        return dict(matrix)

    def find_gaps(self, domain: str | None = None, min_shared: int = 2) -> list[dict]:
        """A (method, benchmark) cell is a *gap* when the benchmark is
        commonly evaluated in the domain (≥ min_shared methods report it) but
        this method does not.  Gaps are actionable: an agent can propose the
        missing experiment as a task."""
        matrix = self.coverage_matrix(domain)
        column_use: dict[str, int] = defaultdict(int)
        for row in matrix.values():
            for col in row:
                column_use[col] += 1

        popular = {c for c, n in column_use.items() if n >= min_shared}
        gaps = []
        for slug, row in sorted(matrix.items()):
            missing = sorted(popular - set(row))
            if missing:
                gaps.append({"method": slug, "missing_evaluations": missing})
        gaps.sort(key=lambda g: -len(g["missing_evaluations"]))
        return gaps


__all__ = ["Edge", "KnowledgeGraph"]
