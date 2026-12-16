"""The ``aap`` command line — usable by humans and by agents in shells."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from .collab import Planner, Swarm
from .citation.graph import KnowledgeGraph
from .demo.scenario import run_scenario
from .models import Comparator, MetricFilter, Query, SortKey
from .registry import Registry, RegistryError
from .search import search
from .trust import ReputationLedger, ReviewPipeline

app = typer.Typer(no_args_is_help=True, help="Academic Agent Protocol (AAP) reference client")
console = Console()

STORE_OPTION = typer.Option("./aap-store", "--store", "-s", help="registry store directory",
                             envvar="AAP_STORE")


def _registry(store: Path) -> Registry:
    return Registry(store)


@app.command()
def demo(store: Path = STORE_OPTION, json_out: Path | None = typer.Option(None, "--json",
                                                                          help="save report JSON")):
    """Run the full end-to-end scenario (seed → review → search → disputes → swarm)."""
    report = run_scenario(str(store))
    if json_out:
        json_out.write_text(report.to_json())
        console.print(f"[green]report saved → {json_out}[/green]")


@app.command("exchange")
def exchange(scenario: Path = typer.Argument(..., exists=True, dir_okay=False,
                                             help="author-supplied material and explicit role inputs JSON"),
             workspace: Path = typer.Option(..., "--workspace", help="empty or owned workflow directory")):
    """Run role inputs or continue the same workflow with an explicit action."""
    from pydantic import TypeAdapter
    from .exchange_actions import ExchangeAction, run_exchange_action
    from .workflow import ExchangeScenario, run_exchange

    try:
        raw = json.loads(scenario.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and "action" in raw:
            action = TypeAdapter(ExchangeAction).validate_python(raw)
            record = run_exchange_action(workspace, action)
        else:
            inputs = ExchangeScenario.model_validate(raw)
            record = run_exchange(workspace, inputs)
    except (ValueError, OSError, RegistryError) as exc:
        typer.echo(f"exchange: {exc}", err=True)
        raise typer.Exit(2) from exc
    typer.echo(json.dumps(record, ensure_ascii=False, indent=2))


@app.command()
def seed(store: Path = STORE_OPTION):
    """Seed the demo ecosystem into the store."""
    from .demo.seed import seed as do_seed
    reg = _registry(store)
    aids = do_seed(reg)
    for slug, aid in aids.items():
        console.print(f"[cyan]{slug:<20}[/cyan] {aid}")
    console.print(f"[green]{len(aids)} artifacts seeded[/green]")


@app.command("list")
def list_(store: Path = STORE_OPTION):
    """List registered artifacts."""
    reg = _registry(store)
    table = Table(title=f"AAP registry ({len(reg)} artifacts)")
    for col in ("AID", "slug", "title", "claims", "assets"):
        table.add_column(col)
    for a in reg.all():
        table.add_row(a.aid, a.slug, a.title[:52], str(len(a.claims)), str(len(a.assets)))
    console.print(table)


@app.command()
def submit(path: Path = typer.Argument(..., help="artifact JSON file"),
           store: Path = STORE_OPTION):
    """Register an artifact and run L1 immediately."""
    from .models import Artifact
    reg = _registry(store)
    art = Artifact.model_validate_json(path.read_text())
    aid = reg.register(art)
    report = ReviewPipeline(reg, ReputationLedger()).run_l1(art, "aap-agent:cli#00000000")
    console.print(f"[green]registered[/green] {aid}")
    console.print(f"L1 verdict: [bold]{report.verdict.value}[/bold]")
    for c in report.checks:
        color = {"pass": "green", "warn": "yellow", "fail": "red", "skipped": "dim", "unsupported": "yellow"}[c.status.value]
        console.print(f"  [{color}]{c.status.value:<7}[/{color}] {c.name}: {c.detail}")


@app.command()
def verify(aid: str = typer.Argument(..., help="artifact AID"),
           level: int = typer.Option(2, "--level", "-l", min=1, max=3),
           store: Path = STORE_OPTION):
    """Run one verification level on demand."""
    reg = _registry(store)
    art = reg.get(aid)
    pipe = ReviewPipeline(reg, ReputationLedger())
    report = {1: pipe.run_l1, 2: pipe.run_l2, 3: pipe.run_l3}[level](art, "aap-agent:cli#00000000")
    console.print(f"L{level} verdict: [bold]{report.verdict.value}[/bold]  score={report.score}")
    for c in report.checks:
        color = {"pass": "green", "warn": "yellow", "fail": "red", "skipped": "dim", "unsupported": "yellow"}[c.status.value]
        console.print(f"  [{color}]{c.status.value:<7}[/{color}] {c.name}: {c.detail[:100]}")


@app.command("search")
def search_cmd(domain: str = typer.Option(None),
               metric: str = typer.Option(None, help="benchmark/metric/op/value, e.g. imagenet-1k/top1_acc/gte/84"),
               verified_only: bool = typer.Option(False),
               text: str = typer.Option(None),
               store: Path = STORE_OPTION):
    """Structured search over the registry."""
    reg = _registry(store)
    filters = []
    if metric:
        try:
            benchmark, mname, op, value = metric.split("/")
            filters.append(MetricFilter(benchmark=benchmark, metric=mname,
                                        op=Comparator(op), value=float(value)))
        except ValueError:
            console.print("[red]--metric must be benchmark/metric/op/value[/red]")
            raise typer.Exit(2)
    q = Query(domain=domain, text=text, metric_filters=filters,
              verified_only=verified_only, sort_by=SortKey.metric_value if filters else SortKey.relevance)
    reports = [r for art in reg.all() for r in reg.reviews_for(art.aid)]
    verified = {r.artifact_aid for r in reports
                if r.level.value == 2 and r.verdict.value == "accept"}
    levels: dict[str, int] = {}
    for r in reports:
        if r.verdict.value in ("accept", "minor-revision"):
            levels[r.artifact_aid] = max(levels.get(r.artifact_aid, 0), r.level.value)
    res = search(reg, q, verified_aids=verified, verification_levels=levels)
    table = Table(title=f"search: {len(res.hits)} hit(s)")
    for col in ("AID", "slug", "matched metrics", "why"):
        table.add_column(col)
    for h in res.hits:
        table.add_row(h.aid, h.artifact.slug,
                      json.dumps(h.matched_metrics), "; ".join(h.why))
    console.print(table)


@app.command()
def gaps(domain: str = typer.Option(None), store: Path = STORE_OPTION):
    """Knowledge-graph research-gap detection."""
    kg = KnowledgeGraph(_registry(store)).build()
    for g in kg.find_gaps(domain=domain):
        console.print(f"[cyan]{g['method']:<20}[/cyan] missing {g['missing_evaluations']}")


@app.command()
def ancestry(aid: str = typer.Argument(...), method: str = typer.Option("m1"),
             store: Path = STORE_OPTION):
    """Walk the extends/uses-method chain behind a method."""
    kg = KnowledgeGraph(_registry(store)).build()
    chain = kg.method_ancestry(aid, method)
    console.print(" → ".join(c.removeprefix("aap:") for c in chain))


@app.command()
def collab(goal: str = typer.Option("Map the lightweight image-classification frontier"),
           domain: str = typer.Option("cv.classification"),
           store: Path = STORE_OPTION):
    """Decompose a goal and run the swarm over the registry."""
    reg = _registry(store)
    pipe = ReviewPipeline(reg, ReputationLedger())
    graph = Planner().decompose(goal, domain)
    run = Swarm(reg, pipe).execute(graph)
    for line in run.trace:
        console.print(line)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8410):
    """Start the REST API server."""
    import uvicorn
    uvicorn.run("aap.server.app:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    app()
