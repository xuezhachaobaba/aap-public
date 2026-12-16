"""Content-addressed identifiers and citation URNs.

Every AAP artifact gets a deterministic *AID* (``aap:<16 hex chars>``) computed
over the canonical JSON serialization of its core payload.  Because the ID is
content-addressed, the same artifact registered by two different repositories
collapses to the same AID — deduplication and integrity checking come for free.

Fine-grained citation URNs anchor references to a *piece* of a work::

    aap:<aid>                 the artifact as a whole
    aap:<aid>#claim=c2        a specific claim
    aap:<aid>#method=m1       a specific reusable method module
    aap:<aid>#asset=a3        a specific asset (code, weights, dataset)
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

AID_PREFIX = "aap:"
AID_RE = re.compile(r"^aap:[0-9a-f]{16}$")
URN_RE = re.compile(
    r"^aap:(?P<aid>[0-9a-f]{16})(?:#(?P<anchor>claim|method|asset)=(?P<key>[A-Za-z0-9_.-]+))?$"
)


def canonical_json(payload: dict) -> str:
    """Deterministic JSON: sorted keys, no whitespace, ASCII only."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def content_hash(payload: dict) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def compute_aid(payload: dict) -> str:
    """AID = ``aap:`` + first 16 hex chars of the SHA-256 of canonical JSON."""
    return AID_PREFIX + content_hash(payload)[:16]


def is_aid(value: str) -> bool:
    return bool(AID_RE.match(value))


@dataclass(frozen=True)
class Urn:
    """A parsed citation URN."""

    aid: str
    anchor: str | None  # "claim" | "method" | "asset" | None
    key: str | None

    def __str__(self) -> str:
        base = self.aid
        return f"{base}#{self.anchor}={self.key}" if self.anchor else base


def parse_urn(value: str) -> Urn:
    m = URN_RE.match(value.strip())
    if not m:
        raise ValueError(f"invalid AAP URN: {value!r} (expected aap:<aid>[#anchor=key])")
    return Urn(aid=AID_PREFIX + m.group("aid"), anchor=m.group("anchor"), key=m.group("key"))


def urn_for(aid: str, anchor: str | None = None, key: str | None = None) -> str:
    return str(Urn(aid=aid, anchor=anchor, key=key))
