"""L1 — static verification (format, completeness, asset resolvability).

L1 is deliberately cheap and deterministic: no execution, no network.  It
answers "is this a well-formed, self-consistent, locally complete artifact?"
"""

from __future__ import annotations

from ..models import Artifact, AssetType, CheckResult, CheckStatus, ClaimType
from ..registry import Registry


def check_l1(artifact: Artifact, registry: Registry) -> list[CheckResult]:
    checks: list[CheckResult] = []

    # 1. metrics that declare repeated runs must carry uncertainty
    #    (deterministic quantities like parameter counts are exempt)
    n_no_ci = sum(1 for m in artifact.all_metrics() if m.n_seeds and not m.has_uncertainty)
    checks.append(
        CheckResult(
            name="metric-uncertainty",
            status=CheckStatus.warn if n_no_ci else CheckStatus.pass_,
            detail=f"{n_no_ci} multi-seed metric(s) without confidence interval"
            if n_no_ci else "all multi-seed metrics report CI",
        )
    )

    # 2. performance claims are backed by reproducible assets
    has_perf = any(c.type in (ClaimType.performance, ClaimType.ablation) for c in artifact.claims)
    has_code = any(a.type in (AssetType.code, AssetType.repro_script) for a in artifact.assets)
    if has_perf:
        external = artifact.evidence_provenance == "external-evidence"
        if has_code and artifact.repro:
            status = CheckStatus.pass_
            detail = "performance claims are repro-ready"
        elif external and not artifact.repro:
            # third-party reported numbers: comparable at L3, never verifiable
            # at L2 — the missing contract stays visible instead of failing fast
            status = CheckStatus.warn
            detail = ("external evidence: no reproduction contract; "
                      "verification obligations remain open")
        else:
            status = CheckStatus.fail
            missing = [t for t in ("code-asset", "repro-spec") if not (has_code if t == "code-asset" else artifact.repro)]
            detail = f"performance claims missing: {', '.join(missing)}"
        checks.append(CheckResult(name="reproducibility-readiness", status=status, detail=detail))
    else:
        checks.append(CheckResult(name="reproducibility-readiness", status=CheckStatus.skipped,
                                  detail="no performance claims"))

    # 3. inline assets resolve and match their declared content digest
    missing_inline = []
    bad_digest = []
    for asset in artifact.assets:
        if not asset.uri.startswith("inline:"):
            continue
        if registry.asset_content(artifact.aid, asset.id) is None:
            missing_inline.append(asset.id)
        elif not registry.verify_asset_digest(artifact.aid, asset.id):
            bad_digest.append(asset.id)
    asset_failures = missing_inline + bad_digest
    checks.append(
        CheckResult(
            name="asset-resolution",
            status=CheckStatus.fail if asset_failures else CheckStatus.pass_,
            detail=(f"inline assets missing content: {missing_inline}; digest mismatch: {bad_digest}"
                     if asset_failures else f"{len(artifact.assets)} asset(s) resolve and verify"),
        )
    )

    # 4. citations point at existing artifacts and, when anchored, entities
    unresolved = []
    known = {a.aid.removeprefix("aap:"): a for a in registry.all()}
    for citation in artifact.citations:
        parsed = citation.target.removeprefix("aap:").split("#", 1)
        target = known.get(parsed[0])
        if target is None:
            unresolved.append(citation.target)
            continue
        if len(parsed) == 2:
            anchor, key = parsed[1].split("=", 1)
            exists = {"claim": target.claim_by_id, "method": target.method_by_id,
                      "asset": target.asset_by_id}[anchor](key) is not None
            if not exists:
                unresolved.append(citation.target)
    checks.append(
        CheckResult(
            name="citation-resolution",
            status=CheckStatus.warn if unresolved else CheckStatus.pass_,
            detail=f"citations unresolved: {unresolved}" if unresolved else
            f"{len(artifact.citations)} citation(s) resolve locally",
        )
    )

    # 5. duplicate (benchmark, metric) readings inside the artifact
    keys = [(m.benchmark, m.metric) for m in artifact.all_metrics()]
    dups = sorted({k for k in keys if keys.count(k) > 1})
    checks.append(
        CheckResult(
            name="metric-key-uniqueness",
            status=CheckStatus.fail if dups else CheckStatus.pass_,
            detail=f"ambiguous metric keys: {dups}" if dups else "metric keys unique",
        )
    )

    # 5b. dataset declarations are well-formed (shape is schema-enforced; this
    # pins the *pairing* between embedded datasets and the asset store)
    if artifact.datasets:
        missing_embedded = [
            d.id for d in artifact.datasets
            if d.availability.value == "embedded"
            and d.location and not d.location.startswith("inline:")
            and d.sha256 is None]
        manifested = sum(1 for d in artifact.datasets if d.manifest)
        checks.append(CheckResult(
            name="dataset-declaration",
            status=CheckStatus.warn if missing_embedded else CheckStatus.pass_,
            detail=(f"dataset declarations need checksums: {missing_embedded}" if missing_embedded
                    else f"{len(artifact.datasets)} dataset declaration(s), "
                         f"{manifested} with content manifest"),
        ))

    # 5c. run-record cross-consistency (v1.6 §4.8, warn level): declared run
    #     records must reference a declared metric environment and agree with
    #     it on every overlapping key.  Mismatches are warnings, not failures —
    #     configuration drift and fabrication cannot be told apart by a static
    #     check, so the artifact goes to humans instead of being auto-rejected.
    rr_assets = [a for a in artifact.assets if a.type is AssetType.run_record]
    if rr_assets:
        problems = []
        index = artifact.metric_index()
        for asset in rr_assets:
            rr = asset.run_record
            assert rr is not None  # schema-enforced pairing
            if not asset.sha256:
                problems.append(f"{asset.id}: run-record without sha256")
            ref = rr.environment_ref.split("/", 1)
            metric = index.get((ref[0], ref[1])) if len(ref) == 2 else None
            if metric is None:
                problems.append(f"{asset.id}: unresolved environment_ref {rr.environment_ref!r}")
                continue
            declared = metric.environment_summary()
            mismatched = {k: (declared[k], v) for k, v in rr.env_snapshot.items()
                          if k in declared and declared[k] != v}
            if mismatched:
                problems.append(f"{asset.id}: environment mismatch {mismatched}")
        checks.append(CheckResult(
            name="run-record-consistency",
            status=CheckStatus.warn if problems else CheckStatus.pass_,
            detail=(f"run-record problems: {problems}" if problems
                    else f"{len(rr_assets)} run-record(s) consistent with declared environments"),
        ))

    # 5d. lineage checks (v1.7 §4.11, warn level): declared supersedes must
    #     resolve in the registry and match the content it claims to replace.
    #     Dangling lineage and lineage/content mismatch are surfaced for humans,
    #     not auto-rejected — a registry that hasn't seen the predecessor yet
    #     (federated lag) is different from fabricated lineage, and L1 cannot
    #     tell them apart.
    if artifact.supersedes:
        problems = []
        for target in artifact.supersedes:
            try:
                prior = registry.get(target)
            except Exception:
                problems.append(f"lineage-dangling: {target} not registered")
                continue
            if prior.slug != artifact.slug:
                problems.append(f"lineage-mismatch: {target} has slug {prior.slug!r}, "
                                f"this envelope claims {artifact.slug!r}")
        checks.append(CheckResult(
            name="lineage-resolution",
            status=CheckStatus.warn if problems else CheckStatus.pass_,
            detail=(f"lineage problems: {problems}" if problems
                    else f"supersedes {len(artifact.supersedes)} artifact(s), lineage resolves"),
        ))

    # 5e. reading-requirements consistency (v1.7 §4.10, warn level): a declared
    #     min_context_tokens far below the envelope's canonical size is a
    #     self-inconsistent declaration.  Token count is a deterministic
    #     chars/4 estimate — the check is a sanity floor, not a tokenizer.
    guide = artifact.guide
    if guide is not None and guide.processing is not None \
            and guide.processing.min_context_tokens is not None:
        from ..ids import canonical_json
        estimated_tokens = len(canonical_json(artifact.core_payload())) // 4
        declared = guide.processing.min_context_tokens
        checks.append(CheckResult(
            name="processing-requirements",
            status=(CheckStatus.warn if declared < estimated_tokens else CheckStatus.pass_),
            detail=(f"declared min_context_tokens={declared} < estimated envelope size "
                    f"~{estimated_tokens} tokens (chars/4 heuristic)"
                    if declared < estimated_tokens else
                    f"min_context_tokens={declared} consistent with envelope size ~{estimated_tokens}"),
        ))

    # 6. ethics/limitations hygiene (warn)
    if not artifact.limitations:
        checks.append(CheckResult(name="limitations-declared", status=CheckStatus.warn,
                                  detail="no limitations declared"))
    return checks


__all__ = ["check_l1"]
