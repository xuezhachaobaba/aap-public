"""Human-study tooling: materials generator + analyzer smoke tests."""

import csv
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _run(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(REPO / "scripts" / script), *args],
                          capture_output=True, text=True, cwd=REPO)


def test_materials_generation(tmp_path):
    out = tmp_path / "materials"
    r = _run("gen_human_study_materials.py", "--out", str(out))
    assert r.returncode == 0, r.stderr

    a_files = sorted((out / "set1" / "A").glob("*.txt"))
    assert [f.stem for f in a_files] == ["S1-01", "S1-02", "S1-03", "S1-04"]
    assert len(list((out / "set2" / "B").glob("*.txt"))) == 4

    with open(out / "answer_key.csv", encoding="utf-8") as f:
        key = list(csv.DictReader(f))
    machine = [k for k in key if k["category"] == "machine"]
    human = [k for k in key if k["category"] == "human"]
    assert len(key) == 14 and len(machine) == 8 and len(human) == 6

    # planted machine issues actually flagged by the real pipeline in B
    s102 = (out / "set1" / "B" / "S1-02-precheck.txt").read_text(encoding="utf-8")
    assert "SOTA falsified" in s102
    s103 = (out / "set1" / "B" / "S1-03-precheck.txt").read_text(encoding="utf-8")
    assert "reported=86.0 reproduced=83.2" in s103 and "reject" in s103
    s104 = (out / "set1" / "B" / "S1-04-precheck.txt").read_text(encoding="utf-8")
    assert "without confidence interval" in s104
    s202 = (out / "set2" / "B" / "S2-02-precheck.txt").read_text(encoding="utf-8")
    assert "limitations-declared" in s102 and "limitations-declared" in s202
    # clean submission routes to human triage, no fail
    s101 = (out / "set1" / "B" / "S1-01-precheck.txt").read_text(encoding="utf-8")
    assert "needs-human" in s101 and "✗" not in s101 \
        and "limitations-declared" not in s101
    # condition A carries the same contradictions textually
    a102 = (out / "set1" / "A" / "S1-02.txt").read_text(encoding="utf-8")
    assert "86.2" in a102          # related-work contradicts the SOTA claim
    a103 = (out / "set1" / "A" / "S1-03.txt").read_text(encoding="utf-8")
    assert "83.2" in a103          # repro sample output contradicts abstract


def test_analyzer_on_fake_records(tmp_path):
    # two participants × 2 conditions × 4 items, hand-checkable numbers
    rows = [["被试号", "条件", "篇目ID", "开始", "结束", "耗时(分)", "判定", "检出问题ID", "误报数"],
            ["P01", "A", "S1-01", "09:00", "09:10", 10, "接受", "", 0],
            ["P01", "A", "S1-02", "09:11", "09:21", 10, "接受", "Q1", 0],
            ["P01", "A", "S1-03", "09:22", "09:32", 10, "接受", "Q4", 0],
            ["P01", "A", "S1-04", "09:33", "09:43", 10, "小修", "Q6", 0],
            ["P01", "B", "S2-01", "10:00", "10:05", 5, "接受", "", 0],
            ["P01", "B", "S2-02", "10:06", "10:11", 5, "小修", "Q8,Q9", 0],
            ["P01", "B", "S2-03", "10:12", "10:17", 5, "拒稿", "Q11", 0],
            ["P01", "B", "S2-04", "10:18", "10:23", 5, "小修", "Q13", 0],
            ["P02", "B", "S1-01", "09:00", "09:06", 6, "接受", "", 0],
            ["P02", "B", "S1-02", "09:07", "09:13", 6, "小修", "Q1,Q2", 0],
            ["P02", "B", "S1-03", "09:14", "09:20", 6, "拒稿", "Q4", 0],
            ["P02", "B", "S1-04", "09:21", "09:27", 6, "小修", "Q6", 0],
            ["P02", "A", "S2-01", "10:00", "10:12", 12, "接受", "", 0],
            ["P02", "A", "S2-02", "10:13", "10:25", 12, "接受", "", 0],
            ["P02", "A", "S2-03", "10:26", "10:38", 12, "接受", "Q11", 0],
            ["P02", "A", "S2-04", "10:39", "10:51", 12, "接受", "", 0]]
    rec = tmp_path / "records.csv"
    with open(rec, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)

    gen = _run("gen_human_study_materials.py", "--out", str(tmp_path / "materials"))
    assert gen.returncode == 0, gen.stderr
    r = _run("analyze_human_study.py", str(rec),
             "--key", str(tmp_path / "materials" / "answer_key.csv"),
             "--out", str(tmp_path / "analysis"))
    assert r.returncode == 0, r.stderr
    out = r.stdout
    # hand-checked: P01 A mean=10, B mean=5; P02 A=12, B=6 → A=11.0, B=5.5
    assert "11.0" in out and "5.5" in out
    # detection: P01 A 3/4, B 4/4; P02 A 1/4, B 4/4 → A=0.5, B=1.0
    assert "0.5" in out and "1.0" in out
