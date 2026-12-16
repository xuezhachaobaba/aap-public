"""Analyze the human study (人类实验操作手册.md §4): records.csv → 表5/表6.

Inputs
------
records.csv       表2 单篇评审记录（列：被试号,条件,篇目ID,开始,结束,耗时(分),判定,检出问题ID,误报数）
answer_key.csv    材料生成时输出的答案键（issue_id,item,category,content,where）
participants.csv  可选，表1（列：被试号,顺序[取值 "A→B" 或 "B→A"]），用于顺序效应检验

Outputs: 表5（每被试汇总）与表6（最终结果）打印并写至 analysis-output.md / .json。
统计口径按手册 §4：配对 t（不正态则 Wilcoxon）、Cohen's dz、检出率为机器可查问题召回、
顺序效应用两组差值比较。解读规则见手册 §3 末尾，本脚本只报数不下结论。

Usage:  python scripts/analyze_human_study.py records.csv \
            [--key materials/answer_key.csv] [--participants participants.csv]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from scipy import stats

REPO = Path(__file__).resolve().parents[1]


def load_records(path: Path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            r["耗时(分)"] = float(r["耗时(分)"])
            r["误报数"] = float(r["误报数"] or 0)
            r["detected"] = [q.strip() for q in (r.get("检出问题ID") or "").split(",") if q.strip()]
            rows.append(r)
    return rows


def load_key(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def paired(a: list[float], b: list[float]) -> dict:
    """A vs B paired comparison with fallbacks; returns stat dict for 表6."""
    t, tp = stats.ttest_rel(a, b)
    try:
        w, wp = stats.wilcoxon(a, b)
        if math.isnan(wp):
            wp = float("nan")
    except Exception:           # all differences zero / degenerate input
        w, wp = float("nan"), float("nan")
    diffs = [x - y for x, y in zip(a, b)]
    sd = stats.tstd(diffs) if len(diffs) > 1 else float("nan")
    dz = (sum(diffs) / len(diffs) / sd) if sd and not math.isnan(sd) and sd > 0 else float("nan")
    return {"mean_A": sum(a) / len(a), "mean_B": sum(b) / len(b),
            "mean_diff(A-B)": sum(diffs) / len(diffs),
            "paired_t": round(t, 3), "p_t": round(float(tp), 4),
            "wilcoxon_p": round(float(wp), 4) if not math.isnan(wp) else None,
            "cohens_dz": round(dz, 3) if not math.isnan(dz) else None, "n": len(a)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("records")
    ap.add_argument("--key", default=str(REPO / "materials" / "answer_key.csv"))
    ap.add_argument("--participants", default=None)
    ap.add_argument("--out", default="analysis-output")
    args = ap.parse_args()

    rows = load_records(Path(args.records))
    key = load_key(Path(args.key))
    machine_issues_by_item = defaultdict(list)
    for k in key:
        if k["category"] == "machine":
            machine_issues_by_item[k["item"]].append(k["issue_id"])

    # ---- 表5: per-participant summary -----------------------------------
    per = defaultdict(lambda: defaultdict(list))
    for r in rows:
        per[r["被试号"]][r["条件"]].append(r)

    table5 = []
    for pid in sorted(per):
        row = {"被试号": pid}
        for cond in ("A", "B"):
            rs = per[pid][cond]
            avail = sum(len(machine_issues_by_item[r["篇目ID"]]) for r in rs)
            got = sum(1 for r in rs for q in r["detected"]
                      if q in machine_issues_by_item[r["篇目ID"]])
            row[f"{cond}_均耗时(分)"] = round(sum(r["耗时(分)"] for r in rs) / len(rs), 2)
            row[f"{cond}_检出率"] = round(got / avail, 3) if avail else None
            row[f"{cond}_误报/篇"] = round(sum(r["误报数"] for r in rs) / len(rs), 2)
        row["差值(A−B)"] = round(row["A_均耗时(分)"] - row["B_均耗时(分)"], 2)
        table5.append(row)

    # ---- 表6: final results ----------------------------------------------
    def col(name):
        return [r[name] for r in table5 if r.get(name) is not None]

    time_stats = paired(col("A_均耗时(分)"), col("B_均耗时(分)"))
    det_stats = paired(col("A_检出率"), col("B_检出率"))
    fp_stats = {"mean_A": sum(col("A_误报/篇")) / len(col("A_误报/篇")),
                "mean_B": sum(col("B_误报/篇")) / len(col("B_误报/篇"))}

    # order effect (optional)
    order_note = "（未提供 participants.csv，跳过顺序效应检验）"
    if args.participants:
        with open(args.participants, encoding="utf-8") as f:
            order = {r["被试号"]: r["顺序"] for r in csv.DictReader(f)}
        g1 = [r["差值(A−B)"] for r in table5 if order.get(r["被试号"]) == "A→B"]
        g2 = [r["差值(A−B)"] for r in table5 if order.get(r["被试号"]) == "B→A"]
        if len(g1) >= 2 and len(g2) >= 2:
            u, up = stats.mannwhitneyu(g1, g2)
            order_note = (f"A→B 组差值均值 {sum(g1)/len(g1):.2f} (n={len(g1)}) vs "
                          f"B→A 组 {sum(g2)/len(g2):.2f} (n={len(g2)}), "
                          f"Mann-Whitney p={float(up):.4f}")
        else:
            order_note = "顺序分组样本过少，无法检验"

    # ---- output -----------------------------------------------------------
    def md_table(headers, rows_):
        out = ["| " + " | ".join(headers) + " |",
               "|" + "---|" * len(headers)]
        for r in rows_:
            cells = [str(r.get(h, "")) if isinstance(r, dict) else str(v)
                     for h, v in zip(headers, (r if isinstance(r, list) else [r.get(h) for h in headers]))]
            out.append("| " + " | ".join(cells) + " |")
        return "\n".join(out)

    t5 = md_table(["被试号", "A_均耗时(分)", "B_均耗时(分)", "差值(A−B)",
                   "A_检出率", "B_检出率", "A_误报/篇", "B_误报/篇"], table5)
    t6 = md_table(
        ["指标", "条件 A", "条件 B", "统计量"],
        [["每篇平均耗时（分）", round(time_stats["mean_A"], 2), round(time_stats["mean_B"], 2),
          f"t={time_stats['paired_t']}, p={time_stats['p_t']}, "
          f"Wilcoxon p={time_stats['wilcoxon_p']}, dz={time_stats['cohens_dz']}, n={time_stats['n']}"],
         ["机器可查问题检出率", round(det_stats["mean_A"], 3), round(det_stats["mean_B"], 3),
          f"t={det_stats['paired_t']}, p={det_stats['p_t']}"],
         ["误报（条/篇）", round(fp_stats["mean_A"], 2), round(fp_stats["mean_B"], 2), "—"],
         ["顺序效应", "—", "—", order_note],
         ["机器不可查问题一致性", "需创新性评分输入（任务单），另见手册 §4", "", "ICC/Kendall's W 另算"]])

    print(t5, "\n")
    print(t6)
    Path(args.out + ".md").write_text(
        f"# 人类实验分析输出\n\n## 表5 每被试汇总\n\n{t5}\n\n## 表6 最终结果\n\n{t6}\n",
        encoding="utf-8")
    Path(args.out + ".json").write_text(json.dumps(
        {"table5": table5,
         "table6": {"time": time_stats, "detection": det_stats,
                    "false_positives": fp_stats, "order": order_note}},
        indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nwrote {args.out}.md / {args.out}.json")


if __name__ == "__main__":
    main()
