"""Archive the T04 publication/discovery slice with three explicit role choices.

Run from prototype/ with --workspace ../scratch/<fresh-run>. No user store is
reset and an existing evidence file is never overwritten. No reproduction runs.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
import sys
from typing import Any

from aap.workflow import ExchangeScenario, run_exchange


ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path, help="fresh controlled run directory")
    parser.add_argument("--output", type=Path, default=ROOT.parent / "scratch" / "work-runs" / "experiments" / "exchange-workflow-v1.json")
    parser.add_argument("--scenario", type=Path, default=ROOT / "materials/exchange-scenario-v1.json")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("evidence already exists; use a new versioned --output")
    if args.workspace.exists() and any(args.workspace.iterdir()):
        parser.error("workspace must be empty; use a fresh directory")
    scenario = ExchangeScenario.model_validate_json(args.scenario.read_text(encoding="utf-8"))
    args.workspace.mkdir(parents=True, exist_ok=True)

    runs: dict[str, Any] = {}
    for name, confirmed, decision in (("unconfirmed", False, "follow"),
                                       ("declined", True, "decline"),
                                       ("followed", True, "follow")):
        inputs = scenario.model_dump(mode="json")
        inputs["confirmation"] = {"by": scenario.material.provided_by.model_dump(mode="json"),
                                  "confirmed": confirmed}
        inputs["decision"] = decision
        runs[name] = run_exchange(args.workspace / name, ExchangeScenario.model_validate(inputs))

    sources = [ROOT / "src/aap/workflow.py", ROOT / "src/aap/cli.py", Path(__file__), args.scenario]
    archive = {
        "schema": "aap-exchange-demo/1",
        "issue": "https://gitee.com/rivercrab3/aap/issues/IKVQWI",
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "entrypoint": "aap.workflow.run_exchange; same public workflow as aap exchange",
        "command": [sys.executable, *sys.argv],
        "snapshot": {
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
            "spec": "v1.7", "prototype": version("aap"),
            "source_sha256": {str(path.resolve().relative_to(ROOT.parent)):
                              hashlib.sha256(path.read_bytes()).hexdigest() for path in sources},
        },
        "environment": {"python": sys.version, "platform": platform.platform(),
                        "packages": {name: version(name) for name in ("aap", "pydantic", "typer")}},
        "limits": [
            "Author-provided synthetic material, scripted identities and human actions; no real identity verification.",
            "Discovery applies explicit Query rules; no learned interests or autonomous continuous push.",
            "No reproduction executed, no verification conclusions or attestations, no scientific truth claim.",
            "Single-writer local workflow; no production identity, permission or governance system.",
        ],
        "runs": runs,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as output:
        output.write(json.dumps(archive, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(args.output), "runs": {
        name: {"published": len(record["registry"]["artifacts"]),
               "attention": len(record["attention"]),
               "reviews": len(record["registry"]["reviews"])} for name, record in runs.items()
    }}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
