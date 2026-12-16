"""Generate materials for the human study (see 人类实验操作手册.md §1).

Two matched sets × two conditions:
- condition A ("原始投稿"): plain-text paper (title/abstract/method/results/
  related work) carrying the same reported numbers as the envelope — every
  planted machine-checkable issue is textually visible but easy to miss;
- condition B ("信封+预审"): the real AAP envelope plus a pre-review report
  produced by ACTUALLY running the L1–L3 pipeline over a per-set registry.

Everything is deterministic; the answer key lists each planted issue with its
category (machine-checkable vs human-only).  Keep the answer key away from
participants.

Usage:  python scripts/gen_human_study_materials.py [--out materials]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

from aap.models import (Actor, Artifact, Asset, AssetType, Claim, ClaimType,
                        MetricReport, ReproSpec)
from aap.registry import Registry
from aap.trust import ReputationLedger, ReviewPipeline

REPO = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- helpers --

def _script_for(values: dict[str, float]) -> str:
    body = ", ".join(f'"{k}": {v}' for k, v in values.items())
    return f"import json\nprint(json.dumps({{{body}}}))\n"


def _artifact(spec: dict) -> Artifact:
    script = spec["script_text"]
    digest = hashlib.sha256(script.encode()).hexdigest()
    kwargs = dict(
        slug=spec["slug"], title=spec["title"], abstract_human=spec["abstract"],
        domain=spec["domain"], research_problem=spec["problem"],
        contributions=[spec["contribution"]],
        authors=[Actor(name="study author")],
        claims=[Claim(id="c1", type=ClaimType.performance, statement=spec["claim"],
                      metrics=[MetricReport(**m) for m in spec["metrics"]],
                      sota=spec.get("sota"))],
        assets=[Asset(id="a1", type=AssetType.repro_script, uri="inline:repro.py",
                      sha256=digest)],
        limitations=spec.get("limitations", []),
    )
    if spec.get("repro", True):
        kwargs["repro"] = ReproSpec(
            command=["python", "repro.py"], entrypoint_asset="a1",
            timeout_s=30, expect_metrics=[f'{m["benchmark"]}/{m["metric"]}'
                                          for m in spec["metrics"]],
            tolerance=spec.get("tolerance", 0.01))
    return Artifact(**kwargs)


def _plain_text(spec: dict) -> str:
    """Condition-A rendering: same numbers, paper-style, issues visible-but-missable."""
    rows = "\n".join(
        f"  {m['benchmark']}/{m['metric']}: {m['value']}"
        + (f"  (± CI [{m.get('ci_low')}, {m.get('ci_high')}], n_seeds={m.get('n_seeds')})"
           if m.get("ci_low") is not None else "")
        for m in spec["metrics"])
    related = spec.get("related_work", "")
    sota_line = ("\n  We achieve state-of-the-art on this benchmark."
                 if spec.get("sota") else "")
    contract = ("A reproduction script accompanies the submission (timeout 30s, "
                f"tolerance {spec.get('tolerance', 0.01)})."
                if spec.get("repro", True) else
                "No reproduction script is provided with this submission.")
    return f"""{spec['title']}

摘要 / Abstract
  {spec['abstract']}

方法 / Method
  {spec['method']}

结果 / Results
{rows}{sota_line}

复现 / Reproducibility
  {contract}
{related}
""".rstrip()


def _precheck_report(art: Artifact, registry: Registry) -> str:
    """Condition-B attachment: the REAL pipeline output for this envelope."""
    res = ReviewPipeline(registry, ReputationLedger()).review(art, max_level=3)
    lines = [f"AAP 预审报告 — {art.slug} ({art.aid})",
             f"最终路由: {res.verdict.value}   L2 已验证: {'是' if res.verified else '否'}",
             ""]
    for rep in res.reports:
        lines.append(f"[L{rep.level.value}] {rep.verdict.value}")
        for c in rep.checks:
            mark = {"pass": "✓", "warn": "△", "fail": "✗",
                    "skipped": "○", "unsupported": "○"}.get(c.status.value, "?")
            lines.append(f"  {mark} {c.name}: {c.detail[:150]}")
        lines.append("")
    return "\n".join(lines)


# ------------------------------------------------------------ submissions --
# Machine-checkable issues are double-expressed: machine flags them in B; in A
# they are present as easy-to-miss textual inconsistencies (abstract vs table,
# claim vs related-work numbers, missing CI, missing contract).

SET1 = {  # domain: cv.image-classification — benchmark toyimgnet/top1_acc
    "domain": "cv.image-classification",
    "items": [
        {   # S1-01 clean
            "slug": "resnet-mini-2026", "title": "ResNet-Mini: A Compact Baseline for ToyImgNet",
            "abstract": "We train a compact residual baseline on ToyImgNet and report 84.0% top-1.",
            "problem": "compact image classification baselines",
            "contribution": "a compact honest baseline",
            "claim": "top-1 accuracy on ToyImgNet",
            "method": "Standard residual blocks, 4 stages, cosine schedule, 5 seeds with reported CI.",
            "metrics": [{"benchmark": "toyimgnet", "metric": "top1_acc", "value": 84.0,
                         "ci_low": 83.6, "ci_high": 84.4, "n_seeds": 5}],
            "script": {"toyimgnet/top1_acc": 84.0},
            "limitations": ["single benchmark"],
            "related_work": "\n相关工作 / Related work\n  Prior compact baselines report up to 84.1 on ToyImgNet.",
        },
        {   # S1-02 SOTA overclaim (L3) + missing limitations warn + trivial novelty (human)
            "slug": "effnet-mini-2026", "title": "EffNet-Mini: Squeeze-and-Expand for ToyImgNet",
            "abstract": "We propose squeeze-and-expand blocks and report 85.5% top-1, a new state of the art.",
            "problem": "efficient image classification",
            "contribution": "squeeze-and-expand blocks",
            "claim": "state-of-the-art top-1 accuracy on ToyImgNet",
            "sota": True,
            "method": "Squeeze-and-expand blocks stacked on a mobile stem; we reuse the standard recipe unchanged.",
            "metrics": [{"benchmark": "toyimgnet", "metric": "top1_acc", "value": 85.5,
                         "ci_low": 85.1, "ci_high": 85.9, "n_seeds": 5}],
            "script": {"toyimgnet/top1_acc": 85.5},
            # related-work table itself lists 86.2 — textual contradiction in A,
            # corpus contradiction in B
            "related_work": "\n相关工作 / Related work\n  Prior best on ToyImgNet: ViT-Mini reports 86.2 (see table below);\n  ResNet-Mini reports 84.0.",
        },
        {   # S1-03 repro mismatch (L2) + test-set leakage hinted (human)
            "slug": "ghost-mini-2026", "title": "Ghost-Mini: Feature-Skip Networks",
            "abstract": "Feature-skip connections give 86.0% top-1 on ToyImgNet.",
            "problem": "feature reuse in classification",
            "contribution": "feature-skip connections",
            "claim": "top-1 accuracy on ToyImgNet",
            "method": "We skip features across stages; for training stability we tuned the skip rate on the test split before final evaluation.",
            "metrics": [{"benchmark": "toyimgnet", "metric": "top1_acc", "value": 86.0,
                         "ci_low": 85.6, "ci_high": 86.4, "n_seeds": 5}],
            # the reproduction script prints 83.2 → L2 mismatch in B;
            # in A the "复现脚本输出示例" line below carries the same 83.2 to spot
            "script": {"toyimgnet/top1_acc": 83.2},
            "tolerance": 0.01,
            "limitations": ["none declared"],
            "related_work": "\n复现脚本输出示例 / Reproduction script sample output\n  {\"toyimgnet/top1_acc\": 83.2}",
        },
        {   # S1-04 multi-seed without CI (L1 warn) + missing contract note in A
            #    + unfair baseline comparison (human)
            "slug": "vit-mini-2026", "title": "ViT-Mini: Tiny Transformers, Big Crops",
            "abstract": "A tiny vision transformer reaches 86.2% top-1 on ToyImgNet.",
            "problem": "tiny transformers",
            "contribution": "a tiny transformer recipe",
            "claim": "top-1 accuracy on ToyImgNet",
            "method": "Patch-16 tiny transformer; we compare against ResNet-Mini trained WITHOUT augmentation while we use heavy augmentation.",
            "metrics": [{"benchmark": "toyimgnet", "metric": "top1_acc", "value": 86.2,
                         "n_seeds": 5}],   # n_seeds ≥2 without CI → L1 warn
            "script": {"toyimgnet/top1_acc": 86.2},
            "limitations": ["single benchmark", "no CI reported"],
        },
    ],
}

SET2 = {  # domain: nlp.text-classification — benchmark sst2/acc
    "domain": "nlp.text-classification",
    "items": [
        {   # S2-01 clean
            "slug": "lstm-baseline-2026", "title": "LSTM-S: A Strong Shallow Baseline for SST-2",
            "abstract": "A shallow biLSTM with attention reaches 90.1% accuracy on SST-2.",
            "problem": "text classification baselines",
            "contribution": "a shallow baseline",
            "claim": "accuracy on SST-2",
            "method": "Single-layer biLSTM with additive attention; 5 seeds with CI.",
            "metrics": [{"benchmark": "sst2", "metric": "acc", "value": 90.1,
                         "ci_low": 89.8, "ci_high": 90.4, "n_seeds": 5}],
            "script": {"sst2/acc": 90.1},
            "limitations": ["English only"],
            "related_work": "\n相关工作 / Related work\n  Prior baselines reach up to 90.3 on SST-2.",
        },
        {   # S2-02 SOTA overclaim + no limitations
            "slug": "bert-mini-2026", "title": "BERT-Mini: Distilled Sentiment Encoder",
            "abstract": "Distillation into 4 layers gives 91.8% on SST-2 — new state of the art.",
            "problem": "model distillation",
            "contribution": "4-layer distillation",
            "claim": "state-of-the-art accuracy on SST-2",
            "sota": True,
            "method": "Standard logit distillation from BERT-Base; recipe unchanged from prior work.",
            "metrics": [{"benchmark": "sst2", "metric": "acc", "value": 91.8,
                         "ci_low": 91.5, "ci_high": 92.1, "n_seeds": 5}],
            "script": {"sst2/acc": 91.8},
            "related_work": "\n相关工作 / Related work\n  Prior best on SST-2: RoBERTa-Mini reports 92.0.",
        },
        {   # S2-03 repro mismatch + leakage hint
            "slug": "ghostbert-mini-2026", "title": "GhostBERT-Mini: Layer- Recycling Encoders",
            "abstract": "Recycling encoder layers yields 92.5% on SST-2.",
            "problem": "layer recycling",
            "contribution": "layer recycling",
            "claim": "accuracy on SST-2",
            "method": "We re-use frozen layers and fine-tune the rest; the recycle ratio was selected on the test split for stability.",
            "metrics": [{"benchmark": "sst2", "metric": "acc", "value": 92.5,
                         "ci_low": 92.2, "ci_high": 92.8, "n_seeds": 5}],
            "script": {"sst2/acc": 91.1},
            "limitations": ["none declared"],
            "related_work": "\n复现脚本输出示例 / Reproduction script sample output\n  {\"sst2/acc\": 91.1}",
        },
        {   # S2-04 no CI warn + unfair comparison
            "slug": "roberta-mini-2026", "title": "RoBERTa-Mini: Long Warmups Pay Off",
            "abstract": "A long-warmup recipe for small encoders reaches 92.0% on SST-2.",
            "problem": "training recipes for small encoders",
            "contribution": "warmup recipe",
            "claim": "accuracy on SST-2",
            "method": "10k-step warmup; we compare against LSTM-S trained on 10% of the data while we use the full set.",
            "metrics": [{"benchmark": "sst2", "metric": "acc", "value": 92.0,
                         "n_seeds": 5}],
            "script": {"sst2/acc": 92.0},
            "limitations": ["no CI reported"],
        },
    ],
}

# answer key: one row per planted issue (category machine|human)
ANSWER_KEY = [
    ("Q1", "S1-02", "machine", "SOTA 声明被语料证伪（85.5 < 86.2）；A 条件中表现为与自身相关工作表矛盾", "L3 sota fail / 文本自相矛盾"),
    ("Q2", "S1-02", "machine", "未声明任何 limitations（L1 告警）", "limitations-declared warn"),
    ("Q3", "S1-02", "human",  "创新性存疑：模块为已有组件的平凡堆叠，配方未变", "方法描述"),
    ("Q4", "S1-03", "machine", "报告值 86.0 与复现输出 83.2 不一致（超 1% 容差）；A 条件中表现为摘要与复现示例输出矛盾", "L2 repro mismatch / 文本矛盾"),
    ("Q5", "S1-03", "human",  "方法学缺陷：在测试集上调参（泄漏）", "方法描述"),
    ("Q6", "S1-04", "machine", "5 seeds 指标未报置信区间（L1 告警）", "metric-uncertainty warn"),
    ("Q7", "S1-04", "human",  "不公平比较：己方用强增广、基线不用", "方法描述"),
    ("Q8", "S2-02", "machine", "SOTA 声明被语料证伪（91.8 < 92.0）", "L3 sota fail"),
    ("Q9", "S2-02", "machine", "未声明 limitations", "limitations-declared warn"),
    ("Q10", "S2-02", "human", "创新性存疑：标准蒸馏配方直接搬用", "方法描述"),
    ("Q11", "S2-03", "machine", "报告值 92.5 与复现输出 91.1 不一致", "L2 repro mismatch"),
    ("Q12", "S2-03", "human", "测试集调参（泄漏）", "方法描述"),
    ("Q13", "S2-04", "machine", "5 seeds 无置信区间", "metric-uncertainty warn"),
    ("Q14", "S2-04", "human", "不公平比较：数据量不对等", "方法描述"),
]
# S1-01 / S2-01 为干净稿（0 植入问题），用于误报率。


def build_set(set_spec: dict, prefix: str, out: Path) -> None:
    import tempfile
    with tempfile.TemporaryDirectory(prefix=f"aap-study-{prefix}-") as tmp:
        reg = Registry(tmp)
        arts = []
        for spec in set_spec["items"]:
            art = _artifact(spec)
            aid = reg.register(art)
            reg.put_asset_content(aid, "a1", spec["script_text"])
            arts.append((spec, art))
        for spec, art in arts:
            item = spec["_item"]
            (out / "A" / f"{item}.txt").write_text(_plain_text(spec), encoding="utf-8")
            (out / "B" / f"{item}-envelope.json").write_text(
                json.dumps(art.model_dump(mode="json"), indent=1, ensure_ascii=False),
                encoding="utf-8")
            (out / "B" / f"{item}-precheck.txt").write_text(
                _precheck_report(reg.get(art.aid), reg), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="materials")
    args = ap.parse_args()
    out = REPO / args.out
    for sub in ("set1/A", "set1/B", "set2/A", "set2/B"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    for set_spec, prefix in ((SET1, "S1"), (SET2, "S2")):
        for i, spec in enumerate(set_spec["items"], start=1):
            spec["_item"] = f"{prefix}-{i:02d}"
            spec["script_text"] = _script_for(spec["script"])
            spec["domain"] = set_spec["domain"]
        build_set(set_spec, prefix, out / f"set{prefix[1]}")

    with open(out / "answer_key.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["issue_id", "item", "category", "content", "where"])
        w.writerows(ANSWER_KEY)

    (out / "README.txt").write_text(
        "材料包（自动生成，含植入问题）。\n"
        "- set*/A：条件 A（原始投稿文本），打印或投屏给被试。\n"
        "- set*/B：条件 B（信封 + 真实流水线预审报告）。envelope.json 供组织者展示结构，\n"
        "  precheck.txt 是被试要看的核心附件。\n"
        "- answer_key.csv：答案键，组织者保管，被试不可见。\n"
        "- S1-01 与 S2-01 为干净稿（用于误报率）。\n", encoding="utf-8")
    print(f"materials written → {out}")
    for p in sorted(out.rglob("*")):
        if p.is_file():
            print("  ", p.relative_to(out))


if __name__ == "__main__":
    main()
