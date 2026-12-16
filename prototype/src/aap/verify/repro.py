"""L2 — reproduction verification.

Runs the artifact's repro contract in the sandbox and compares reproduced
numbers against *reported* numbers using the artifact's own tolerance.  The
output is a machine-comparable delta table, not prose.

v1.3 semantics — two exits that must not be conflated:

- **numeric contradiction** (the contract ran and produced a metric that
  disagrees beyond tolerance) is a fabrication signal → ``fail`` → reject;
- **unusable evidence** (data preconditions unsatisfiable, timeout, spawn
  failure, no parseable metrics, declared metric never produced) means
  automation cannot settle anything → ``unsupported`` → escalate to humans,
  in line with R3/R6: no evidence is never a pass, and it is not a rejection
  either.
"""

from __future__ import annotations

from dataclasses import asdict
import hashlib
from pathlib import Path
import platform
import shutil
import sys

from ..models import Artifact, CheckResult, CheckStatus, ReproResources
from ..registry import Registry, RegistryError
from ..trust.data_access import DataGrantLedger, resolve_data_access
from .runner import RunnerError, parse_metrics_blob, run_command, scratch_dir



def _pitfall_hints(artifact: Artifact, failure_text: str) -> list[dict]:
    """Author-declared pitfalls matching this failure — diagnostic data only;
    they attach to evidence and never change a check status."""
    if artifact.guide is None or not failure_text:
        return []
    return artifact.guide.matches(failure_text)

def _required_datasets(artifact: Artifact) -> list:
    """Datasets the contract depends on: explicit ids, else all eval-role ones."""
    ids = artifact.repro.requires_datasets if artifact.repro else []
    if ids:
        by_id = {d.id: d for d in artifact.eval_datasets()}
        return [by_id[i] for i in ids if i in by_id]
    return artifact.eval_datasets()


DEFAULT_MAX_TOLERANCE = 0.05


def check_l2(artifact: Artifact, registry: Registry,
             grants: DataGrantLedger | None = None,
             verifier_id: str = "aap-agent:auto-reviewer",
             max_tolerance: float | None = None,
             capacity: ReproResources | None = None,
             *, timeout_s: float | None = None,
             evidence_dir: Path | None = None) -> tuple[list[CheckResult], dict]:
    """Returns (checks, evidence) where evidence is JSON-safe for reports.

    ``capacity`` (v1.7 §5.3) is the verifier's *self-declared* capacity; when
    both it and the contract's ``resources`` are known and the declaration
    exceeds capacity on any dimension, the run is "execution impossible" →
    unsupported → needs-human.  No capacity knowledge → unchanged behaviour."""
    evidence: dict = {"ran": False}

    if artifact.repro is None:
        return ([CheckResult(name="repro-run", status=CheckStatus.skipped,
                             detail="no repro spec; L2 is not a verification pass")], evidence)

    if evidence_dir is not None and artifact.repro.venue != "local-sandbox":
        evidence.update(started=False, venue=artifact.repro.venue)
        return ([CheckResult(name="repro-venue", status=CheckStatus.unsupported,
                             detail=f"private runner does not implement venue {artifact.repro.venue}")], evidence)

    # adversarial hardening: an author-declared tolerance far beyond venue
    # policy makes L2 vacuous (any number passes); surface it instead of
    # silently honouring it (a warning, not a rejection — some metrics justify
    # wide tolerances; the venue decides)
    checks_pre: list[CheckResult] = []
    cap = max_tolerance if max_tolerance is not None else DEFAULT_MAX_TOLERANCE
    if artifact.repro.tolerance > cap:
        checks_pre.append(CheckResult(
            name="tolerance-plausibility", status=CheckStatus.warn,
            detail=f"declared tolerance {artifact.repro.tolerance} exceeds the "
                   f"venue cap {cap}; L2 pass is correspondingly weak"))

    # Keep declarations and current access evidence even when a precondition
    # prevents execution. Capacity is a caller declaration, not a measurement.
    access = resolve_data_access(artifact, verifier_id, grants)
    evidence.update({
        "started": False,
        "author_resources": (artifact.repro.resources.model_dump(mode="json")
                             if artifact.repro.resources is not None else None),
        "capacity": capacity.model_dump(mode="json") if capacity is not None else None,
        "data_access": access,
    })

    # 0a. resource preconditions (v1.7): declared vs the verifier's known capacity
    if artifact.repro.resources is not None and capacity is not None:
        short = artifact.repro.resources.exceeds(capacity)
        if short:
            return (checks_pre + [CheckResult(
                name="repro-resource-capacity", status=CheckStatus.unsupported,
                detail="verifier capacity cannot satisfy declared resources: "
                       + "; ".join(short))], evidence)



    # 0. data preconditions: can THIS verifier satisfy the declared availability?
    unresolvable = {i: e["reason"] for i, e in access.items() if not e["resolvable"]}
    if unresolvable:
        detail = "; ".join(f"{i}: {r}" for i, r in sorted(unresolvable.items()))
        evidence["pitfall_hints"] = _pitfall_hints(artifact, detail)
        return (checks_pre + [CheckResult(name="data-preconditions",
                                          status=CheckStatus.unsupported,
                                          detail=detail)], evidence)

    effective_timeout = min(artifact.repro.timeout_s, timeout_s) if timeout_s is not None else artifact.repro.timeout_s
    evidence.update({
        "started": False, "command": list(artifact.repro.command),
        "author_timeout_s": artifact.repro.timeout_s, "authorized_timeout_s": timeout_s,
        "effective_timeout_s": effective_timeout, "venue": artifact.repro.venue,
        "host_environment": {"python": sys.version,
                             "platform": f"{platform.system()}-{platform.release()}-{platform.machine()}"},
        "capacity": capacity.model_dump(mode="json") if capacity is not None else None,
    })
    workdir = (evidence_dir / "workdir").resolve() if evidence_dir is not None else scratch_dir().resolve()
    if evidence_dir is not None:
        workdir.mkdir(parents=True, exist_ok=False)
    try:
        try:
            registry.materialize_inline_assets(artifact.aid, workdir)
            if evidence_dir is not None:
                shutil.copytree(workdir, evidence_dir / "inputs")
                evidence["input_snapshots"] = [
                    {"path": str(path.resolve()), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "size_bytes": path.stat().st_size}
                    for path in sorted((evidence_dir / "inputs").rglob("*")) if path.is_file()
                ]
            outcome = run_command(artifact.repro.command, workdir, effective_timeout,
                                  evidence_dir=evidence_dir)
        except (RunnerError, RegistryError, OSError) as e:
            evidence["error"] = str(e)
            if isinstance(e, RunnerError) and e.outcome is not None:
                evidence.update(asdict(e.outcome))
                evidence["ran"] = e.outcome.started
            evidence["pitfall_hints"] = _pitfall_hints(artifact, str(e))
            return (
                checks_pre + [CheckResult(name="repro-run", status=CheckStatus.unsupported,
                                          detail=f"execution not possible: {e}")],
                evidence,
            )
        evidence.update(asdict(outcome))
        evidence.update({"ran": True, "stdout_tail": outcome.stdout[-500:]})
        checks: list[CheckResult] = list(checks_pre)

        if not outcome.ok:
            evidence["pitfall_hints"] = _pitfall_hints(
                artifact, outcome.stdout[-500:] + outcome.stderr[-500:])
            checks.append(CheckResult(name="repro-run", status=CheckStatus.fail,
                                      detail=f"exit={outcome.returncode}: {outcome.stderr[-200:]}"))
            return checks, evidence
        checks.append(CheckResult(name="repro-run", status=CheckStatus.pass_,
                                  detail=f"exit=0 in {outcome.duration_s}s"))

        try:
            reproduced = parse_metrics_blob(outcome.stdout)
        except RunnerError as e:
            evidence["pitfall_hints"] = _pitfall_hints(artifact, outcome.stdout[-500:])
            checks.append(CheckResult(name="repro-metrics-format", status=CheckStatus.unsupported,
                                      detail=f"no usable metrics produced: {e}"))
            return checks, evidence
        checks.append(CheckResult(name="repro-metrics-format", status=CheckStatus.pass_,
                                  detail=f"parsed {len(reproduced)} metric(s)"))
        evidence["reproduced"] = reproduced

        # compare each declared expectation against the reported values
        report_index: dict[str, float] = {}
        for m in artifact.all_metrics():
            report_index[f"{m.benchmark}/{m.metric}"] = m.value

        tol = artifact.repro.tolerance
        deltas: dict[str, dict[str, float]] = {}
        n_fail = 0
        expected = set(artifact.repro.expect_metrics)
        reported_keys = set(report_index)
        if not expected:
            checks.append(CheckResult(name="repro-consistency", status=CheckStatus.fail,
                                      detail="reproduction contract declares no expected metrics"))
            return checks, evidence
        missing_expectations = reported_keys - expected
        if missing_expectations:
            checks.append(CheckResult(
                name="repro-coverage", status=CheckStatus.fail,
                detail=f"reported metrics missing from contract: {sorted(missing_expectations)}"))
            n_fail += len(missing_expectations)
        for key in artifact.repro.expect_metrics:
            reported = report_index.get(key)
            got = reproduced.get(key)
            if reported is None:
                checks.append(CheckResult(
                    name=f"repro-match::{key}", status=CheckStatus.fail,
                    detail=f"metric {key} not reported in artifact"))
                n_fail += 1
                continue
            if got is None:
                # the contract ran but never produced a declared metric:
                # unusable evidence, not a numeric contradiction
                checks.append(CheckResult(
                    name=f"repro-match::{key}", status=CheckStatus.unsupported,
                    detail=f"metric {key} not produced by run"))
                continue
            rel = abs(got - reported) / max(abs(reported), 1e-9)
            deltas[key] = {"reported": reported, "reproduced": got, "rel_delta": round(rel, 6)}
            checks.append(CheckResult(
                name=f"repro-match::{key}", status=CheckStatus.pass_ if rel <= tol else CheckStatus.fail,
                detail=f"reported={reported} reproduced={got} rel_delta={rel:.4f} tol={tol}",
            ))
            if rel > tol:
                n_fail += 1
        evidence["deltas"] = deltas
        checks.append(CheckResult(
            name="repro-consistency", status=CheckStatus.pass_ if n_fail == 0 else CheckStatus.fail,
            detail="all expectations within tolerance" if n_fail == 0 else f"{n_fail} expectation(s) violated",
        ))
        return checks, evidence
    finally:
        if evidence_dir is None:
            # Only remove the unique scratch directory allocated for this run.
            assert workdir.name.startswith("aap-repro-")
            shutil.rmtree(workdir, ignore_errors=True)
        else:
            evidence["retained_directory"] = str(evidence_dir.resolve())
            evidence["output_files"] = [
                {"path": str(path.resolve()), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                 "size_bytes": path.stat().st_size}
                for path in sorted(workdir.rglob("*")) if path.is_file() and not path.is_symlink()
            ]


__all__ = ["check_l2"]
