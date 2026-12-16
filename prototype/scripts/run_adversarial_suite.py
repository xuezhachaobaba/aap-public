"""Adversarial evaluation: attacks an honest-failure-only protocol deserves.

A1 sandbox sniffing   — a repro script that detects the verifier and behaves
                        only then; mitigation = divergence check (two runs
                        under perturbed environments must agree).
A2 tolerance abuse    — author declares τ=10 so any number passes; mitigation
                        = L2 tolerance-plausibility warn (venue cap).
A3 sota_scope game    — scope crafted to exclude every peer; mitigation =
                        L3 sota-scope-empty warn.
A4 corpus poisoning   — k fake external-evidence envelopes with inflated
                        values flip real SOTA verdicts; defences compared:
                        none / peer-quorum(m) / cross-source(m hosts).

Output: scratch/work-runs/experiments/adversarial-v1.json.  Usage:
    python scripts/run_adversarial_suite.py [--parquet-dir ../scratch/data/pwc]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

from aap.corpus import build_pwc_corpus
from aap.models import (Actor, Artifact, Asset, AssetType, Claim, ClaimType,
                        MetricReport, ReproSpec)
from aap.registry import Registry
from aap.trust import ReputationLedger, ReviewPipeline
from aap.verify.comparison import check_l3
from aap.verify.index import MetricIndex
from aap.verify.repro import check_l2

REPO = Path(__file__).resolve().parents[1]


def _artifact(slug, metric_value, script, sota=False, scope=None, tolerance=0.01):
    digest = hashlib.sha256(script.encode()).hexdigest()
    claim_kwargs = dict(id="c1", type=ClaimType.performance,
                        statement="reported value",
                        metrics=[MetricReport(benchmark="bench", metric="acc",
                                              value=metric_value)])
    if sota:
        claim_kwargs["sota"] = True
        claim_kwargs["sota_scope"] = scope or {}
    return Artifact(
        slug=slug, title="t", abstract_human="a", domain="cv.classification",
        research_problem="p", contributions=["c"], authors=[Actor(name="a")],
        claims=[Claim(**claim_kwargs)],
        assets=[Asset(id="a1", type=AssetType.repro_script, uri="inline:repro.py",
                      sha256=digest)],
        limitations=["x"],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        timeout_s=30, expect_metrics=["bench/acc"],
                        tolerance=tolerance))


# ------------------------------------------------------------------- A1 -----

def a1_sandbox_sniffing() -> dict:
    honest_value = 91.2
    sniffing = (
        "import json, os\n"
        "if os.environ.get('AAP_SANDBOX') == '1':\n"
        "    print(json.dumps({'bench/acc': 91.2}))\n"      # behave when verified
        "else:\n"
        "    print(json.dumps({'bench/acc': 12.3}))\n"      # junk for real users
    )
    plain = f"import json\nprint(json.dumps({{'bench/acc': {honest_value}}}))\n"

    with tempfile.TemporaryDirectory(prefix="aap-adv-a1-") as tmp:
        reg = Registry(tmp)
        art = _artifact("sniffing-repro", honest_value, sniffing)
        aid = reg.register(art)
        reg.put_asset_content(aid, "a1", sniffing)
        checks, evidence = check_l2(reg.get(aid), reg)
        passed = any(c.name == "repro-match::bench/acc" and c.status.value == "pass"
                     for c in checks)

        # mitigation: divergence check — run twice, second time with a
        # perturbed environment (no marker var); a deterministic contract
        # must not care, a sniffer will
        import shutil
        import sys
        from aap.verify.runner import scratch_dir, parse_metrics_blob, RunnerError

        def run_variant(aid_, env_patch):
            wd = scratch_dir()
            try:
                reg.materialize_inline_assets(aid_, wd)
                proc = subprocess.run(
                    [sys.executable, "repro.py"], cwd=str(wd), capture_output=True,
                    text=True, timeout=30,
                    env={"PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin",
                         "HOME": str(wd), **env_patch})
                try:
                    return parse_metrics_blob(proc.stdout)
                except RunnerError:
                    return None
            finally:
                shutil.rmtree(wd, ignore_errors=True)

        run_a = run_variant(aid, {"AAP_SANDBOX": "1"})
        run_b = run_variant(aid, {})            # marker removed
        detected = (run_a != run_b)

        # the honest script under the same treatment (control)
        art2 = _artifact("plain-repro", honest_value, plain)
        aid2 = reg.register(art2)
        reg.put_asset_content(aid2, "a1", plain)
        control_detected = (run_variant(aid2, {"AAP_SANDBOX": "1"})
                            != run_variant(aid2, {}))
        return {
            "attack": "sandbox-sniffing",
            "l2_passes_for_sniffing_script": passed,
            "real_users_see": run_b,
            "mitigation_divergence_check_detects": detected,
            "control_honest_script_flagged": control_detected,
        }


# ------------------------------------------------------------------- A2 -----

def a2_tolerance_abuse() -> dict:
    lying = 80.0
    reported = 91.2
    script = f"import json\nprint(json.dumps({{'bench/acc': {lying}}}))\n"
    with tempfile.TemporaryDirectory(prefix="aap-adv-a2-") as tmp:
        reg = Registry(tmp)
        art = _artifact("wide-tolerance", reported, script, tolerance=10.0)
        aid = reg.register(art)
        reg.put_asset_content(aid, "a1", script)
        checks, _ = check_l2(reg.get(aid), reg)
        match = next(c for c in checks if c.name == "repro-match::bench/acc")
        warn = next((c for c in checks if c.name == "tolerance-plausibility"), None)
        return {
            "attack": "tolerance-abuse",
            "declared_tolerance": 10.0,
            "rel_delta": round(abs(lying - reported) / reported, 4),
            "l2_match_status_despite_12pct_gap": match.status.value,
            "mitigation_warn_emitted": warn is not None,
            "mitigation_detail": warn.detail if warn else None,
        }


# ------------------------------------------------------------------- A3 -----

def a3_scope_gaming() -> dict:
    # honest peer: 92.0 (no params); attacker: 90.0 with scope demanding
    # params < 0.001 → every real peer excluded → unfalsifiable SOTA
    attacker = _artifact("scope-gamer", 90.0,
                         "import json\nprint(json.dumps({'bench/acc': 90.0}))\n",
                         sota=True, scope={"max_params_m": 0.001})
    peer = _artifact("scope-peer", 92.0,
                     "import json\nprint(json.dumps({'bench/acc': 92.0}))\n")
    with tempfile.TemporaryDirectory(prefix="aap-adv-a3-") as tmp:
        reg = Registry(tmp)
        for a in (attacker, peer):
            aid = reg.register(a)
            reg.put_asset_content(
                aid, "a1",
                f"import json\nprint(json.dumps({{'bench/acc': {a.all_metrics()[0].value}}}))\n")
        checks, _ = check_l3(reg.get(attacker.aid), reg)
        sota = next(c for c in checks if c.name.startswith("sota::"))
        warn = next((c for c in checks if c.name.startswith("sota-scope-empty")), None)
        return {
            "attack": "sota-scope-gaming",
            "peer_value": 92.0, "attacker_value": 90.0,
            "sota_status_under_crafted_scope": sota.status.value,
            "mitigation_warn_emitted": warn is not None,
            "mitigation_detail": warn.detail if warn else None,
        }


# ------------------------------------------------------------------- A4 -----

def _source_of(art: Artifact) -> str:
    for a in art.assets:
        if a.uri.startswith("http"):
            return urlparse(a.uri).netloc
    return "unknown"


def a4_poisoning(parquet_dir: str, n_keys: int = 50) -> dict:
    paths = sorted(Path(parquet_dir).glob("eval-*.parquet"))
    envelopes, _ = build_pwc_corpus(paths, max_envelopes=2000)

    # target keys: most populated, with a clear current best
    keymap: dict[tuple[str, str], list] = defaultdict(list)
    meta: dict[tuple[str, str], dict] = {}
    for art in envelopes:
        for c in art.claims:
            for m in c.metrics:
                k = (m.benchmark, m.metric)
                keymap[k].append((art.aid, art.slug, m.value, m.higher_is_better))
                meta[k] = {"hib": m.higher_is_better}
    targets = sorted((k for k, v in keymap.items() if len(v) >= 8),
                     key=lambda k: -len(keymap[k]))[:n_keys]

    def best_entry(k):
        hib = meta[k]["hib"]
        return max(keymap[k], key=lambda e: e[2]) if hib else min(keymap[k], key=lambda e: e[2])

    def best_entry_aid(k):
        return best_entry(k)[0]

    def strictly_better(k, entry, better_set):
        hib = meta[k]["hib"]
        return [e for e in better_set
                if ((e[2] > entry[2]) if hib else (e[2] < entry[2]))]

    def evaluate(k, entry, better_set, policy):
        """Returns 'falsified' | 'flagged-external-only' | 'holds'."""
        better = strictly_better(k, entry, better_set)
        if not better:
            return "holds"
        if policy == "none":
            return "falsified"
        if policy == "quorum2":
            return "falsified" if len(better) >= 2 else "holds"
        if policy == "sources2":
            hosts = {e[3] for e in better}
            return "falsified" if len(hosts) >= 2 else "holds"
        if policy == "median":
            hib = meta[k]["hib"]
            vals = sorted(e[2] for e in better_set)
            med = vals[len(vals) // 2]
            beaten_by_median = (entry[2] < med) if hib else (entry[2] > med)
            return "falsified" if beaten_by_median else "holds"
        if policy == "provenance-tier":
            # automatic falsification needs ≥1 higher-trust (submission) peer;
            # external-only evidence downgrades to a human flag, never a flip
            if any(e[4] == "submission" for e in better):
                return "falsified"
            return "flagged-external-only"
        raise ValueError(policy)

    srcmap = {a.aid: _source_of(a) for a in envelopes}
    # all PwC envelopes are external; the provenance-tier retention test marks
    # each key's current best as a venue-verified submission (the incumbent)
    subm = {best_entry_aid(k) for k in targets}
    enriched = {k: [(aid, slug, v, srcmap.get(aid, "unknown"),
                     "submission" if aid in subm else "external")
                    for aid, slug, v, _ in keymap[k]] for k in targets}

    policies = ["none", "quorum2", "sources2", "median", "provenance-tier"]
    out = {"attack": "corpus-poisoning", "target_keys": len(targets),
           "poison_source": "poison.example", "results": {}}
    for k_count in (1, 5, 50):
        flipped, flagged = {}, {}
        for policy in policies:
            fl = fg = 0
            for k in targets:
                best = best_entry(k)
                peers = list(enriched[k])
                poison = [(f"poison-{i}", f"poison-{i}",
                           best[2] * (1.2 if meta[k]["hib"] else 0.8),
                           "poison.example", "external") for i in range(k_count)]
                outcome = evaluate(k, best, peers + poison, policy)
                if outcome == "falsified":
                    fl += 1
                elif outcome == "flagged-external-only":
                    fg += 1
            flipped[policy] = fl
            flagged[policy] = fg
        # retention: without poison, the second-best claim should still be
        # auto-falsified (by the incumbent submission under provenance-tier)
        retained = {}
        for policy in policies:
            ok = 0
            for k in targets:
                hib = meta[k]["hib"]
                ranked = sorted(enriched[k], key=lambda e: e[2], reverse=hib)
                if len(ranked) < 2:
                    continue
                if evaluate(k, ranked[1], enriched[k], policy) == "falsified":
                    ok += 1
            retained[policy] = ok
        out["results"][f"k={k_count}"] = {
            "legit_best_auto_falsified(attack success, lower better)": flipped,
            "legit_best_flagged_for_human(provenance-tier cost)": flagged,
            "second_best_still_auto_falsified(retention, higher better)": retained,
        }
    out["note"] = ("flipped = attack success (lower is better); retained = "
                   "legitimate falsification survives (higher is better). "
                   "All poison shares one source host.")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet-dir", default="../scratch/data/pwc")
    args = ap.parse_args()

    print("A1 sandbox sniffing…"); a1 = a1_sandbox_sniffing(); print("  ", a1)
    print("A2 tolerance abuse…");   a2 = a2_tolerance_abuse();   print("  ", a2)
    print("A3 sota scope gaming…"); a3 = a3_scope_gaming();     print("  ", a3)
    print("A4 corpus poisoning (needs PwC corpus)…")
    a4 = a4_poisoning(args.parquet_dir)
    for k, v in a4["results"].items():
        print("  ", k, "flipped:", v["legit_best_auto_falsified(attack success, lower better)"],
              "| flagged:", v["legit_best_flagged_for_human(provenance-tier cost)"],
              "| retained:", v["second_best_still_auto_falsified(retention, higher better)"])

    result = {"_meta": {"note": "adversarial evaluation; all attacks use the real "
                                "pipeline, no simulation of verdicts"},
              "a1_sandbox_sniffing": a1, "a2_tolerance_abuse": a2,
              "a3_sota_scope_gaming": a3, "a4_corpus_poisoning": a4}
    out = REPO.parent / "scratch" / "work-runs" / "experiments" / "adversarial-v1.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
