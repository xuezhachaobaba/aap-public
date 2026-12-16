"""Layer 3 — Trust: agent identities.

Every participating agent (reviewer, reproducer, researcher) carries a
persistent identity.  Reputation is *not* stored on the identity; it lives in
the :class:`aap.trust.reputation.ReputationLedger`, keyed by ``(agent_id,
activity)``, so identities remain portable while reputation is earned.
"""

from __future__ import annotations

import hashlib
import re
from enum import Enum
from typing import Literal

from pydantic import Field, model_validator

from .artifact import StrictModel

AGENT_RE = re.compile(r"^aap-agent:[a-z0-9][a-z0-9-]*#[0-9a-f]{8}$")

CAPABILITIES = Literal[
    "review.l1", "review.l2", "review.l3",      # automated review levels
    "review.l4",                                  # human expert judgement
    "reproduction", "survey", "experiment", "analysis", "composition",
    "arbitration",
]


class AgentKind(str, Enum):
    reviewer = "reviewer"
    reproducer = "reproducer"
    researcher = "researcher"
    arbiter = "arbiter"
    human_expert = "human-expert"   # human acting through an agent facade


class AgentIdentity(StrictModel):
    name: str
    kind: AgentKind
    capabilities: list[CAPABILITIES] = Field(default_factory=list)
    organization: str | None = None
    model: str | None = None  # underlying model/system, e.g. "gpt-5-lab"
    key_hint: str | None = Field(default=None, description="public key fingerprint")

    @property
    def agent_id(self) -> str:
        h = hashlib.sha256(
            f"{self.name}|{self.kind.value}|{','.join(sorted(self.capabilities))}|{self.organization or ''}"
            .encode()
        ).hexdigest()[:8]
        return f"aap-agent:{self.name.lower().replace(' ', '-')}#{h}"

    @model_validator(mode="after")
    def _l4_needs_human(self) -> "AgentIdentity":
        if "review.l4" in self.capabilities and self.kind is not AgentKind.human_expert:
            raise ValueError("review.l4 capability is reserved for human experts")
        return self


__all__ = ["AGENT_RE", "AgentIdentity", "AgentKind"]
