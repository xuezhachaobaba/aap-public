"""Score blinded arbitrator answers against the deterministic protocol rules.

An "arbitration run" is a JSONL file with one ``{"case_id", "verdict",
"reason"}`` object per case from ``demos/llm-arbiter-cases.jsonl``.  Scoring
never feeds anything back to the arbiter: agreement is measured against the
expected verdicts derived from the rules.  A second run by the same or a
different model can be scored identically, giving run-to-run consistency.

``LLMArbiter`` also provides an optional OpenAI-compatible remote mode
(``AAP_LLM_ARBITER_URL``) so the same protocol can be replayed against any
model endpoint; the committed results in ``demos/`` were produced by the
GLM-5.3 agent operating the harness in manual mode.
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


class LLMArbiter:
    """Optional remote arbitrator against an OpenAI-compatible endpoint.

    Kept out of the arbitration service itself: an LLM arbiter is *evidence*
    for R6 discussions, not a replacement for the deterministic router.
    """

    def __init__(self, base_url: str, model: str, api_key: str | None = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key

    def judge(self, case_prompt: str) -> dict:
        import urllib.request

        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "user", "content": case_prompt}],
            "temperature": 0,
        }).encode()
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=body,
            headers={"Content-Type": "application/json",
                     **({"Authorization": f"Bearer {self.api_key}"} if self.api_key else {})})
        with urllib.request.urlopen(req, timeout=120) as resp:
            content = json.load(resp)["choices"][0]["message"]["content"]
        return json.loads(content[content.index("{"): content.rindex("}") + 1])


__all__ = ["load_cases", "score_answers", "consistency", "LLMArbiter"]
