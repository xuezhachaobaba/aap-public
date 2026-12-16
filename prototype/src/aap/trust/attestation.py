"""Layer 3 — artifact-level reputation via principal-attested reproduction (v1.6 §6.8).

Before v1.6, reputation lived only on ``(agent_id, activity)`` and an
artifact's reproduction history never aggregated into a trust signal, while
§8.2 of the spec admitted the ledger lacked external ground truth and
anti-Sybil governance.  This module anchors the missing human: a follower
agent's reproduction only counts once its **principal** signs an attestation.

Design rules (all normative, spec §6.8):

1. **Principal dedup** — one attestation per ``(principal, artifact)``, the
   latest one wins.  A hundred agents of the same principal count once; farming
   artifact reputation means forging distinct *human* identities.
2. **Follower-reputation weighting** — the increment a signature contributes
   is the follower's ``repro.attest`` activity score *at signing time* (the
   pre-event value, so a single event cannot inflate its own weight).  The
   event writes back to the follower's own ledger.
3. **Negative events count** — ``contradicted`` attestations enter the same
   Beta posterior as failures.  A likes-only ledger always inflates.
4. **Anti-Goodhart** — the aggregate MUST NOT feed L1–L3 routing.  It always
   ships with provenance (n_principals, outcome split, follower scores); the
   protocol never publishes a bare scalar ranking.
5. **Freshness linkage** — a confirmed attestation refreshes the verdict
   stamp's TTL start (:func:`refresh_on_attestation`); a contradicted one
   belongs on the dispute path instead.

Known boundary (spec §6.8, deliberate): rings of colluding principals are
beyond protocol detection — the gentlemen's-agreement edge.  The ledger's duty
is dedup, full audit trail, and queryable ring visibility, not collusion
elimination.  Signatures (principal-key signing, replay protection) are a
production concern, not implemented here.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..ids import is_aid
from ..models import PrincipalRef
from .freshness import VerdictStamp
from .reputation import PRIOR_ALPHA, PRIOR_BETA, ReputationLedger

#: the agent-ledger activity a reproduction attestation writes back to
REPRO_ATTEST_ACTIVITY = "repro.attest"


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AttestationOutcome(str, Enum):
    confirmed = "confirmed"
    contradicted = "contradicted"


class ReproAttestation(_StrictModel):
    """A principal's signature over a follower agent's reproduction of an
    artifact.  Without a principal there is no attestation — unattested
    reproduction events MAY be recorded elsewhere (the citation graph keeps
    its confirms/contradicts edges) but MUST NOT touch this ledger."""

    artifact_aid: str
    outcome: AttestationOutcome
    follower: str = Field(description="agent id of the reproducing follower")
    principal: PrincipalRef
    evidence_ref: str = Field(description="L2 report id or reproduces/… citation URN")
    scope: list[str] = Field(default_factory=list, examples=[["b/acc"]])
    attested_at: datetime

    @model_validator(mode="after")
    def _aid_shape(self) -> "ReproAttestation":
        if not is_aid(self.artifact_aid):
            raise ValueError(f"artifact_aid must be a full AID (aap:…16 hex), got {self.artifact_aid!r}")
        return self

    @property
    def principal_key(self) -> str:
        """Dedup key: ORCID when declared, else the principal's name."""
        return self.principal.orcid or self.principal.name


class ArtifactReputationLedger:
    """Aggregates principal-attested reproductions into artifact-level Beta
    scores.  Holds the latest attestation per ``(principal, artifact)`` plus
    the weight each carried at signing time (for audit and ring visibility)."""

    def __init__(self, agent_ledger: ReputationLedger):
        self.agent_ledger = agent_ledger
        # aid -> principal_key -> (attestation, weight_at_signing)
        self._latest: dict[str, dict[str, tuple[ReproAttestation, float]]] = {}

    def apply(self, att: ReproAttestation) -> dict:
        """Record an attestation.  Returns an audit record; superseded (older
        than the stored attestation of the same principal) events are ignored."""
        per_artifact = self._latest.setdefault(att.artifact_aid, {})
        stored = per_artifact.get(att.principal_key)
        if stored is not None and stored[0].attested_at > att.attested_at:
            return {"applied": False, "reason": "superseded",
                    "principal": att.principal_key, "artifact": att.artifact_aid}
        weight = self.agent_ledger.score(att.follower, REPRO_ATTEST_ACTIVITY)  # pre-event
        per_artifact[att.principal_key] = (att, weight)
        self.agent_ledger.record_event(
            att.follower, REPRO_ATTEST_ACTIVITY,
            success=att.outcome is AttestationOutcome.confirmed, weight=1.0)
        return {"applied": True, "principal": att.principal_key,
                "artifact": att.artifact_aid, "weight": round(weight, 4)}

    def score(self, artifact_aid: str) -> dict:
        """Beta posterior over deduped, weighted events — always with the
        provenance the anti-Goodhart clause requires (never a bare scalar)."""
        events = self._latest.get(artifact_aid, {})
        confirmed_w = sum(w for att, w in events.values()
                          if att.outcome is AttestationOutcome.confirmed)
        contradicted_w = sum(w for att, w in events.values()
                             if att.outcome is AttestationOutcome.contradicted)
        score = ((PRIOR_ALPHA + confirmed_w)
                 / (PRIOR_ALPHA + PRIOR_BETA + confirmed_w + contradicted_w))
        n_confirmed = sum(1 for att, _ in events.values()
                          if att.outcome is AttestationOutcome.confirmed)
        n_contradicted = len(events) - n_confirmed
        follower_scores = sorted(
            round(self.agent_ledger.score(att.follower, REPRO_ATTEST_ACTIVITY), 4)
            for att, _ in events.values())
        return {
            "artifact_aid": artifact_aid,
            "score": round(score, 4),
            "n_principals": len(events),
            "confirmed": n_confirmed,
            "contradicted": n_contradicted,
            "follower_reputation": follower_scores,  # post-event, per follower
        }

    def attestations(self, artifact_aid: str) -> list[ReproAttestation]:
        """Audit view: the deduped attestation set of one artifact (ring
        visibility — who signed, when, on what evidence)."""
        return [att for att, _ in
                sorted(self._latest.get(artifact_aid, {}).values(),
                       key=lambda pair: pair[0].attested_at)]

    def mutual_attestation_clusters(
        self, artifact_principals: dict[str, set[str]],
    ) -> list[dict]:
        """Ring-visibility query (§6.8 boundary duty): surface mutual-attestation
        clusters — the queryable shape of a collusion ring.

        ``artifact_principals`` maps artifact AID → the principal keys
        accountable for it (derivable from the envelope's agent authors).
        A directed edge ``P_a → P_b`` records "P_a attested an artifact of
        P_b"; a strongly connected component of size ≥ 2 is a mutual cluster.
        A star of honest admirers around one popular author is *not* strongly
        connected and is not flagged.  Detection is visibility, not verdict:
        clusters are surfaced for humans and venue policy, never auto-punished
        — the protocol's answer to rings is a paper trail, not a ban hammer.
        Self-attestations (principal signs their own artifact) are reported
        alongside, since they are the degenerate ring of size one."""
        edges: dict[str, set[str]] = {}
        involved: dict[tuple[str, str], set[str]] = {}  # (pa, pb) -> artifacts
        for aid, per_principal in self._latest.items():
            authors = artifact_principals.get(aid, set())
            for att in (a for a, _ in per_principal.values()):
                pa = att.principal_key
                for pb in authors:
                    if pa == pb:
                        continue
                    edges.setdefault(pa, set()).add(pb)
                    involved.setdefault((pa, pb), set()).add(aid)

        clusters = []
        for comp in _strongly_connected_components(edges):
            if len(comp) < 2:
                continue
            members = sorted(comp)
            internal = [k for k in involved if k[0] in comp and k[1] in comp]
            artifacts = sorted({a for k in internal for a in involved[k]})
            clusters.append({
                "members": members,
                "size": len(members),
                "internal_attestations": len(internal),
                "artifacts": artifacts,
            })
        clusters.sort(key=lambda c: (-c["size"], c["members"]))

        self_attestations = sorted({
            f"{att.principal_key} -> {aid}"
            for aid, per_principal in self._latest.items()
            for att in (a for a, _ in per_principal.values())
            if att.principal_key in artifact_principals.get(aid, set())
        })
        if self_attestations:
            clusters.append({"self_attestations": self_attestations})
        return clusters


def _strongly_connected_components(edges: dict[str, set[str]]) -> list[set[str]]:
    """Tarjan SCC over a small directed graph (nodes = edge endpoints)."""
    nodes: set[str] = set(edges)
    for targets in edges.values():
        nodes |= targets
    index, low = {}, {}
    on_stack, stack, comps = set(), [], []
    counter = [0]

    def strongconnect(v: str) -> None:
        # iterative Tarjan: the attestation graphs here are tiny, but loops
        # stay bounded regardless of future corpus sizes
        work = [(v, iter(sorted(edges.get(v, ()))))]
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        while work:
            node, it = work[-1]
            advanced = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter[0]
                    counter[0] += 1
                    stack.append(w)
                    on_stack.add(w)
                    work.append((w, iter(sorted(edges.get(w, ())))))
                    advanced = True
                    break
                elif w in on_stack:
                    low[node] = min(low[node], index[w])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = set()
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.add(w)
                    if w == node:
                        break
                comps.append(comp)

    for v in sorted(nodes):
        if v not in index:
            strongconnect(v)
    return comps


def refresh_on_attestation(stamp: VerdictStamp, att: ReproAttestation) -> VerdictStamp:
    """§6.8 rule 5: a *confirmed* attestation is fresh evidence, so it moves
    the stamp's TTL start to the later of (stamp issue date, attestation
    date); corpus size and verdict are untouched.  Contradicted attestations
    do not refresh anything — they belong on the dispute path (§6.4)."""
    if att.outcome is not AttestationOutcome.confirmed:
        raise ValueError("only confirmed attestations refresh a verdict stamp; "
                         "contradicted ones go to the dispute ladder")
    att_date = att.attested_at.date().isoformat()
    return VerdictStamp(aid=stamp.aid, key=stamp.key,
                        issued_on=max(stamp.issued_on, att_date),
                        corpus_size=stamp.corpus_size, verdict=stamp.verdict)


__all__ = [
    "ArtifactReputationLedger",
    "AttestationOutcome",
    "REPRO_ATTEST_ACTIVITY",
    "ReproAttestation",
    "refresh_on_attestation",
]
