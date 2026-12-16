"""Corpus ingestion helpers and LLM-arbiter scoring."""

import json

from aap.corpus.pwc import _parse_value, infer_direction, slugify
from aap.trust.llm_arbiter import consistency, load_cases, score_answers


class TestPwcHelpers:
    def test_parse_value_variants(self):
        assert _parse_value(76.1) == 76.1
        assert _parse_value("97.8%") == 97.8
        assert _parse_value("1,234.5") == 1234.5
        assert _parse_value(None) is None
        assert _parse_value("—") is None
        assert _parse_value(True) is None

    def test_direction_inference(self):
        assert infer_direction("Top 1 Accuracy") is True
        assert infer_direction("Mean IoU") is True
        assert infer_direction("Character Error Rate (CER)") is False
        assert infer_direction("Perplexity") is False
        assert infer_direction("Runtime (s)") is False
        assert infer_direction("MAE") is False

    def test_slugify(self):
        assert slugify("RefCOCO+ val") == "refcoco-val"
        assert slugify("Top 1 Accuracy") == "top-1-accuracy"


class TestArbiterScoring:
    def test_scoring_and_consistency(self, tmp_path):
        cases = tmp_path / "cases.jsonl"
        cases.write_text("\n".join(json.dumps(c) for c in [
            {"case_id": "a", "family": "l2-mismatch", "difficulty": "edge",
             "evidence": {}, "expected_verdict": "reject"},
            {"case_id": "b", "family": "l3-sota", "difficulty": "normal",
             "evidence": {}, "expected_verdict": "pass"},
        ]))
        run1 = tmp_path / "run1.jsonl"
        run1.write_text("\n".join(json.dumps(a) for a in [
            {"case_id": "a", "verdict": "reject", "reason": "x"},
            {"case_id": "b", "verdict": "pass", "reason": "y"},
        ]))
        run2 = tmp_path / "run2.jsonl"
        run2.write_text("\n".join(json.dumps(a) for a in [
            {"case_id": "a", "verdict": "needs-human", "reason": "z"},   # deliberate drift
            {"case_id": "b", "verdict": "pass", "reason": "w"},
            {"case_id": "ghost", "verdict": "pass", "reason": "unknown id is invalid"},
        ]))
        r1 = score_answers(cases, run1)
        assert r1["agreement"] == 1.0 and r1["invalid_or_missing"] == 0
        r2 = score_answers(cases, run2)
        assert r2["agreement"] == 0.5 and r2["invalid_or_missing"] == 1
        assert consistency(load_cases(run1), load_cases(run2)) == 0.5
        assert consistency(load_cases(run1), load_cases(run1)) == 1.0

    def test_committed_results_are_self_consistent(self):
        """The committed blind-test artifacts must match the case set."""
        import pathlib
        demos = pathlib.Path(__file__).resolve().parents[1] / "demos"
        cases = demos / "agent-pilot/arbiter/llm-arbiter-cases.jsonl"
        results = demos / "agent-pilot/arbiter/llm-arbiter-results-v1.json"
        if not (cases.exists() and results.exists()):
            return
        res = json.loads(results.read_text())
        assert res["run1"]["cases"] == res["run2"]["cases"] == 30
        assert res["run_consistency"] == 1.0


class TestTemporalRecords:
    def test_records_ties_and_censoring(self):
        from aap.corpus.temporal import record_setters
        entries = [
            ("a", 70.0, True, "2018-01-01"),
            ("b", 75.0, True, "2019-01-01"),
            ("c", 75.0, True, "2019-06-01"),   # tie: must NOT become a record
            ("d", 80.0, True, "2020-01-01"),
            ("e", 78.0, True, "2021-01-01"),   # late but worse
        ]
        recs = record_setters(entries, "2025-01-01")
        assert [r.setter for r in recs] == ["a", "b", "d"]
        assert recs[0].beaten_on == "2019-01-01"
        assert recs[0].reign_months == 12.0
        assert recs[2].beaten_on is None               # censored at snapshot
        assert recs[2].reign_months == 60.0

    def test_lower_is_better_records(self):
        from aap.corpus.temporal import record_setters
        entries = [
            ("x", 30.0, False, "2020-01-01"),
            ("y", 25.0, False, "2020-06-01"),   # lower error beats
            ("z", 28.0, False, "2021-01-01"),   # worse
        ]
        recs = record_setters(entries, "2025-01-01")
        assert [r.setter for r in recs] == ["x", "y"]

    def test_undated_entries_are_ignored(self):
        from aap.corpus.temporal import record_setters
        recs = record_setters([("a", 1.0, True, "")], "2025-01-01")
        assert recs == []
