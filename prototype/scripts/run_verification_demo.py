"""Archive real inference through the public exchange CLI.

Use --with-controls for T06 blocked/resumed execution and T07 separately
permitted disclosure and principal attestation. Use fresh output/workspace paths.
The complete archive remains owner-local, including reports never made public.
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from typing import Any

from aap.models import PrincipalRef, Query, ReproResources
from aap.verification import ExecutionLimits, VerificationAuthorization, VerificationInput
from aap.workflow import AuthorConfirmation, AuthorMaterial, ExchangeScenario, ExchangeWorkflow


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = ROOT.parent
AUTHOR = PrincipalRef(name="冻结分类器合成案例作者（脚本模拟）")
OWNER = PrincipalRef(name="冻结分类器验证主人（脚本模拟）")
OTHER = PrincipalRef(name="其他科研人员（可见性观察角色）")
MATERIAL_FILES = ("classify.py", "samples.json", "samples-sensitive.json", "weights.json")
BRANCHES = (
    ("supported", "base", True),
    ("supported-replay", "base", True),
    ("sensitive", "sensitive", True),
    ("wrong-claim", "wrong-claim", True),
    ("missing-authorization", "base", None),
    ("refused-authorization", "base", False),
    ("restricted-data", "restricted-data", True),
    ("capacity-mismatch", "capacity-mismatch", True),
)


def sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as output:
        output.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def require(condition: bool, explanation: str) -> None:
    if not condition:
        raise RuntimeError(explanation)


def material_for(variant: str, contents: dict[str, bytes]) -> AuthorMaterial:
    """Each variant is an explicit author declaration, before publication."""
    sensitive = variant == "sensitive"
    benchmark = "synthetic-four-sensitive" if sensitive else "synthetic-four"
    reported = 1.0 if variant in ("sensitive", "wrong-claim") else 0.75
    selected = {
        "a1": contents["classify.py"],
        "a2": contents["samples-sensitive.json" if sensitive else "samples.json"],
        "a3": contents["weights.json"],
    }
    if variant == "timeout":
        selected["a1"] = b"import sys, time\nprint('controlled task started', flush=True)\nprint('partial error stream', file=sys.stderr, flush=True)\ntime.sleep(10)\n"
    elif variant == "execution-error":
        selected["a1"] = b"import sys\nprint('controlled execution attempted', flush=True)\nprint('controlled failure', file=sys.stderr, flush=True)\nsys.exit(7)\n"
    conditions = [
        "仅适用于本成果摘要绑定的四个明确合成样本、冻结系数及 CPU 推理命令。",
        "没有训练、随机性、外部数据或外部论文复现；不外推泛化或科学真实性。",
        "CPU RAM 0.01 GB 与磁盘 0.001 GB 是情景化作者资源声明，不是实测峰值。",
    ]
    if sensitive:
        conditions.append("作者单独发布的输入敏感性变体：s4 features=[1,0]，使用独立 benchmark；accuracy 声明 1.0。")
    if variant == "wrong-claim":
        conditions.append("人为构造的错误声明：原始样本与公式不变，故意把 accuracy 声明为 1.0，以观察数值矛盾。")
    if variant == "restricted-data":
        conditions.append("合成权限情景：作者将 d1 声明为 restricted；本地留存字节不代表验证方已获使用许可。")
    if variant == "capacity-mismatch":
        conditions.append("合成容量情景：验证方自报 CPU RAM 0.005 GB，低于作者声明；没有测量实际内存不足。")
    if variant == "application-data":
        conditions.append("明确模拟的数据许可情景：作者声明须申请，访问 grant 与主人执行授权分开；字节不变。")
    if variant in ("timeout", "execution-error"):
        conditions.append(f"明确的人为执行异常样例 {variant}：作者提供替代脚本以核对状态记录，不作为数值矛盾。")
    dataset: dict[str, Any] = {
        "id": "d1", "name": f"作者明确提供的四点合成数据（{variant}）",
        "availability": "embedded", "location": "inline:samples.json", "sha256": sha256(selected["a2"]),
    }
    if variant == "restricted-data":
        dataset["availability"] = "restricted"
    elif variant == "application-data":
        dataset.update(availability="application-required", auth={"apply_to": "mailto:synthetic-author@example.invalid"})
    return AuthorMaterial(
        provided_by=AUTHOR,
        source=f"作者主动提供的冻结分类器材料；显式作者变体 {variant}；角色与人类动作由脚本模拟。",
        fields={
            "slug": f"frozen-classifier-{variant}",
            "title": f"冻结分类器合成计算（作者变体 {variant}）",
            "abstract_human": "按冻结线性公式逐样本 CPU 推理，实际计算 accuracy 并保存预测；无训练。",
            "domain": "ml.classification",
            "research_problem": "作者声明的四个合成输入在冻结公式下得到什么准确率？",
            "contributions": ["提供可手算的合成输入、冻结权重与逐样本预测证据"],
            "authors": [{"name": AUTHOR.name}],
            "keywords": ["synthetic", "frozen-classifier"],
            "claims": [{
                "id": "c1", "type": "performance",
                "statement": f"仅在作者变体 {variant} 的声明条件下，{benchmark}/accuracy={reported}。"
                             + (" 此为人为构造的错误声明。" if variant == "wrong-claim" else ""),
                "metrics": [{"benchmark": benchmark, "metric": "accuracy", "value": reported,
                             "environment": {"python": ">=3.11", "device": "CPU",
                                             "dependencies": "Python standard library only"}}],
                "evidence": ["a1", "a2", "a3"],
            }],
            "methods": [{"id": "m1", "name": "冻结线性分类器",
                         "description": "score=2*x1-x2-0.5; prediction=int(score>=0); accuracy=correct/n。"}],
            "assets": [{"id": key, "type": kind, "uri": f"inline:{filename}", "sha256": sha256(selected[key])}
                       for key, kind, filename in (("a1", "repro-script", "classify.py"),
                                                   ("a2", "dataset", "samples.json"),
                                                   ("a3", "weights", "weights.json"))],
            "datasets": [dataset],
            "repro": {
                "command": ["python", "classify.py", "samples.json", "weights.json"],
                "entrypoint_asset": "a1", "timeout_s": 30, "tolerance": 0.001,
                "expect_metrics": [f"{benchmark}/accuracy"],
                "resources": {"cpu_ram_gb": 0.01, "disk_gb": 0.001},
            },
            "limitations": conditions,
        },
        inline_contents={key: value.decode("utf-8") for key, value in selected.items()},
    )


def preview_plan(workspace: Path, material: AuthorMaterial, branch: str) -> dict[str, Any]:
    """Present the contract through public operations; never execute in preview."""
    workflow = ExchangeWorkflow(workspace)
    draft = workflow.prepare(material)
    require(not draft.gaps, f"{branch}: author material has gaps: {draft.gaps}")
    publication = workflow.publish(draft.draft_id, confirmed=True, by=AUTHOR)
    require(publication["status"] == "published", f"{branch}: publication failed")
    aid = publication["aid"]
    workflow.discover(OWNER, Query(domain="ml"))
    workflow.choose(OWNER, aid, decision="follow")
    limits = ExecutionLimits(timeout_s=0.2 if branch == "timeout" else 2, capacity=ReproResources(
        cpu_ram_gb=0.005 if branch == "capacity-mismatch" else 0.25, disk_gb=0.05))
    plan = workflow.verification_plan(
        OWNER, aid, limits=limits, request_id=sha256(f"T05-demo:{branch}".encode())[:32])
    require(workflow.record(OWNER)["private_verification"] == [], f"{branch}: preview executed")
    return plan


def file_bundle(directory: Path) -> dict[str, dict[str, Any]]:
    """Embed all retained files so a single archive can restore their bytes."""
    bundle = {}
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            require(not path.is_symlink(), f"refusing evidence symlink: {path}")
            content = path.read_bytes()
            bundle[path.relative_to(directory).as_posix()] = {
                "size_bytes": len(content), "sha256": sha256(content),
                "encoding": "base64", "bytes_base64": base64.b64encode(content).decode("ascii"),
            }
    return bundle


def observe_run(workspace: Path, record: dict[str, Any], branch: str) -> dict[str, Any]:
    report, = record["private_verification"]
    workflow = ExchangeWorkflow(workspace)
    public = workflow.record()
    other = workflow.record(OTHER)
    require(public["registry"]["reviews"] == [], f"{branch}: private report entered shared reviews")
    require("private_verification" not in public, f"{branch}: public view contains private reports")
    require(other["private_verification"] == [], f"{branch}: another owner sees the private report")
    require(report["report_id"] not in json.dumps(public), f"{branch}: report id leaked into public record")
    require(workflow.registry.reviews_for(report["artifact_aid"]) == [], f"{branch}: shared review persisted")
    require(all(score["n_principals"] == 0 for score in public["artifact_reputation"]),
            f"{branch}: unsigned execution changed artifact reputation")
    require(workflow.private_report(OWNER, report["report_id"]) == report,
            f"{branch}: private report did not survive reopening")
    expected_status = {"supported": "supported", "supported-replay": "supported", "sensitive": "supported",
                       "wrong-claim": "contradicted", "timeout": "incomplete",
                       "execution-error": "execution-error"}.get(branch, "not-executed")
    require(report["status"] == expected_status, f"{branch}: unexpected status {report['status']}")
    expected_started = expected_status != "not-executed"
    execution = report["execution"]
    require(execution["started"] is expected_started, f"{branch}: unexpected execution state")
    require(report["verdict"] == ("reject" if branch in ("wrong-claim", "execution-error") else "needs-human"),
            f"{branch}: changed conservative verdict")
    if branch == "timeout":
        require(execution.get("timed_out") is True and execution["ran"] is True,
                "timeout must record an attempted run")
        require(execution["effective_timeout_s"] == 0.2 and execution["duration_s"] < 3,
                "timeout did not respect the owner wall-time limit")
    if expected_status in ("supported", "contradicted"):
        benchmark = "synthetic-four-sensitive" if branch == "sensitive" else "synthetic-four"
        expected_actual = 1.0 if branch == "sensitive" else 0.75
        require(execution["reproduced"] == {f"{benchmark}/accuracy": expected_actual},
                f"{branch}: unexpected actual calculation")
        predictions = json.loads((Path(execution["workdir"]) / "predictions.json").read_text(encoding="utf-8"))
        require(len(predictions) == 4 and sum(row["correct"] for row in predictions) / 4 == expected_actual,
                f"{branch}: predictions do not support the actual metric")
    return {
        "artifact_aid": report["artifact_aid"], "status": report["status"], "verdict": report["verdict"],
        "verified": report["verified"], "started": execution["started"], "reason": report["reason"],
        "reproduced": execution.get("reproduced", {}), "deltas": execution.get("deltas", {}),
        "shared_reviews": len(public["registry"]["reviews"]), "other_owner_private_reports": 0,
        "artifact_reputation": public["artifact_reputation"], "private_report_reopened": True,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path, help="new or empty run root; never reset")
    parser.add_argument("--output", required=True, type=Path, help="new versioned evidence JSON, e.g. ../scratch/work-runs/experiments/private-verification-v2.json")
    parser.add_argument("--materials", type=Path, default=ROOT / "materials/frozen-classifier-v1",
                        help="author asset directory containing the four frozen classifier files")
    parser.add_argument("--with-controls", action="store_true",
                        help="also exercise T06 resumption and T07 disclosure/attestation through the same CLI")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    output = args.output.resolve()
    if output.exists():
        parser.error("output already exists; choose a new versioned --output")
    if not re.search(r"-v[0-9]+\.json$", output.name):
        parser.error("--output must have a versioned name ending in -vN.json")
    if workspace.exists() and (not workspace.is_dir() or any(workspace.iterdir())):
        parser.error("--workspace must be a new or empty directory")
    if output == workspace or workspace in output.parents:
        parser.error("keep --output outside --workspace so the evidence bundle cannot contain itself")
    try:
        contents = {name: (args.materials / name).read_bytes() for name in MATERIAL_FILES}
        for content in contents.values():
            content.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        parser.error(f"cannot read author materials: {exc}")
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "tmp").mkdir()
    environment = os.environ.copy()
    environment["TMPDIR"] = str(workspace / "tmp")
    runs: dict[str, Any] = {}
    branches = (*BRANCHES, ("application-data", "application-data", True),
                ("timeout", "timeout", True), ("execution-error", "execution-error", True)) if args.with_controls else BRANCHES
    for branch, variant, approved in branches:
        material = material_for(variant, contents)
        plan = preview_plan(workspace / "plan-preview" / branch, material, branch)
        authorization = None if approved is None else VerificationAuthorization(
            **plan["scope"], plan_id=plan["plan_id"], by=OWNER, approved=approved)
        scenario = ExchangeScenario(
            material=material, confirmation=AuthorConfirmation(by=AUTHOR, confirmed=True),
            owner=OWNER, interest=Query(domain="ml"), decision="follow",
            verification=VerificationInput(authorization=authorization),
        )
        scenario_path = workspace / "scenarios" / f"{branch}.json"
        write_json(scenario_path, scenario.model_dump(mode="json"))
        branch_workspace = workspace / "runs" / branch
        command = [sys.executable, "-m", "aap.cli", "exchange", str(scenario_path),
                   "--workspace", str(branch_workspace)]
        started_at = datetime.now(timezone.utc).isoformat()
        completed = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True, timeout=120)
        (scenario_path.parent / f"{branch}.stdout.json").write_bytes(completed.stdout)
        (scenario_path.parent / f"{branch}.stderr.log").write_bytes(completed.stderr)
        require(completed.returncode == 0,
                f"{branch}: CLI exit={completed.returncode}: {completed.stderr.decode('utf-8', errors='replace')}")
        record = json.loads(completed.stdout)
        summary = observe_run(branch_workspace, record, branch)
        runs[branch] = {
            "scenario": scenario.model_dump(mode="json"), "plan_preview": plan,
            "command": command, "cwd": str(ROOT), "started_at": started_at,
            "finished_at": datetime.now(timezone.utc).isoformat(), "cli_returncode": completed.returncode,
            "cli_stderr": completed.stderr.decode("utf-8", errors="replace"),
            "owner_record": record, "shared_record": ExchangeWorkflow(branch_workspace).record(),
            "summary": summary,
        }
    controls: dict[str, Any] = {}
    if args.with_controls:
        from feedback_controls import exercise_feedback_controls
        from verification_controls import exercise_resource_controls

        def invoke(action: dict[str, Any], branch_workspace: Path, step: str) -> dict[str, Any]:
            action_path = workspace / "actions" / f"{step}.json"
            write_json(action_path, action)
            command = [sys.executable, "-m", "aap.cli", "exchange", str(action_path),
                       "--workspace", str(branch_workspace)]
            completed = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True, timeout=120)
            action_path.with_suffix(".stdout.json").write_bytes(completed.stdout)
            action_path.with_suffix(".stderr.log").write_bytes(completed.stderr)
            require(completed.returncode == 0,
                    f"{step}: CLI failed: {completed.stderr.decode('utf-8', errors='replace')}")
            return json.loads(completed.stdout)

        controls["resources"] = exercise_resource_controls(runs, invoke, workspace)
        controls["feedback"] = exercise_feedback_controls(runs, invoke, workspace)
    first = runs["supported"]["summary"]
    replay = runs["supported-replay"]["summary"]
    replay_keys = ("artifact_aid", "status", "verdict", "reproduced", "deltas")
    require(all(first[key] == replay[key] for key in replay_keys), "independent base replay differs")
    sources = sorted((ROOT / "src/aap").rglob("*.py")) + [
        Path(__file__).resolve(), ROOT / "tests/test_private_verification_workflow.py",
        ROOT / "tests/test_exchange_workflow.py", REPOSITORY / "spec/AAP-Spec-v1.7.md",
        REPOSITORY / "GLOSSARY.md", ROOT / "materials/frozen-classifier-v1/README.md",
    ]
    if args.with_controls:
        sources.extend([ROOT / "scripts/feedback_controls.py", ROOT / "scripts/verification_controls.py",
                        ROOT / "tests/test_report_feedback_workflow.py", ROOT / "tests/test_blocked_verification_workflow.py"])
    archived_files = file_bundle(workspace)
    # Decode the actual archived bytes, checking that every embedded file can be restored.
    for path, entry in archived_files.items():
        restored = base64.b64decode(entry["bytes_base64"], validate=True)
        require(len(restored) == entry["size_bytes"] and sha256(restored) == entry["sha256"],
                f"evidence bundle integrity failed: {path}")
    archive = {
        "schema": "aap-private-verification-demo/2" if args.with_controls else "aap-private-verification-demo/1",
        "issue": "https://gitee.com/rivercrab3/aap/issues/IKVQWK",
        "additional_issues": ["https://gitee.com/rivercrab3/aap/issues/IKVQWN", "https://gitee.com/rivercrab3/aap/issues/IKVQWV"] if args.with_controls else [],
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "visibility": "owner-local archive; only individually authorized snapshots appear in workflow public views" if args.with_controls else "owner-local archive; no report publication authorization or shared publication",
        "entrypoint": "Each actual branch invokes python -m aap.cli exchange; public Workflow only for plan preview and observations.",
        "command": [sys.executable, *sys.argv], "cwd": str(Path.cwd()),
        "snapshot": {
            "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPOSITORY, text=True).strip(),
            "working_tree_status": subprocess.check_output(["git", "status", "--short"], cwd=REPOSITORY, text=True),
            "spec": "v1.7", "prototype": version("aap"),
            "source_sha256": {path.relative_to(REPOSITORY).as_posix(): sha256(path.read_bytes()) for path in sources},
        },
        "environment": {"python": sys.version, "executable": sys.executable, "platform": platform.platform(),
                        "packages": {name: version(name) for name in ("aap", "pydantic", "typer")},
                        "cli_tmpdir": environment["TMPDIR"]},
        "author_materials": {name: {"sha256": sha256(content), "size_bytes": len(content),
                                    "encoding": "base64", "bytes_base64": base64.b64encode(content).decode("ascii")}
                             for name, content in contents.items()},
        "runs": runs,
        "controls": controls,
        "replay": {"independent_workspaces": True, "same_fields": list(replay_keys), "matched": True},
        "retained_files": {"root": str(workspace), "path_semantics": "paths are relative to root; decode bytes_base64 and verify sha256 to restore",
                           "files": archived_files, "source_directories_preserved": True},
        "limitations": [
            "Real per-sample CPU inference and metric calculation on explicitly synthetic data with author-frozen coefficients; no training, external paper reproduction or scientific truth proof.",
            "Author variants each declare their own inputs, metrics and conditions; wrong-claim is intentionally fabricated for this controlled demonstration.",
            "Identities, human decisions, restricted data and capacity mismatch are scripted scenarios; no real identity verification or measured hardware shortage.",
            "Wall time and one-run authorization are enforced; CPU RAM and disk are self-declared preconditions, not measured peaks or enforced resource isolation.",
            "This archive is owner-local. Only report snapshots with their own explicit disclosure permission are shared; human attestation is a separate scripted decision." if args.with_controls else "Reports and this complete archive are owner-local; no disclosure permission, shared reviews, feedback attestations or reputation updates are created.",
            "Single-writer local workflow and scrubbed subprocess environment; no production authentication, permission system, network isolation or full resource sandbox.",
            "Absolute paths in retained reports describe the original run; retained_files carries every persistent workspace file as bytes with a checksum for independent recovery.",
        ],
    }
    write_json(output, archive)
    print(json.dumps({"output": str(output), "workspace": str(workspace),
                      "retained_file_count": len(archived_files), "base_replay_matched": True,
                      "runs": {name: run["summary"] for name, run in runs.items()}},
                     ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
