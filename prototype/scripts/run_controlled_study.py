"""Re-run the controlled A1–A7 research case through public exchange operations.

One invocation runs two independent rounds, retains complete owner-local evidence,
checks semantic replay, and writes a versioned archive plus a readable report.
Roles and decisions are explicit scripted inputs. Only the CPU task is computed.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
from importlib.metadata import distributions, version
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from typing import Any

from pydantic import TypeAdapter

from aap.exchange_actions import ExchangeAction, run_exchange_action
from aap.models import Query
from aap.workflow import AuthorConfirmation, ExchangeScenario, run_exchange
from run_verification_demo import AUTHOR, MATERIAL_FILES, OTHER, OWNER, ROOT, file_bundle, material_for, require, sha256, write_json


REPOSITORY = ROOT.parent
CASES = (
    ("unconfirmed", "base"), ("declined", "base"), ("followed", "base"),
    ("supported", "base"), ("wrong-claim", "wrong-claim"), ("sensitive", "sensitive"),
    ("missing-authorization", "base"), ("refused-authorization", "base"),
    ("restricted-data", "restricted-data"), ("application-data", "application-data"),
    ("capacity-mismatch", "capacity-mismatch"), ("scope-mismatch", "base"),
    ("budget-mismatch", "base"), ("timeout", "timeout"), ("execution-error", "execution-error"),
)
RECOVERABLE = ("application-data", "capacity-mismatch", "scope-mismatch", "budget-mismatch")


def checks(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Compare observable statuses, retaining every layer and named check."""
    return [{"level": row["level"], "verdict": row["verdict"],
             "checks": [{"name": check["name"], "status": check["status"]} for check in row["checks"]]}
            for row in report["reports"]]


def run_branch(directory: Path, name: str, variant: str, contents: dict[str, bytes]) -> dict[str, Any]:
    material = material_for(variant, contents)
    # Deliberately incomplete author material: the missing contract is supplied
    # only by the explicit author completion, never inferred by a consumer.
    repro = material.fields.pop("repro")
    scenario = ExchangeScenario(
        material=material, author_completion={"repro": repro},
        confirmation=AuthorConfirmation(by=AUTHOR, confirmed=name != "unconfirmed"),
        owner=OWNER, interest=Query(domain="ml", keywords=["synthetic"]),
        decision="decline" if name == "declined" else "follow",
    )
    directory.mkdir(parents=True)
    workflow_path = directory / "workflow"
    write_json(directory / "scenario.json", scenario.model_dump(mode="json"))
    initial = run_exchange(workflow_path, scenario)
    write_json(directory / "initial.json", initial)
    drafts = list(initial["drafts"].values())
    discoveries = [row for row in initial["steps"] if row["kind"] == "discovery"]
    require(bool(drafts[0]["gaps"]) and drafts[-1]["gaps"] == [], f"{name}: author gaps lost")
    require(discoveries[0]["recommendations"] == [], f"{name}: draft was discoverable")
    summary: dict[str, Any] = {
        "discoverable": len(discoveries[-1]["recommendations"]),
        "attention": len(initial["attention"]), "draft_gaps_visible": True,
        "unconfirmed_hidden": discoveries[0]["recommendations"] == [],
        "author_input_sha256": sha256(json.dumps(scenario.model_dump(mode="json"), sort_keys=True).encode()),
        "artifact_score": initial["artifact_reputation"][0]["score"] if initial["artifact_reputation"] else None,
    }
    steps: list[dict[str, Any]] = []
    adapter = TypeAdapter(ExchangeAction)

    def invoke(label: str, action: dict[str, Any]) -> dict[str, Any]:
        index = len(steps) + 1
        input_path = directory / f"{index:02d}-{label}.input.json"
        response_path = directory / f"{index:02d}-{label}.response.json"
        write_json(input_path, action)
        response = run_exchange_action(workflow_path, adapter.validate_python(action))
        write_json(response_path, response)
        steps.append({"label": label, "operation": "aap.exchange_actions.run_exchange_action",
                      "input": action, "result": response["result"],
                      "response_file": response_path.name,
                      "observation": {"public_reports": len(response["record"]["public_verification"]),
                                      "feedback": len(response["record"]["feedback"]),
                                      "artifact_reputation": response["record"]["artifact_reputation"],
                                      "reviewer_reputation": response["record"]["reviewer_reputation"]}})
        return response

    owner = OWNER.model_dump(mode="json")
    if name in ("unconfirmed", "declined", "followed"):
        public = invoke("public-view", {"action": "view"})["record"]
        require(not public["public_verification"] and not public["feedback"], f"{name}: unsolicited evidence")
        require(not list(workflow_path.glob("private/*/runs/*")), f"{name}: unsolicited task execution")
        summary["execution_requested"] = False
        return {"summary": summary, "initial": initial, "steps": steps, "final_public": public}

    aid = initial["registry"]["artifacts"][0]["aid"]
    limits: dict[str, Any] = {"timeout_s": 0.2 if name == "timeout" else 2, "max_runs": 1,
              "capacity": {"cpu_ram_gb": 0.005 if name == "capacity-mismatch" else 0.25, "disk_gb": 0.05}}

    def plan_and_permission(label: str, selected_limits: dict[str, Any]) -> dict[str, Any]:
        plan = invoke(label, {"action": "verification-plan", "owner": owner, "artifact_aid": aid,
                              "limits": selected_limits, "request_id": sha256(f"T08:{name}:{label}".encode())[:32]})["result"]
        summary.setdefault("reviewed_plans", {})[label] = deepcopy({"scope": plan["scope"], "plan_id": plan["plan_id"]})
        return deepcopy({**plan["scope"], "plan_id": plan["plan_id"], "by": owner, "approved": True})

    authorization = plan_and_permission("initial-plan", limits)
    if name == "refused-authorization":
        authorization["approved"] = False
    elif name == "scope-mismatch":
        authorization["claim_ids"] = ["c1", "c2"]
    elif name == "budget-mismatch":
        authorization["limits"]["timeout_s"] = 20
    summary["execution_authorization"] = None if name == "missing-authorization" else deepcopy(authorization)
    report = invoke("initial-verification", {
        "action": "verify", "owner": owner, "artifact_aid": aid,
        "authorization": None if name == "missing-authorization" else authorization,
    })["result"]
    public_before = invoke("before-permission", {"action": "view"})["record"]
    other = invoke("other-owner-view", {"action": "view", "owner": OTHER.model_dump(mode="json")})["record"]
    require(report["report_id"] not in json.dumps(public_before) and not other["private_verification"],
            f"{name}: private report leaked")
    require(not public_before["public_verification"] and not public_before["feedback"], f"{name}: premature disclosure")
    refused = invoke("missing-publication-permission", {"action": "publish-report", "owner": owner,
                                                        "report_id": report["report_id"]})["result"]
    require(refused["status"] == "withheld", f"{name}: missing disclosure permission accepted")
    summary.update(artifact_aid=aid, status=report["status"], verdict=report["verdict"],
                   initial_started=report["execution"]["started"], metrics=report["execution"].get("reproduced", {}),
                   deltas=report["execution"].get("deltas", {}), checks=checks(report),
                   private_before_permission=True, execution_requested=True)
    expected_status = {"supported": "supported", "sensitive": "supported", "wrong-claim": "contradicted",
                       "timeout": "incomplete", "execution-error": "execution-error"}.get(name, "not-executed")
    require(report["status"] == expected_status, f"{name}: unexpected report status {report['status']}")
    require(report["execution"]["started"] is (expected_status != "not-executed"), f"{name}: unexpected process state")
    if name != "sensitive":
        publication_plan = invoke("publication-plan", {"action": "publication-plan", "owner": owner,
                                                        "report_id": report["report_id"]})["result"]
        published = invoke("separate-publication-permission", {
            "action": "publish-report", "owner": owner, "report_id": report["report_id"],
            "authorization": {**publication_plan["scope"], "by": owner, "approved": True},
        })
        require(published["result"]["status"] == "published" and not published["record"]["feedback"],
                f"{name}: publication failed or fabricated attestation")
        publication = published["result"]["publication"]
        signed = invoke("separate-human-attestation", {
            "action": "attest-report", "owner": owner,
            "decision": {"publication_id": publication["publication_id"], "by": owner, "approved": True,
                         "follower": f"aap-agent:controlled-{name}#00000001",
                         "outcome": "contradicted" if name == "wrong-claim" else "confirmed"},
        })
        summary["initial_attestation"] = signed["result"]["status"]
        eligible = name in ("supported", "wrong-claim")
        require(signed["result"]["status"] == ("recorded" if eligible else "blocked"),
                f"{name}: unfinished evidence was treated as an attestable result")
    if name in RECOVERABLE:
        if name == "application-data":
            granted = invoke("separate-data-grant", {
                "action": "data-grant", "owner": owner, "artifact_aid": aid, "dataset_id": "d1",
                "by": AUTHOR.model_dump(mode="json"), "approved": True,
                "scope": "synthetic declared data access; not single-use owner permission", "days": 14,
            })["result"]
            require(granted["status"] == "granted", "explicit synthetic grant failed")
        no_permission = invoke("recovery-without-owner-permission", {
            "action": "verify", "owner": owner, "artifact_aid": aid,
        })["result"]
        require(no_permission["execution"]["started"] is False, f"{name}: recovery bypassed owner permission")
        restored_limits = deepcopy(limits)
        restored_limits["capacity"]["cpu_ram_gb"] = 0.25
        new_authorization = plan_and_permission("renewed-owner-plan", restored_limits)
        restored = invoke("restored-execution", {"action": "verify", "owner": owner, "artifact_aid": aid,
                                                "authorization": new_authorization})["result"]
        require(restored["author_contract"] == report["author_contract"], f"{name}: changed author scheme")
        require(restored["status"] == "supported" and restored["execution"]["reproduced"] == {"synthetic-four/accuracy": 0.75},
                f"{name}: recovery failed to compute")
        after = invoke("restored-report-still-private", {"action": "view"})["record"]
        require(restored["report_id"] not in json.dumps(after), f"{name}: permission expanded to a new report")
        summary.update(restored_metrics=restored["execution"]["reproduced"], same_author_contract=True,
                       restored_checks=checks(restored), restored_report_still_private=True)
    if name in ("supported", "wrong-claim"):
        again_authorization = plan_and_permission("after-reputation-plan", limits)
        again = invoke("same-scheme-after-reputation", {"action": "verify", "owner": owner,
                                                       "artifact_aid": aid, "authorization": again_authorization})["result"]
        same = (checks(again) == checks(report) and again["verdict"] == report["verdict"]
                and again["execution"]["deltas"] == report["execution"]["deltas"])
        require(same, f"{name}: reputation changed deterministic routing")
        summary["routing_unchanged_after_reputation"] = same
    final = invoke("final-public-view", {"action": "view"})["record"]
    summary["artifact_score"] = final["artifact_reputation"][0]["score"]
    expected_score = {"supported": 0.5556, "wrong-claim": 0.4444}.get(name, 0.5)
    require(summary["artifact_score"] == expected_score, f"{name}: unintended reliability change")
    if name == "sensitive":
        require(final["public_verification"] == [], "selecting other reports published a private report")
    return {"summary": summary, "initial": initial, "steps": steps, "final_public": final}


def render_report(archive: dict[str, Any]) -> str:
    first = next(iter(archive["runs"].values()))["branches"]
    rows = ["# 完整受控交流案例：重跑与证据索引", "",
            "状态：已执行的受控研究案例；完整档案为主人本地证据，公开面只含单独获准的报告。", "",
            "一次调用在独立工作区执行两轮相同作者输入、声明方案和资源决定。", "",
            "| 分支 | 初始状态 | 启动 | 实际指标 | 签认结果 | 最终成果信誉 |", "|---|---|---|---|---|---|"]
    for name, branch in first.items():
        row = branch["summary"]
        rows.append(f"| {name} | {row.get('status', 'not-requested')} | {row.get('initial_started', False)} | "
                    f"{json.dumps(row.get('metrics', {}))} | {row.get('initial_attestation', 'not-requested')} | {row['artifact_score']} |")
    rows.extend(["", "## A1–A7 证据", "", "位置为相邻 JSON 归档内的 JSON Pointer。完整响应和运行字节也可由 retained_files 恢复。", ""])
    for key, row in archive["acceptance"].items():
        rows.extend([f"- {key}: {'通过' if row['passed'] else '未通过'}。{row['description']} 证据：" + "; ".join(f"`{path}`" for path in row["evidence"])])
    rows.extend(["", "## 真实与受控边界", ""])
    rows.extend(f"- {key}: {value}" for key, value in archive["step_classification"].items())
    rows.extend(["", "## 重跑和版本", "", "实际调用（argv）：", "", "```json", json.dumps(archive["command"], ensure_ascii=False), "```", "",
                 "源码和规范字节在 retained_files 的 source-snapshot/ 下；Python/依赖、系统和 CPU 记录在 environment；准确摘要在 snapshot。",
                 "两轮语义摘要逐分支相等。时间、耗时、随机报告/许可 ID 和本地路径另列于 replay.nonsemantic_observations，完整原值未删除。",
                 "规范 v1.7、原型 v0.7.0 保持；仅新增研究案例驱动，无公共模型、AID 或路由语义变更。全量测试结果另见 controlled-study-validation-vN.json。",
                 "论文 v7 是 T09 审阅稿；本案例的摘要/实验定稿与旧证据合并由 T10 完成。", "",
                 "本案例不证明真实用户收益、生产安全沙箱、真实身份、开放网络自主 Agent、外部论文复现或科学真实性。", ""])
    return "\n".join(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path, help="new -vN.json archive; readable .md is generated beside it")
    parser.add_argument("--materials", type=Path, default=ROOT / "materials/frozen-classifier-v1")
    args = parser.parse_args()
    workspace, output = args.workspace.resolve(), args.output.resolve()
    if output.exists() or output.with_suffix(".md").exists():
        parser.error("output already exists; choose a new version")
    if not re.search(r"-v[0-9]+\.json$", output.name):
        parser.error("--output must end in -vN.json")
    if workspace.exists() and (not workspace.is_dir() or any(workspace.iterdir())):
        parser.error("--workspace must be new or empty")
    if output == workspace or workspace in output.parents:
        parser.error("--output must be outside --workspace")
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "tmp").mkdir()
    # Also retain the actual task subprocess temporary data within the case root.
    os.environ["TMPDIR"] = str(workspace / "tmp")
    contents = {name: (args.materials / name).read_bytes() for name in MATERIAL_FILES}
    runs: dict[str, Any] = {}
    for number in (1, 2):
        round_name = f"run-{number:02d}"
        runs[round_name] = {"branches": {name: run_branch(workspace / round_name / name, name, variant, contents)
                                            for name, variant in CASES}}
    semantic = {name: {branch: value["summary"] for branch, value in run["branches"].items()}
                for name, run in runs.items()}
    require(semantic["run-01"] == semantic["run-02"], "repeated semantic observations differ")
    source_paths = sorted((ROOT / "src/aap").rglob("*.py")) + sorted((ROOT / "tests").glob("*.py")) + [
        Path(__file__).resolve(), ROOT / "scripts/run_verification_demo.py", ROOT / "pyproject.toml",
        REPOSITORY / "spec/AAP-Spec-v1.7.md", REPOSITORY / "GLOSSARY.md",
        ROOT / "materials/frozen-classifier-v1/README.md",
        *(ROOT / "materials/frozen-classifier-v1" / name for name in MATERIAL_FILES),
    ]
    for path in source_paths:
        target = workspace / "source-snapshot" / path.relative_to(REPOSITORY)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(path.read_bytes())
    for name, content in contents.items():
        target = workspace / "author-input" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    observations = {name: {branch: [{"label": step["label"],
                                    "report_id": step["result"].get("report_id"),
                                    "created_at": step["result"].get("created_at"),
                                    "execution": {key: step["result"].get("execution", {}).get(key)
                                                  for key in ("started_at", "finished_at", "duration_s", "workdir")}}
                                   for step in value["steps"] if step["result"].get("schema") == "aap-private-verification/1"]
                           for branch, value in run["branches"].items()} for name, run in runs.items()}
    first = semantic["run-01"]
    def pointers(*branches: str) -> list[str]:
        return [f"/runs/run-01/branches/{branch}" for branch in branches]
    acceptance = {
        "A1": {"passed": all(row["draft_gaps_visible"] and row["unconfirmed_hidden"] for row in first.values())
               and first["unconfirmed"]["discoverable"] == 0 and first["supported"]["discoverable"] == 1,
               "description": "作者缺口、补充、确认和正式发现。", "evidence": pointers("unconfirmed", "supported")},
        "A2": {"passed": first["declined"]["attention"] == 0 and first["followed"]["attention"] == 1
               and all(first[key]["execution_requested"] is False for key in ("declined", "followed")),
               "description": "显式兴趣、拒绝/关注不执行。", "evidence": pointers("declined", "followed")},
        "A3": {"passed": first["supported"]["metrics"] == {"synthetic-four/accuracy": 0.75}
               and first["wrong-claim"]["status"] == "contradicted"
               and first["sensitive"]["metrics"] == {"synthetic-four-sensitive/accuracy": 1.0},
               "description": "真实 CPU 计算、独立作者变体和数值矛盾。", "evidence": pointers("supported", "sensitive", "wrong-claim")},
        "A4": {"passed": all(first[key]["initial_started"] is False for key in (
               "missing-authorization", "refused-authorization", "restricted-data", "application-data", "capacity-mismatch", "scope-mismatch", "budget-mismatch"))
               and all(first[key]["same_author_contract"] for key in RECOVERABLE),
               "description": "授权、访问、容量、范围和预算前置；明确再授权后按原方案恢复。",
               "evidence": pointers("missing-authorization", "restricted-data", *RECOVERABLE)},
        "A5": {"passed": all(row["private_before_permission"] for row in first.values() if row["execution_requested"])
               and all(first[key]["restored_report_still_private"] for key in RECOVERABLE),
               "description": "先私有、具体报告另行许可，许可不扩展到新报告。", "evidence": pointers("supported", "sensitive", *RECOVERABLE)},
        "A6": {"passed": first["supported"]["artifact_score"] == 0.5556 and first["wrong-claim"]["artifact_score"] == 0.4444
               and all(row["artifact_score"] in (None, 0.5) for key, row in first.items() if key not in ("supported", "wrong-claim"))
               and all(first[key]["routing_unchanged_after_reputation"] for key in ("supported", "wrong-claim")),
               "description": "正负签认、真实受阻/未完成不得签认、成果信誉不进路由。",
               "evidence": pointers("supported", "wrong-claim", "application-data", "timeout")},
        "A7": {"passed": semantic["run-01"] == semantic["run-02"],
               "description": "同一作者输入、方案、授权资源和环境两轮语义一致。", "evidence": ["/replay", "/runs/run-01", "/runs/run-02"]},
    }
    require(all(row["passed"] for row in acceptance.values()), "case acceptance failed")
    retained = file_bundle(workspace)
    archive = {
        "schema": "aap-controlled-study/1", "issue": "https://gitee.com/rivercrab3/aap/issues/IKVQWX",
        "recorded_at": datetime.now(timezone.utc).isoformat(), "visibility": "owner-local complete research archive",
        "entrypoint": "run_exchange / run_exchange_action: the same public business workflow as aap exchange",
        "command": [sys.executable, *sys.argv], "cwd": str(Path.cwd()),
        "snapshot": {"git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPOSITORY, text=True).strip(),
                     "working_tree_status": subprocess.check_output(["git", "status", "--short"], cwd=REPOSITORY, text=True),
                     "spec": "v1.7", "prototype": version("aap"),
                     "source_sha256": {path.relative_to(REPOSITORY).as_posix(): sha256(path.read_bytes()) for path in source_paths},
                     "version_impact": "research driver only; no public artifact schema, AID or routing change"},
        "environment": {"python": sys.version, "executable": sys.executable, "platform": platform.platform(),
                        "cpu_count": os.cpu_count(), "cpu_info": Path("/proc/cpuinfo").read_text() if Path("/proc/cpuinfo").is_file() else platform.processor(),
                        "dependencies": sorted(f"{dist.metadata['Name']}=={dist.version}" for dist in distributions()),
                        "task_environment": "exact scrubbed variables and commands in each retained execution report"},
        "author_materials": {name: {"sha256": sha256(content), "size_bytes": len(content)} for name, content in contents.items()},
        "step_classification": {
            "作者转换、确认、关注、授权、公开和签认": "显式脚本角色输入；非真实用户或自主网络 Agent。",
            "注册、发现、计划、检查、公开门槛及账本": "实际调用既有公开业务接口，严格类型化输入；不建立替代验证器。",
            "冻结分类器": "普通 CPU 逐样本真实推理与指标计算；合成数据、冻结权重，无训练或外部论文复现。",
            "受限数据与容量": "作者明确声明的情景化权限和自报 RAM/disk，不是实测缺内存或 GPU 任务。",
            "运行异常": "明确人为超时/非零退出脚本；已启动与未执行分开。",
            "未实现": "生产身份/权限、安全沙箱、跨平台适配、开放网络自主角色及真实用户收益。",
        },
        "runs": runs, "acceptance": acceptance,
        "replay": {"matched": True, "compared": semantic,
                   "comparison_scope": "all branch summaries: AID, metrics/deltas, every check status and layer verdict, visibility, decisions, recovery, scores and routing",
                   "nonsemantic_fields": ["timestamps", "duration_s", "report/permission IDs", "local paths", "data-grant expiry"],
                   "nonsemantic_observations": observations,
                   "preservation": "full input, output, report, authorization, publication and attestation bytes retained without normalization"},
        "retained_files": {"root": str(workspace), "path_semantics": "relative paths; decode base64 and verify size and SHA-256", "files": retained},
        "limitations": ["No real-user benefit, scientific truth, production sandbox or authenticated identity evidence.",
                        "Only scripted decisions in a single-writer local scenario; legacy REST permissions are unchanged.",
                        "Wall time is enforced; RAM/disk capacity is a declared precondition, not measured or isolated."],
    }
    write_json(output, archive)
    with output.with_suffix(".md").open("x", encoding="utf-8") as report_file:
        report_file.write(render_report(archive))
    print(json.dumps({"output": str(output), "report": str(output.with_suffix(".md")),
                      "rounds": len(runs), "branches_per_round": len(CASES),
                      "replay_matched": True, "retained_files": len(retained)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
