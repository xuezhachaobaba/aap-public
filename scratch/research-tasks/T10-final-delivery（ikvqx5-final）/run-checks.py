"""Run the applicable full regression after the figure utility change."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PYTHON = REPO / "scratch/ikvqwi-workflow/.venv/bin/python"
TMP = HERE / "tmp"
TMP.mkdir(exist_ok=True)
command = [str(PYTHON), "-m", "pytest", f"--basetemp={HERE / 'pytest-final'}", f"--junitxml={HERE / 'pytest.xml'}", "--tb=short"]
started = datetime.datetime.now(datetime.timezone.utc).isoformat()
env = dict(os.environ, TMPDIR=str(TMP), PATH=str(PYTHON.parent) + os.pathsep + os.environ.get("PATH", ""), VIRTUAL_ENV=str(PYTHON.parent.parent))
result = subprocess.run(command, cwd=REPO / "prototype", env=env, capture_output=True, text=True)
(HERE / "pytest.stdout.log").write_text(result.stdout)
(HERE / "pytest.stderr.log").write_text(result.stderr)
record = {
    "reason": "T10 changed only the archived-data figure utility; public workflow source and tests match the 62-file T08 validation manifest.",
    "baseline": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
    "command": command,
    "cwd": str(REPO / "prototype"),
    "started_at": started,
    "finished_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "exit_code": result.returncode,
    "figure_generator_sha256": hashlib.sha256((REPO / "prototype/scripts/gen_paper_figures.py").read_bytes()).hexdigest(),
    "stdout": "scratch/ikvqx5-final/pytest.stdout.log",
    "stderr": "scratch/ikvqx5-final/pytest.stderr.log",
}
if (HERE / "pytest.xml").is_file():
    record["pytest"] = ET.parse(HERE / "pytest.xml").getroot()[0].attrib
(HERE / "checks.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps({key: record[key] for key in ["exit_code", "pytest"]}, indent=2))
raise SystemExit(result.returncode)
