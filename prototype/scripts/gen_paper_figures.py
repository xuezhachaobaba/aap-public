"""Generate TikZ result figures for the paper from archived experiment JSONs.

Emits plain-TikZ snippets (all coordinates computed here, no pgfplots) to
``scratch/work-runs/figures/`` from the archived data:

- ``temporal-fig.tex``  SOTA record transitions per year + reign histogram
- ``scale-fig.tex``     L3 linear scan vs. inverted index (log–log)

``--lang en`` writes ``*-en.tex`` label variants. Use ``--output-dir`` to
create a new paper version's figures without overwriting historical snippets.
Labels describe the archived unit: record-holder events include initial holders,
and scale timings measure an entire L3 check call, not one metric assertion.

Usage: python scripts/gen_paper_figures.py --lang zh
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEMOS = REPO / "demos"
FIGS = REPO.parent / "scratch" / "work-runs" / "figures"

# Fixed label strings per language; coordinates/percentages always come from
# the archived JSONs, only these captions differ between language variants.
_LABELS = {
    "zh": {
        "temporal_a": "(a) 纪录保持事件/年（含首位，共 {total:,} 个）",
        "temporal_b": "(b) 被超越纪录的统治期分布（n={total:,}，中位 {median} 月）",
        "scale_series": [
            ("PwC 归档·线性", "layerthree!70!black", "solid"),
            ("合成语料·线性", "gray!60!black", "dashed"),
            ("PwC 归档·索引", "layertwo!60!black", "solid"),
            ("合成语料·索引", "gray!50", "dashed"),
        ],
        "scale_x": "语料规模（篇，对数轴）",
        "scale_y": "L3 检查调用中位耗时（ms，对数轴）",
    },
    "en": {
        "temporal_a": "(a) Record-holder events/year (including initial; {total:,})",
        "temporal_b": "(b) Reign distribution of beaten records (n={total:,}, median {median} mo.)",
        "scale_series": [
            ("PwC archive, linear scan", "layerthree!70!black", "solid"),
            ("synthetic, linear scan", "gray!60!black", "dashed"),
            ("PwC archive, indexed", "layertwo!60!black", "solid"),
            ("synthetic, indexed", "gray!50", "dashed"),
        ],
        "scale_x": "corpus size (artifacts, log axis)",
        "scale_y": "median L3 check call (ms, log axis)",
    },
}


def load(name: str) -> dict:
    return json.loads((DEMOS / name).read_text())


# ---------------------------------------------------------------- temporal --

def temporal_figure(lang: str = "zh") -> str:
    lab = _LABELS[lang]
    s1 = load("corpus-studies/pwc-studies-v1.json")["s1_sota_temporal"]
    per_year = s1["records_per_year"]
    hist = s1["reign_histogram_beaten"]

    # panel (a): records per year, 2004..2025, zero-filled
    years = list(range(2004, 2026))
    counts = [per_year.get(str(y), 0) for y in years]
    w, h, bw = 8.2, 3.4, 0.36
    maxc = max(counts)
    lines = [
        "\\begin{scope}[xshift=0cm]",
        f"  \\draw[->,gray!70] (0,0) -- ({w+0.2},0);",
        f"  \\draw[->,gray!70] (0,0) -- (0,{h+0.35});",
    ]
    for yv in (500, 1000, 1500):
        if yv < maxc:
            yy = yv / maxc * h
            lines.append(f"  \\draw[gray!25] (0,{yy:.2f}) -- ({w},{yy:.2f});")
            lines.append(f"  \\node[left,font=\\tiny,text=gray] at (0,{yy:.2f}) {{{yv}}};")
    for i, (yr, c) in enumerate(zip(years, counts)):
        x = i * (w / len(years)) + 0.12
        bh = c / maxc * h
        lines.append(f"  \\draw[fill=layerthree!80!white,draw=none] ({x:.2f},0) rectangle ({x+bw:.2f},{bh:.2f});")
        if yr % 4 == 0 or yr == 2025:
            lines.append(f"  \\node[font=\\tiny,text=gray,rotate=45,anchor=east] at ({x+bw/2+0.1:.2f},-0.06) {{{yr}}};")
    lines.append(f"  \\node[font=\\scriptsize,text=gray,anchor=south] at ({w/2},{h+0.38}) {{{lab['temporal_a'].format(total=s1['record_setters_total'])}}};")
    lines.append("\\end{scope}")

    # panel (b): reign histogram of beaten records
    labels = list(hist.keys())
    vals = [hist[k] for k in labels]
    w2, h2, bw2 = 6.8, 3.4, 0.78
    maxv = max(vals)
    total = sum(vals)
    lines += [
        f"\\begin{{scope}}[xshift={w+1.0:.1f}cm]",
        f"  \\draw[->,gray!70] (0,0) -- ({w2+0.2},0);",
        f"  \\draw[->,gray!70] (0,0) -- (0,{h2+0.35});",
    ]
    for i, (bucket, v) in enumerate(zip(labels, vals)):
        x = i * (w2 / len(labels)) + 0.25
        bh = v / maxv * h2
        lines.append(f"  \\draw[fill=layertwo!75!white,draw=none] ({x:.2f},0) rectangle ({x+bw2:.2f},{bh:.2f});")
        lines.append(f"  \\node[font=\\tiny,rotate=90,anchor=south] at ({x+bw2/2:.2f},{bh+0.06:.2f}) {{{v/total*100:.0f}\\%}};")
        lines.append(f"  \\node[font=\\tiny,text=gray,anchor=north] at ({x+bw2/2:.2f},-0.06) {{{bucket}}};")
    lines.append(f"  \\node[font=\\scriptsize,text=gray,anchor=south] at ({w2/2},{h2+0.38}) {{{lab['temporal_b'].format(total=total, median=s1['reign_months_median_beaten'])}}};")
    lines.append("\\end{scope}")
    return "\n".join(lines)


# -------------------------------------------------------------------- scale --

def scale_figure(lang: str = "zh") -> str:
    lab = _LABELS[lang]
    pwc = load("corpus-studies/pwc-experiment-v1.json")["arm_c_scale_curve"]
    syn = load("performance/scale-benchmark-v1.json")["rows"]

    w, h = 10.6, 4.4
    x0, x1 = math.log10(100), math.log10(10000)
    y0, y1 = math.log10(0.01), math.log10(1000)

    def px(n):  return (math.log10(n) - x0) / (x1 - x0) * w
    def py(ms): return (math.log10(ms) - y0) / (y1 - y0) * h

    series = [
        (name, data, color, style)
        for (name, color, style), data in zip(
            lab["scale_series"],
            [
                [(r["corpus_size"], r["l3_sota_linear_ms_median"]) for r in pwc],
                [(r["corpus_size"], r["l3_sota_linear_ms_median"]) for r in syn],
                [(r["corpus_size"], r["l3_sota_indexed_ms_median"]) for r in pwc],
                [(r["corpus_size"], r["l3_sota_indexed_ms_median"]) for r in syn],
            ],
        )
    ]

    lines = [
        f"\\draw[->,gray!70] (0,0) -- ({w+0.35},0);",
        f"\\draw[->,gray!70] (0,0) -- (0,{h+0.4});",
    ]
    for n in (100, 1000, 10000):
        x = px(n)
        lines.append(f"\\draw[gray!25] ({x:.2f},0) -- ({x:.2f},{h});")
        lines.append(f"\\node[font=\\tiny,text=gray,below] at ({x:.2f},-0.06) {{{n:,}}};")
    for ms in (0.01, 0.1, 1, 10, 100, 1000):
        y = py(ms)
        lines.append(f"\\draw[gray!25] (0,{y:.2f}) -- ({w},{y:.2f});")
        label = f"{ms:g}"
        lines.append(f"\\node[left,font=\\tiny,text=gray] at (0,{y:.2f}) {{{label}}};")
    for name, data, color, style in series:
        coords = " ".join(f"({px(n):.2f},{py(ms):.2f})" for n, ms in data)
        lines.append(f"\\draw[{color},{style},thick,mark=*,mark size=1.3pt,mark options={{fill={color}}}] plot coordinates {{{coords}}};")
    # legend below the x axis in two columns for both languages: the rising
    # linear-scan curve otherwise strikes in-plot legend text (fixed 2026-10;
    # data coordinates unchanged, only legend placement)
    for i, (name, _, color, style) in enumerate(series):
        lx = 0.9 + (i % 2) * 5.4
        yy = -1.05 - (i // 2) * 0.38
        lines.append(f"\\draw[{color},{style},thick] ({lx},{yy}) -- ({lx+0.7},{yy});")
        lines.append(f"\\node[font=\\scriptsize,anchor=west] at ({lx+0.85},{yy}) {{{name}}};")
    lines.append(f"\\node[font=\\scriptsize,text=gray,below] at ({w/2},-0.5) {{{lab['scale_x']}}};")
    lines.append(f"\\node[font=\\scriptsize,text=gray,anchor=south,rotate=90] at (-0.75,{h/2}) {{{lab['scale_y']}}};")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=tuple(_LABELS), default="zh")
    parser.add_argument("--output-dir", type=Path, default=FIGS)
    args = parser.parse_args()
    suffix = "" if args.lang == "zh" else f"-{args.lang}"
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, content in (
        ("temporal-fig", temporal_figure(args.lang)),
        ("scale-fig", scale_figure(args.lang)),
    ):
        target = args.output_dir / f"{name}{suffix}.tex"
        target.write_text(content + "\n")
        print(f"wrote {target}")


if __name__ == "__main__":
    main()
