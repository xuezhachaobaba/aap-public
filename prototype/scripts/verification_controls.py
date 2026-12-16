"""T06 continuation evidence through the existing ``aap exchange`` CLI.

Roles, access decisions and CPU capacity are explicit scripted scenarios. This
helper does not measure memory or provide identity or hardware isolation.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any, Callable


Invoke = Callable[[dict[str, Any], Path, str], dict[str, Any]]


def exercise_resource_controls(
    runs: dict[str, Any], invoke: Invoke, workspace: Path,
) -> dict[str, Any]:
    """Resume the original demo workspaces, retaining every action and response.

    ``invoke`` archives the input and CLI streams, then returns the continuation
    envelope ``{result, record}``. No subprocess or private workflow method is
    used here. Initial ``runs`` snapshots remain available to later demo stages.
    """
    def require(condition: bool, explanation: str) -> None:
        if not condition:
            raise RuntimeError(f"T06 controls: {explanation}")

    def branch_state(branch: str) -> dict[str, Any]:
        run = runs[branch]
        reports = run["owner_record"]["private_verification"]
        require(len(reports) == 1, f"{branch}: expected one initial private report")
        initial = deepcopy(reports[0])
        require(initial["artifact_aid"] == run["summary"]["artifact_aid"],
                f"{branch}: initial report and summary disagree")
        return {
            "branch": branch, "workspace": str(workspace / "runs" / branch),
            "initial_report": initial, "steps": [],
            "owner": deepcopy(run["scenario"]["owner"]),
            "initial_reputation": deepcopy(run["owner_record"]["artifact_reputation"]),
            "initial_reviewer_reputation": deepcopy(run["owner_record"].get("reviewer_reputation", {})),
        }

    def step(state: dict[str, Any], name: str, action: dict[str, Any]) -> dict[str, Any]:
        inputs = {"owner": deepcopy(state["owner"]), **deepcopy(action)}
        response = invoke(deepcopy(inputs), Path(state["workspace"]), name)
        state["steps"].append({"name": name, "input": inputs, "response": deepcopy(response)})
        record = response["record"]
        require(record["artifact_reputation"] == state["initial_reputation"],
                f"{name}: unsigned or incomplete evidence changed artifact reputation")
        require(record.get("reviewer_reputation", {}) == state["initial_reviewer_reputation"],
                f"{name}: private verification changed reviewer reputation")
        require(record["registry"]["reviews"] == [], f"{name}: private evidence entered shared reviews")
        result = response["result"]
        if result.get("schema") == "aap-private-verification/1":
            require(result in record["private_verification"], f"{name}: report not visible to its owner")
            require(result["visibility"] == "private", f"{name}: report unexpectedly disclosed")
            require(result["artifact_aid"] == state["initial_report"]["artifact_aid"]
                    and result["author_contract"] == state["initial_report"]["author_contract"],
                    f"{name}: recovery changed the author's AID or contract")
        return result

    def verify(state: dict[str, Any], name: str,
               authorization: dict[str, Any] | None) -> dict[str, Any]:
        return step(state, name, {
            "action": "verify", "artifact_aid": state["initial_report"]["artifact_aid"],
            "authorization": authorization,
        })

    def blocked(report: dict[str, Any], *, reason: str) -> None:
        require(report["status"] == "not-executed" and report["verdict"] == "needs-human"
                and report["verified"] is False, "blocked request changed conservative semantics")
        require(report["execution"]["ran"] is False and report["execution"]["started"] is False,
                "blocked request started execution")
        require(reason in report["reason"], f"blocked report lost its specific reason: {reason}")

    def completed(state: dict[str, Any], report: dict[str, Any]) -> None:
        execution = report["execution"]
        require(report["status"] == "supported" and report["verified"] is True
                and report["verdict"] == "needs-human", "restored run did not retain L4 human exit")
        require(execution["ran"] is True and execution["started"] is True
                and execution["returncode"] == 0 and execution["timed_out"] is False,
                "restored run did not execute successfully")
        require(execution["reproduced"] == {"synthetic-four/accuracy": 0.75},
                "restored run did not calculate the expected synthetic accuracy")
        require(execution["deltas"]["synthetic-four/accuracy"] == {
            "reported": 0.75, "reproduced": 0.75, "rel_delta": 0.0},
            "restored metric does not support the author's declaration")
        require(report["author_contract"] == state["initial_report"]["author_contract"],
                "restored run changed the author contract")

    def new_authorization(state: dict[str, Any], name: str) -> dict[str, Any]:
        resources = state["initial_report"]["author_contract"]["repro"]["resources"] or {}
        require(not resources.get("gpus") and not resources.get("vram_gb"),
                "this scenario requires the original CPU-only author contract")
        plan = step(state, f"{name}-plan", {
            "action": "verification-plan", "artifact_aid": state["initial_report"]["artifact_aid"],
            "limits": {"timeout_s": 2, "max_runs": 1, "capacity": {
                "cpu_ram_gb": max(0.25, resources.get("cpu_ram_gb") or 0),
                "disk_gb": max(0.05, resources.get("disk_gb") or 0),
            }},
        })
        require(plan["preconditions"]["resource_shortfalls"] == [],
                f"{name}: newly proposed capacity is insufficient")
        require(all(item["resolvable"] for item in plan["preconditions"]["data_access"].values()),
                f"{name}: data access is still unresolved")
        # This is a distinct explicit scripted owner decision over the returned
        # plan. The previous authorization is never silently enlarged.
        return {**deepcopy(plan["scope"]), "plan_id": plan["plan_id"],
                "by": deepcopy(state["owner"]), "approved": True}

    application = branch_state("application-data")
    blocked(application["initial_report"], reason="application-required")
    grant = step(application, "access-grant", {
        "action": "data-grant", "artifact_aid": application["initial_report"]["artifact_aid"],
        "dataset_id": "d1", "by": deepcopy(runs["application-data"]["scenario"]["material"]["provided_by"]),
        "approved": True, "scope": "synthetic d1 access for the declared reproduction", "days": 14,
    })
    require(grant["status"] == "granted", "explicit synthetic data access was not granted")
    missing = verify(application, "access-without-owner-authorization", None)
    blocked(missing, reason="authorization is missing")
    old_access_authorization = deepcopy(runs["application-data"]["scenario"]["verification"]["authorization"])
    reused = verify(application, "access-old-owner-authorization", old_access_authorization)
    blocked(reused, reason="consumed")
    access_authorization = new_authorization(application, "access-renewed-owner-authorization")
    access_resumed = verify(application, "access-restored-execution", access_authorization)
    completed(application, access_resumed)
    require(access_resumed["execution"]["data_access"]["d1"]["resolvable"] is True,
            "restored execution lost active data-access evidence")
    application.update(same_contract=True, grant_is_separate_from_owner_permission=True,
                       resumed_report=access_resumed, explicit_new_authorization=access_authorization)

    capacity = branch_state("capacity-mismatch")
    blocked(capacity["initial_report"], reason="capacity")
    enlarged = deepcopy(runs["capacity-mismatch"]["scenario"]["verification"]["authorization"])
    enlarged["limits"]["capacity"]["cpu_ram_gb"] = 0.25
    enlarged_attempt = verify(capacity, "capacity-silently-enlarged-authorization", enlarged)
    blocked(enlarged_attempt, reason="consumed")
    capacity_authorization = new_authorization(capacity, "capacity-renewed-owner-authorization")
    capacity_resumed = verify(capacity, "capacity-restored-execution", capacity_authorization)
    completed(capacity, capacity_resumed)
    capacity.update(same_contract=True, capacity_is_simulated=True,
                    resumed_report=capacity_resumed, explicit_new_authorization=capacity_authorization)

    scope = branch_state("supported")
    completed(scope, scope["initial_report"])
    scope_cases: dict[str, Any] = {}
    for excess in ("claim", "contract", "budget"):
        authorization = new_authorization(scope, f"scope-{excess}-original")
        invalid = deepcopy(authorization)
        if excess == "claim":
            invalid["claim_ids"].append("c2")
        elif excess == "contract":
            invalid["contract_sha256"] = "0" * 64
        else:
            invalid["limits"]["timeout_s"] = 20
        refused = verify(scope, f"scope-{excess}-refused", invalid)
        blocked(refused, reason="does not match")
        old_retry = verify(scope, f"scope-{excess}-old-plan-retry", authorization)
        blocked(old_retry, reason="consumed")
        renewed = new_authorization(scope, f"scope-{excess}-renewed")
        recovered = verify(scope, f"scope-{excess}-restored-execution", renewed)
        completed(scope, recovered)
        scope_cases[excess] = {"refused_report": refused, "old_plan_retry": old_retry,
                               "explicit_new_authorization": renewed, "resumed_report": recovered,
                               "same_contract": True}
    scope.update(same_contract=True, cases=scope_cases)

    return {
        "schema": "aap-verification-controls-demo/1",
        "simulation": {
            "identity_and_decisions": "explicit scripted roles and approvals; no identity authentication",
            "capacity": "CPU capacity declaration scenario; no measured shortage, GPU execution or memory/disk isolation",
            "data_grant": "synthetic dataset permission; scope text does not enforce single-use consumption",
            "execution": "restored runs execute the unchanged author CPU contract and calculate actual metrics",
        },
        "application_data": application, "capacity_mismatch": capacity, "scope_enforcement": scope,
    }
