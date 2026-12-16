"""T07 observations driven exclusively through the existing exchange CLI."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable


Invoke = Callable[[dict[str, Any], Path, str], dict[str, Any]]


def exercise_feedback_controls(runs: dict[str, Any], invoke: Invoke, workspace: Path) -> dict[str, Any]:
    results: dict[str, Any] = {}
    for branch, outcome, expected_score in (("supported", "confirmed", 0.5556),
                                             ("wrong-claim", "contradicted", 0.4444)):
        run = runs[branch]
        owner = run["scenario"]["owner"]
        directory = workspace / "runs" / branch
        report, = run["owner_record"]["private_verification"]
        report_id = report["report_id"]
        steps: list[dict[str, Any]] = []

        def step(label: str, action: dict[str, Any]) -> dict[str, Any]:
            response = invoke(action, directory, f"feedback-{branch}-{label}")
            steps.append({"label": label, "input": action, "response": response})
            return response

        before = step("private-view", {"action": "view"})["record"]
        if before["public_verification"] or before["feedback"]:
            raise RuntimeError(f"{branch}: report was public before permission")
        withheld = step("without-permission", {"action": "publish-report", "owner": owner, "report_id": report_id})
        if withheld["result"]["status"] != "withheld":
            raise RuntimeError(f"{branch}: missing disclosure permission was accepted")
        plan = step("review-publication", {"action": "publication-plan", "owner": owner,
                                            "report_id": report_id})["result"]
        permission = {**plan["scope"], "by": owner, "approved": True}
        public = step("publish", {"action": "publish-report", "owner": owner, "report_id": report_id,
                                   "authorization": permission})
        publication = public["result"]["publication"]
        if public["record"]["feedback"] or public["record"]["artifact_reputation"][0]["n_principals"]:
            raise RuntimeError(f"{branch}: publication fabricated an attestation")
        decision = {"publication_id": publication["publication_id"], "by": owner, "approved": False,
                    "follower": f"aap-agent:controlled-{branch}#00000001", "outcome": outcome}
        unsigned = step("without-attestation", {"action": "attest-report", "owner": owner, "decision": decision})
        if unsigned["record"]["feedback"]:
            raise RuntimeError(f"{branch}: refused human attestation changed reputation")
        decision = {**decision, "approved": True}
        signed = step("sign", {"action": "attest-report", "owner": owner, "decision": decision})
        score = signed["record"]["artifact_reputation"][0]
        if score["score"] != expected_score or score["n_principals"] != 1:
            raise RuntimeError(f"{branch}: unexpected principal-attested artifact score {score}")
        repeated = step("repeat-same-decision", {"action": "attest-report", "owner": owner, "decision": decision})
        if repeated["record"]["reviewer_reputation"] != signed["record"]["reviewer_reputation"]:
            raise RuntimeError(f"{branch}: repeating one human decision inflated activity reputation")
        # T07's unfinished record is a labeled controlled sample, not a T06 run.
        unfinished = step("controlled-unfinished", {"action": "record-incomplete", "owner": owner,
                                                   "artifact_aid": report["artifact_aid"],
                                                   "note": "脚本模拟的人为未完成样例；没有执行，不作为真实受阻结果。"})["result"]
        sample_plan = step("review-unfinished", {"action": "publication-plan", "owner": owner,
                                                 "report_id": unfinished["report_id"]})["result"]
        sample_publication = step("publish-unfinished", {
            "action": "publish-report", "owner": owner, "report_id": unfinished["report_id"],
            "authorization": {**sample_plan["scope"], "by": owner, "approved": True},
        })["result"]["publication"]
        sample_decision = {**decision, "publication_id": sample_publication["publication_id"]}
        sample = step("refuse-unfinished-attestation", {"action": "attest-report", "owner": owner,
                                                       "decision": sample_decision})
        if (sample["result"]["status"] != "blocked" or sample["record"]["artifact_reputation"][0] != score
                or sample_publication["content"]["evidence_kind"] != "controlled-unfinished-sample"):
            raise RuntimeError(f"{branch}: unfinished sample was mistaken for reliable execution")
        # Re-run the exact author contract with changed reputation through a new
        # explicit owner decision. Reputation must not affect L1–L3 routing.
        limits = run["scenario"]["verification"]["authorization"]["limits"]
        plan_again = step("review-rerun", {"action": "verification-plan", "owner": owner,
                                           "artifact_aid": report["artifact_aid"], "limits": limits})["result"]
        rerun = step("rerun-after-feedback", {
            "action": "verify", "owner": owner, "artifact_aid": report["artifact_aid"],
            "authorization": {**plan_again["scope"], "plan_id": plan_again["plan_id"], "by": owner, "approved": True},
        })["result"]
        old_checks = [(item["level"], item["verdict"], [(check["name"], check["status"]) for check in item["checks"]])
                      for item in report["reports"]]
        new_checks = [(item["level"], item["verdict"], [(check["name"], check["status"]) for check in item["checks"]])
                      for item in rerun["reports"]]
        if (old_checks != new_checks or rerun["verdict"] != report["verdict"]
                or rerun["execution"]["deltas"] != report["execution"]["deltas"]):
            raise RuntimeError(f"{branch}: changing artifact reputation changed deterministic routing")
        results[branch] = {
            "steps": steps, "summary": {"artifact_aid": report["artifact_aid"], "outcome": outcome,
                                         "artifact_reputation": score,
                                         "reviewer_reputation": signed["record"]["reviewer_reputation"],
                                         "unfinished_did_not_change_reputation": True,
                                         "same_evidence_routing_unchanged": True},
        }
    # A narrowly disclosed report is a separate choice. The other branches do
    # not gain permission, and private execution evidence cannot be signed.
    run = runs["supported-replay"]
    owner = run["scenario"]["owner"]
    directory = workspace / "runs/supported-replay"
    report, = run["owner_record"]["private_verification"]
    plan = invoke({"action": "publication-plan", "owner": owner, "report_id": report["report_id"],
                   "sections": ["checks"]}, directory, "feedback-selective-plan")["result"]
    public = invoke({"action": "publish-report", "owner": owner, "report_id": report["report_id"],
                     "authorization": {**plan["scope"], "by": owner, "approved": True}},
                    directory, "feedback-selective-publish")
    if "execution" in public["result"]["publication"]["content"] or public["record"]["feedback"]:
        raise RuntimeError("selective publication expanded beyond approved content")
    results["selective-publication"] = {"plan": plan, "response": public,
                                         "summary": {"only_checks_disclosed": True, "attestations": 0}}
    return results
