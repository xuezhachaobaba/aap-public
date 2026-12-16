"""Data-access requests and grants for ``application-required`` datasets (v1.3).

Private data does not make a result unverifiable forever — it makes
verification *negotiable*.  This module gives that negotiation protocol shape:

- :class:`DataRequest`  a typed application from an agent identity (purpose,
  artifact, dataset scope).  Data stewards can weigh requests by the agent's
  reputation instead of a bare email address.
- :class:`DataGrant`    a scoped, expiring, nonced grant.  Grants are part of
  L2 evidence: an audit can answer *who authorized this verification run,
  under what scope, until when*.
- :class:`DataGrantLedger`  file-backed grant store; L2 preconditions consult
  it before deciding a contract is executable.

Grants also feed the reputation ledger as ``data.grant`` events, making data
stewardship a first-class activity rather than an off-protocol favour.
"""

from __future__ import annotations

import json
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..models import Artifact, DatasetAvailability


@dataclass
class DataRequest:
    requester: str          # aap-agent URN or contact
    artifact_aid: str
    dataset_id: str
    purpose: str = "L2 reproduction of the declaring artifact"

    def render(self, artifact: Artifact) -> str:
        ds = next((d for d in artifact.datasets if d.id == self.dataset_id), None)
        name = ds.name if ds else self.dataset_id
        return (f"AAP data-access request\n"
                f"  from: {self.requester}\n"
                f"  artifact: {self.artifact_aid}\n"
                f"  dataset: {self.dataset_id} ({name})\n"
                f"  purpose: {self.purpose}")


@dataclass
class DataGrant:
    artifact_aid: str
    dataset_id: str
    grantee: str            # who may use it (agent identity)
    scope: str
    nonce: str
    granted_at: str
    expires_at: str

    def active(self, now: str | None = None) -> bool:
        now = now or datetime.now(timezone.utc).isoformat()
        return self.expires_at > now

    def covers(self, artifact_aid: str, dataset_id: str, grantee: str) -> bool:
        return (self.artifact_aid == artifact_aid
                and self.dataset_id == dataset_id
                and self.grantee == grantee)


class DataGrantLedger:
    """File-backed store of active and historical grants."""

    def __init__(self, root: str | Path):
        self.path = Path(root) / "data-grants.json"
        self.grants: list[DataGrant] = []
        if self.path.exists():
            for raw in json.loads(self.path.read_text()):
                self.grants.append(DataGrant(**raw))

    def issue(self, artifact_aid: str, dataset_id: str, grantee: str,
              scope: str = "single L2 reproduction run",
              days: int = 14) -> DataGrant:
        now = datetime.now(timezone.utc)
        grant = DataGrant(
            artifact_aid=artifact_aid, dataset_id=dataset_id, grantee=grantee,
            scope=scope, nonce=secrets.token_hex(8),
            granted_at=now.isoformat(),
            expires_at=(now + timedelta(days=days)).isoformat())
        self.grants.append(grant)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps([g.__dict__ for g in self.grants], indent=1))
        return grant

    def active_grant(self, artifact_aid: str, dataset_id: str, grantee: str) -> DataGrant | None:
        return next((g for g in self.grants
                     if g.covers(artifact_aid, dataset_id, grantee) and g.active()), None)


def resolve_data_access(artifact: Artifact, grantee: str,
                        grants: DataGrantLedger | None) -> dict:
    """Per-dataset resolution used by L2 preconditions.

    Returns ``{dataset_id: {"availability", "resolvable", "reason"}}``.
    ``resolvable`` means *this verifier, in this session, can satisfy the
    declared availability* — a declaration of fact, not a judgment on the
    artifact.
    """
    out = {}
    for ds in artifact.eval_datasets():
        entry = {"availability": ds.availability.value, "resolvable": True, "reason": ""}
        if ds.availability in (DatasetAvailability.embedded, DatasetAvailability.downloadable):
            entry["reason"] = "data ships with the artifact or a pinned location"
        elif ds.availability is DatasetAvailability.api:
            entry["reason"] = "contract executes against the declared endpoint"
        elif ds.availability is DatasetAvailability.application_required:
            grant = grants.active_grant(artifact.aid, ds.id, grantee) if grants else None
            if grant:
                entry["reason"] = f"active grant {grant.nonce} (scope: {grant.scope})"
            else:
                entry.update(resolvable=False,
                             reason="data-access:application-required — apply via "
                                    f"{ds.auth.apply_to if ds.auth else 'declared channel'}")
        elif ds.availability is DatasetAvailability.restricted:
            entry.update(resolvable=False,
                         reason="data-access:restricted — not obtainable; L3 comparability only")
        out[ds.id] = entry
    return out


__all__ = ["DataRequest", "DataGrant", "DataGrantLedger", "resolve_data_access"]
