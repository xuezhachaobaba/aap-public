"""Layer 2 — Interaction: the artifact registry.

A file-backed, content-addressed store.  In production this is a federated
service (like Crossref + a package registry); in the prototype it is a
directory of canonical-JSON envelopes plus an asset store for ``inline:``
content (e.g. reproduction scripts), which keeps the demo ecosystem
self-contained and offline.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from .ids import canonical_json, is_aid
from .models import Artifact, AssetType, ReviewReport

DEFAULT_STORE = Path(__file__).parent / "default_store"


class RegistryError(Exception):
    pass


class NotFoundError(RegistryError):
    pass


class DuplicateError(RegistryError):
    pass


class Registry:
    """Artifact + review store with inline asset contents.

    Concurrency: the prototype is single-writer — the file-backed store has
    no locking; concurrent Registry instances on one root will race.  Production
    deployments MUST front this interface with a single-writer service (or a
    real database).  Read-only iteration (``all()``, L3 scans) is safe against
    in-process mutation only because ``all()`` copies the cache."""

    def __init__(self, root: str | Path = DEFAULT_STORE):
        self.root = Path(root)
        self.artifacts_dir = self.root / "artifacts"
        self.assets_dir = self.root / "assets"
        self.reviews_dir = self.root / "reviews"
        for d in (self.artifacts_dir, self.assets_dir, self.reviews_dir):
            d.mkdir(parents=True, exist_ok=True)
        self._cache: dict[str, Artifact] = {}
        self._load()

    # ---- lifecycle -----------------------------------------------------

    def _load(self) -> None:
        self._cache.clear()
        for p in sorted(self.artifacts_dir.glob("*.json")):
            art = Artifact.model_validate_json(p.read_text())
            self._cache[art.aid] = art

    @staticmethod
    def _aid_to_filename(aid: str) -> str:
        return aid.removeprefix("aap:") + ".json"

    def register(self, artifact: Artifact, *, replace: bool = False) -> str:
        """Register an artifact; returns its AID. Idempotent on content."""
        aid = artifact.aid
        existing = self._cache.get(aid)
        if existing and not replace:
            return aid  # content-addressed: identical content is a no-op
        if existing and existing.version != artifact.version and not replace:
            raise DuplicateError(
                f"AID collision for different versions; use replace=True to overwrite"
            )
        path = self.artifacts_dir / self._aid_to_filename(aid)
        path.write_text(canonical_json(artifact.model_dump(mode="json")))
        self._cache[aid] = artifact
        return aid

    # ---- lookup --------------------------------------------------------

    def get(self, aid: str) -> Artifact:
        if not is_aid(aid):
            raise RegistryError(f"malformed AID: {aid!r}")
        try:
            return self._cache[aid]
        except KeyError:
            raise NotFoundError(f"artifact not found: {aid}") from None

    def all(self) -> list[Artifact]:
        return list(self._cache.values())

    def superseded_aids(self) -> set[str]:
        """AIDs declared superseded by any registered envelope (v1.7 §4.11).

        Lineage filtering is opt-in at query level; the registry only reports
        the set, it never mutates the corpus on its own."""
        return {aid for art in self._cache.values() for aid in (art.supersedes or [])}

    def __len__(self) -> int:
        return len(self._cache)

    def by_slug(self, slug: str) -> Artifact | None:
        return next((a for a in self._cache.values() if a.slug == slug), None)

    # ---- inline asset store --------------------------------------------

    def put_asset_content(self, aid: str, asset_id: str, content: str | bytes) -> None:
        d = self.assets_dir / aid.removeprefix("aap:")
        d.mkdir(parents=True, exist_ok=True)
        mode = "wb" if isinstance(content, bytes) else "w"
        (d / asset_id).write_text(content) if mode == "w" else (d / asset_id).write_bytes(content)

    def verify_asset_digest(self, aid: str, asset_id: str) -> bool:
        art = self.get(aid)
        asset = art.asset_by_id(asset_id)
        if asset is None:
            raise RegistryError(f"unknown asset {aid}/{asset_id}")
        content = self.asset_content(aid, asset_id)
        if content is None or not asset.sha256:
            return False
        return hashlib.sha256(content.encode()).hexdigest().lower() == asset.sha256.lower()

    def asset_content(self, aid: str, asset_id: str) -> str | None:
        p = self.assets_dir / aid.removeprefix("aap:") / asset_id
        return p.read_text() if p.exists() else None

    def materialize_inline_assets(self, aid: str, target_dir: Path) -> Path:
        """Write all inline assets of an artifact into ``target_dir`` (for L2 runs)."""
        art = self.get(aid)
        target_dir.mkdir(parents=True, exist_ok=True)
        root = target_dir.resolve()
        for asset in art.assets:
            if asset.uri.startswith("inline:"):
                content = self.asset_content(aid, asset.id)
                if content is None:
                    raise RegistryError(f"missing inline content for {aid}/{asset.id}")
                if not self.verify_asset_digest(aid, asset.id):
                    raise RegistryError(f"digest mismatch for {aid}/{asset.id}")
                relative = Path(asset.uri.removeprefix("inline:"))
                destination = (root / relative).resolve()
                if destination != root and root not in destination.parents:
                    raise RegistryError(f"inline asset escapes materialization directory: {asset.uri}")
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text(content)
        return target_dir

    # ---- review store ----------------------------------------------------

    def add_review(self, report: ReviewReport) -> str:
        rid = f"r{len(list(self.reviews_dir.glob('*.json'))) + 1:04d}-{report.artifact_aid.removeprefix('aap:')}"
        (self.reviews_dir / f"{rid}.json").write_text(
            canonical_json(report.model_dump(mode="json"))
        )
        return rid

    def reviews_for(self, aid: str) -> list[ReviewReport]:
        reports = []
        for p in sorted(self.reviews_dir.glob("*.json")):
            r = ReviewReport.model_validate_json(p.read_text())
            if r.artifact_aid == aid:
                reports.append((p.stem, r))
        return [r for _, r in reports]

    def review_by_id(self, rid: str) -> tuple[str, ReviewReport] | None:
        p = self.reviews_dir / f"{rid}.json"
        if not p.exists():
            return None
        return rid, ReviewReport.model_validate_json(p.read_text())

    def reset(self) -> None:
        """Wipe the store (demo/tests)."""
        self._cache.clear()
        for d in (self.artifacts_dir, self.assets_dir, self.reviews_dir):
            if d.exists():
                shutil.rmtree(d)
            d.mkdir(parents=True, exist_ok=True)

    def dump_index(self) -> str:
        return json.dumps(
            {aid: {"slug": a.slug, "title": a.title, "version": a.version}
             for aid, a in sorted(self._cache.items())},
            indent=2,
        )


__all__ = ["Registry", "RegistryError", "NotFoundError", "DuplicateError", "AssetType"]
