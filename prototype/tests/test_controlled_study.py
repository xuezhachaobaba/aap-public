"""The declared public workflow as one repeatable research case (A1–A7)."""

import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def test_complete_study_replays_real_execution_and_blocks_unfinished_attestation(tmp_path):
    output = tmp_path / "study-v1.json"
    workspace = tmp_path / "study"
    environment = os.environ.copy()
    environment["PATH"] = str(Path(sys.executable).parent) + os.pathsep + environment.get("PATH", "")
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts/run_controlled_study.py"),
         "--workspace", str(workspace), "--output", str(output)],
        cwd=ROOT, env=environment, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    archive = json.loads(output.read_text(encoding="utf-8"))
    assert archive["replay"]["matched"] is True
    assert len(archive["runs"]) == 2
    for run in archive["runs"].values():
        branches = run["branches"]
        assert branches["supported"]["summary"]["metrics"] == {"synthetic-four/accuracy": 0.75}
        assert branches["wrong-claim"]["summary"]["status"] == "contradicted"
        assert branches["sensitive"]["summary"]["metrics"] == {"synthetic-four-sensitive/accuracy": 1.0}
        assert branches["supported"]["summary"]["artifact_score"] == 0.5556
        assert branches["wrong-claim"]["summary"]["artifact_score"] == 0.4444
        for name in ("missing-authorization", "restricted-data", "capacity-mismatch", "application-data", "timeout"):
            branch = branches[name]
            assert branch["summary"]["initial_attestation"] == "blocked"
            assert branch["summary"]["artifact_score"] == 0.5
            assert branch["summary"]["initial_started"] is (name == "timeout")
        for name in ("capacity-mismatch", "application-data"):
            assert branches[name]["summary"]["restored_metrics"] == {"synthetic-four/accuracy": 0.75}
            assert branches[name]["summary"]["same_author_contract"] is True
        assert branches["unconfirmed"]["summary"]["discoverable"] == 0
        assert branches["declined"]["summary"]["attention"] == 0
        assert branches["followed"]["summary"]["attention"] == 1
    assert all(row["passed"] for row in archive["acceptance"].values())
    assert (output.with_suffix(".md")).is_file()
    # Consumers can recover every byte without the original absolute workspace.
    retained = archive["retained_files"]["files"]
    prediction_files = [entry for name, entry in retained.items() if name.endswith("predictions.json")]
    assert prediction_files
    for entry in retained.values():
        content = base64.b64decode(entry["bytes_base64"], validate=True)
        assert len(content) == entry["size_bytes"]
        assert hashlib.sha256(content).hexdigest() == entry["sha256"]
    assert "prototype/scripts/run_controlled_study.py" in archive["snapshot"]["source_sha256"]
