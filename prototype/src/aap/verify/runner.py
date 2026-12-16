"""Local L2 command runner: scrubbed environment and a bounded process group.

This is a controlled subprocess demonstration, not a container, network policy,
or production resource isolation. Optional evidence files preserve full streams.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time


class RunnerError(Exception):
    def __init__(self, message: str, outcome: RunOutcome | None = None):
        super().__init__(message)
        self.outcome = outcome


@dataclass
class RunOutcome:
    returncode: int
    stdout: str
    stderr: str
    duration_s: float
    workdir: str
    parsed: dict[str, float] = field(default_factory=dict)
    started: bool = True
    timed_out: bool = False
    started_at: str = ""
    finished_at: str = ""
    environment: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out


def parse_metrics_blob(text: str) -> dict[str, float]:
    """Extract the last JSON object printed to stdout (the metrics contract)."""
    for line in reversed(text.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                blob = json.loads(line)
            except (ValueError, OverflowError) as exc:
                raise RunnerError(f"invalid JSON metrics: {exc}") from exc
            if blob and all(type(value) in (int, float) for value in blob.values()):
                try:
                    metrics = {key: float(value) for key, value in blob.items()}
                except (ValueError, OverflowError) as exc:
                    raise RunnerError(f"invalid numeric metrics: {exc}") from exc
                if not all(math.isfinite(value) for value in metrics.values()):
                    raise RunnerError("metrics must be finite numbers")
                return metrics
    raise RunnerError("no JSON metrics object found in stdout")


def _stop_group(proc: subprocess.Popen) -> None:
    """Also stop descendants if the direct child already exited (POSIX)."""
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL)
        elif proc.poll() is None:
            proc.kill()
    except ProcessLookupError:
        pass


def run_command(command: list[str], workdir: Path, timeout_s: float = 120,
                *, evidence_dir: Path | None = None) -> RunOutcome:
    if not command:
        raise RunnerError("empty command")
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(workdir),
        "PYTHONUNBUFFERED": "1",
        "AAP_SANDBOX": "1",
    }
    start = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()
    stdout = b""
    stderr = b""
    timed_out = False
    proc = None
    out_file = err_file = None
    try:
        if evidence_dir is not None:
            evidence_dir.mkdir(parents=True, exist_ok=True)
            out_file = (evidence_dir / "stdout.bin").open("xb")
            err_file = (evidence_dir / "stderr.bin").open("xb")
        proc = subprocess.Popen(
            command, cwd=str(workdir), stdout=out_file or subprocess.PIPE,
            stderr=err_file or subprocess.PIPE, env=env,
            start_new_session=(os.name == "posix"),
        )
        try:
            if out_file is None:
                stdout, stderr = proc.communicate(timeout=timeout_s)
            else:
                proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            _stop_group(proc)
            if out_file is None and timed_out:
                stdout, stderr = proc.communicate()
            else:
                proc.wait()
    except OSError as exc:
        outcome = RunOutcome(
            returncode=-1, stdout="", stderr=str(exc), duration_s=time.monotonic() - start,
            workdir=str(workdir), started=proc is not None, started_at=started_at,
            finished_at=datetime.now(timezone.utc).isoformat(), environment=env,
        )
        raise RunnerError(f"execution not possible: {exc}", outcome) from exc
    finally:
        if out_file is not None:
            out_file.close()
        if err_file is not None:
            err_file.close()
    if evidence_dir is not None:
        stdout = (evidence_dir / "stdout.bin").read_bytes()
        stderr = (evidence_dir / "stderr.bin").read_bytes()
    assert proc is not None
    outcome = RunOutcome(
        returncode=proc.returncode,
        stdout=stdout.decode("utf-8", errors="replace"),
        stderr=stderr.decode("utf-8", errors="replace"),
        duration_s=round(time.monotonic() - start, 6), workdir=str(workdir),
        timed_out=timed_out, started_at=started_at,
        finished_at=datetime.now(timezone.utc).isoformat(), environment=env,
    )
    if timed_out:
        raise RunnerError(f"repro timed out after {timeout_s}s", outcome)
    return outcome


def scratch_dir(prefix: str = "aap-repro-") -> Path:
    return Path(tempfile.mkdtemp(prefix=prefix))


__all__ = ["RunOutcome", "RunnerError", "parse_metrics_blob", "run_command", "scratch_dir"]
