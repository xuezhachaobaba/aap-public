"""Score blinded arbitrator answers against the deterministic protocol rules.

An "arbitration run" is a JSONL file with one ``{"case_id", "verdict",
"reason"}`` object per case from ``demos/llm-arbiter-cases.jsonl``.  Scoring
never feeds anything back to the arbiter: agreement is measured against the
expected verdicts derived from the rules.  A second run by the same or a
different model can be scored identically, giving run-to-run consistency.
"""

from __future__ import annotations

import json
from pathlib import Path

VALID_VERDICTS = {"reject", "minor-revision", "needs-human", "pass"}


def load_cases(path: str | Path) -> list[dict]:
    lines = Path(path).read_text().splitlines()
    return [json.loads(ln) for ln in lines if ln.strip().startswith("{")]


def score_answers(cases_path: str | Path, answers_path: str | Path) -> dict:
    cases = {c["case_id"]: c for c in load_cases(cases_path)}
    answers: dict[str, dict] = {}
    invalid = 0
    for line in Path(answers_path).read_text().splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            a = json.loads(line)
        except json.JSONDecodeError:
            invalid += 1
            continue
        cid, verdict = a.get("case_id"), a.get("verdict")
        if cid not in cases or verdict not in VALID_VERDICTS:
            invalid += 1
            continue
        answers[cid] = verdict

    per_family: dict[str, dict[str, int]] = {}
    agree = 0
    for cid, case in cases.items():
        got = answers.get(cid)
        fam = case["family"]
        slot = per_family.setdefault(fam, {"agree": 0, "total": 0})
        slot["total"] += 1
        if got == case["expected_verdict"]:
            agree += 1
            slot["agree"] += 1
    edge_cases = [c for c in cases.values() if c.get("difficulty") == "edge"]
    edge_agree = sum(1 for c in edge_cases if answers.get(c["case_id"]) == c["expected_verdict"])
    return {
        "cases": len(cases),
        "answered": len(answers),
        "invalid_or_missing": len(cases) - len(answers) + invalid,
        "agreement": round(agree / len(cases), 4) if cases else None,
        "per_family": {k: round(v["agree"] / v["total"], 4) for k, v in per_family.items()},
        "edge_agreement": round(edge_agree / len(edge_cases), 4) if edge_cases else None,
    }


def consistency(run_a: dict, run_b: dict) -> float:
    """Verdict-level agreement between two scored runs (same case set)."""
    a = {r["case_id"]: r["verdict"] for r in run_a}
    b = {r["case_id"]: r["verdict"] for r in run_b}
    shared = set(a) & set(b)
    if not shared:
        return 0.0
    return sum(a[k] == b[k] for k in shared) / len(shared)


__all__ = ["load_cases", "score_answers", "consistency"]
