"""Papers with Code evaluation-tables → AAP external-evidence envelopes.

Input: the ``pwc-archive/evaluation-tables`` parquet shards (sota-extractor
format).  Each ``task.datasets[].sota.rows[]`` entry is a real paper's
reported result on one leaderboard (task × dataset); this module groups rows
by (paper, model) and emits one ``external-evidence`` envelope per group with
the reported values as typed metrics.

Faithfulness rules:
- values are copied verbatim (percent signs/commas stripped for parsing);
  unparseable values are dropped, never coerced;
- metric direction is *inferred* from the metric name and recorded as
  ``higher_is_better`` — it is an interpretation, flagged in the envelope's
  limitations;
- nothing is marked SOTA: leaderboard position is for L3 to test, not for
  the ingester to assert.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterator

from ..models import Actor, Artifact, Asset, AssetType, Claim, ClaimType, MetricReport

_LOWER_IS_BETTER = re.compile(
    r"error|wer|cer|perplexity|ppl\b|loss|runtime|latency|time\b|timing|bpp|"
    r"eer|distance|aged|mse|mae|rmse|bits per pixel|delay|overhead|age\b|gap\b|"
    r"bitrate|bit rate|params|flops|gflops|memory|energy|cost\b", re.IGNORECASE)


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:60] or "x"


def infer_direction(metric_name: str) -> bool:
    """Heuristic: True = higher is better.  Recorded on every metric so the
    guess is auditable, not hidden in ingest code."""
    return not _LOWER_IS_BETTER.search(metric_name)


def _parse_value(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    s = str(raw).strip().replace(",", "").rstrip("%")
    try:
        return float(s)
    except ValueError:
        return None


def iter_leaderboard_rows(parquet_paths: list[Path]) -> Iterator[dict]:
    """Yield one dict per (leaderboard, paper-row) with parseable values."""
    import pandas as pd  # deferred: analysis-only dependency

    for path in parquet_paths:
        tasks = pd.read_parquet(path)
        for task_rec in tasks.itertuples(index=False):
            task = task_rec.task
            categories = list(task_rec.categories) if task_rec.categories is not None else []
            for ds in task_rec.datasets:
                dataset = ds["dataset"]
                sota = ds["sota"] if ds.get("sota") is not None else {}
                metric_names = [str(m) for m in sota["metrics"]] if sota.get("metrics") is not None else []
                rows = sota["rows"] if sota.get("rows") is not None else []
                for row in rows:
                    metrics_raw = row.get("metrics") or {}
                    values: list[tuple[str, float]] = []
                    for name in metric_names:
                        v = _parse_value(metrics_raw.get(name))
                        if v is not None:
                            values.append((name, v))
                    if not values:
                        continue
                    paper_url = row.get("paper_url") or ""
                    if not paper_url:
                        continue  # no provenance anchor — not ingestible
                    cl = row.get("code_links")
                    code_links = [l.get("url", "") for l in cl] if cl is not None else []
                    yield {
                        "task": str(task),
                        "categories": categories,
                        "dataset": str(dataset),
                        "values": values,
                        "model_name": str(row.get("model_name") or "unnamed"),
                        "paper_title": str(row.get("paper_title") or paper_url),
                        "paper_url": paper_url,
                        "paper_date": str(row.get("paper_date") or ""),
                        "uses_additional_data": bool(row.get("uses_additional_data") or False),
                        "code_url": next((u for u in code_links if u), ""),
                    }


def _domain_for(categories: list[str]) -> str:
    joined = " ".join(categories).lower()
    for key in ("computer vision", "natural language processing",
                "reinforcement", "speech", "robotics", "graph"):
        if key in joined:
            return "pwc." + slugify(key)
    return "pwc.misc"


def _envelope_for(group: dict) -> Artifact:
    """One envelope per (paper, model), claims per leaderboard."""
    rows: list[dict] = group["rows"]
    by_leaderboard: dict[tuple[str, str], list[tuple[str, float]]] = defaultdict(list)
    for r in rows:
        by_leaderboard[(r["task"], r["dataset"])].extend(r["values"])

    claims: list[Claim] = []
    for i, ((task, dataset), values) in enumerate(
            sorted(by_leaderboard.items()), start=1):
        # de-duplicate metric names inside one leaderboard row set
        seen: dict[str, float] = {}
        for name, v in values:
            seen.setdefault(name, v)
        metrics = [MetricReport(
            benchmark=f"pwc.{slugify(task)}.{slugify(dataset)}",
            metric=slugify(name),
            value=v,
            higher_is_better=infer_direction(name),
            environment={"source": "paperswithcode/evaluation-tables",
                         "task": task, "dataset": dataset,
                         "metric_name": name,
                         "paper_date": group["paper_date"]},
        ) for name, v in sorted(seen.items())]
        claims.append(Claim(
            id=f"c{i}", type=ClaimType.performance,
            statement=f"Reported results on {task} / {dataset} as archived by Papers with Code",
            metrics=metrics,
        ))

    assets = [Asset(id="a1", type=AssetType.doc, uri=group["paper_url"],
                    license="CC-BY-SA-4.0 (source archive)")]
    if group["code_url"]:
        assets.append(Asset(id="a2", type=AssetType.code, uri=group["code_url"]))

    return Artifact(
        slug=group["slug"], title=group["paper_title"],
        abstract_human=("Derived envelope: reported numbers from the Papers with "
                        "Code evaluation-tables archive; see assets for the source paper."),
        domain=_domain_for(rows[0]["categories"]),
        research_problem="; ".join(sorted({r["task"] for r in rows}))[:400],
        contributions=[f"archived leaderboard results on {len(by_leaderboard)} benchmark(s)"],
        authors=[Actor(name="PwC archive entrant (author list not present in dump)",
                       contribution="reported values copied verbatim from the archive")],
        keywords=sorted({slugify(c) for c in rows[0]["categories"]})[:5],
        claims=claims,
        assets=assets,
        limitations=["third-party archived values without a reproduction contract",
                     "metric direction inferred from the metric name"],
        license="CC-BY-SA-4.0 (derivative of the PwC archive)",
        evidence_provenance="external-evidence",
    )


def build_pwc_corpus(parquet_paths: list[Path], *, max_envelopes: int = 2000
                     ) -> tuple[list[Artifact], dict]:
    """Group leaderboard rows into envelopes; richest groups first.

    Returns (envelopes, stats).  ``stats`` double as the paper's corpus table.
    """
    groups: dict[tuple[str, str], dict] = {}
    n_rows = n_leaderboards = 0
    leaderboards: set[tuple[str, str]] = set()
    dates: list[str] = []
    with_code = 0
    for row in iter_leaderboard_rows(parquet_paths):
        n_rows += 1
        leaderboards.add((row["task"], row["dataset"]))
        key = (row["paper_url"], row["model_name"])
        g = groups.get(key)
        if g is None:
            g = {"paper_url": row["paper_url"], "paper_title": row["paper_title"],
                 "model_name": row["model_name"], "code_url": row["code_url"],
                 "rows": [], "slug": "", "paper_date": row["paper_date"]}
            groups[key] = g
        g["rows"].append(row)
        if row["code_url"]:
            g["code_url"] = g["code_url"] or row["code_url"]
        if row["paper_date"] and (not g["paper_date"] or row["paper_date"] < g["paper_date"]):
            g["paper_date"] = row["paper_date"]
        if row["paper_date"]:
            dates.append(row["paper_date"])

    n_leaderboards = len(leaderboards)
    # richest first: envelopes carrying the most reported values
    ordered = sorted(groups.values(), key=lambda g: -sum(len(r["values"]) for r in g["rows"]))
    used_slugs: set[str] = set()
    envelopes: list[Artifact] = []
    for g in ordered:
        if len(envelopes) >= max_envelopes:
            break
        base = slugify(g["model_name"])[:40] or "model"
        slug, n = base, 2
        while slug in used_slugs:
            slug = f"{base}-{n}"
            n += 1
        g["slug"] = slug
        used_slugs.add(slug)
        envelopes.append(_envelope_for(g))
        if g["code_url"]:
            with_code += 1

    stats = {
        "leaderboard_rows_parsed": n_rows,
        "distinct_leaderboards": n_leaderboards,
        "candidate_groups": len(groups),
        "envelopes_built": len(envelopes),
        "envelopes_with_code_asset": with_code,
        "paper_date_min": min(dates) if dates else "",
        "paper_date_max": max(dates) if dates else "",
        "total_metrics": sum(len(e.all_metrics()) for e in envelopes),
    }
    return envelopes, stats
