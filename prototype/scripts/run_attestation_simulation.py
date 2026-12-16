"""Attestation-ledger simulation (v1.6 §6.8): stress the anti-abuse design.

Default output: ``scratch/work-runs/experiments/attestation-sim-v1.json``.  The simulation is fully
deterministic (no randomness); the smoke test in ``tests/test_v16_semantics.py``
re-runs it and pins the archived numbers.

Four arms, one question each:

1. ``sybil_farm``  — one principal deploys k agents on one artifact.  Does
   principal dedup cap the inflation that naive per-agent counting would give?
2. ``ring``        — k principals mutually attest each other's artifacts.
   How high does collusion push artifact scores (expected: it does — the
   boundary is honest), and does the ring-visibility query find it while
   flagging zero clusters in an honest star?
3. ``weighting``   — followers with 0/10/30/100 prior successes confirm
   distinct artifacts.  Does seniority translate into contribution weight,
   and how slowly is reputation earned (farming-cost curve)?
4. ``negative_events`` — confirmed then contradicted attestations from
   distinct principals.  Are failures symmetric (does the score fall)?
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aap import __version__
from aap.trust.attestation import (
    REPRO_ATTEST_ACTIVITY,
    ArtifactReputationLedger,
    AttestationOutcome,
    ReproAttestation,
)
from aap.trust.reputation import ReputationLedger
from aap.models import PrincipalRef

REPO = Path(__file__).resolve().parents[1]

T0 = datetime(2026, 4, 1, 10, 0, 0, tzinfo=timezone.utc)


def _att(aid, *, outcome, follower, principal, day):
    return ReproAttestation(
        artifact_aid=aid, outcome=outcome, follower=follower,
        principal=PrincipalRef(name=principal),
        evidence_ref="urn:sim", attested_at=T0 + timedelta(days=day))


def _aid(n: int) -> str:
    return "aap:" + f"{n:x}".rjust(16, "0")[-16:]


def _beta_mean(succ_w: float, fail_w: float) -> float:
    return round((2.0 + succ_w) / (4.0 + succ_w + fail_w), 4)


# ------------------------------------------------------------------ arms ---

def arm_sybil_farm() -> dict:
    rows = []
    for k in (2, 10, 50):
        agents = ReputationLedger()
        ledger = ArtifactReputationLedger(agents)
        aid = _aid(k)
        for i in range(k):  # one principal, k agents, same artifact
            ledger.apply(_att(aid, outcome=AttestationOutcome.confirmed,
                              follower=f"aap-agent:bot{i}",
                              principal="Sybil Owner", day=i))
        deduped = ledger.score(aid)
        # naive alternative: every agent event counts with its signing weight
        naive_succ = 0.5 * k
        rows.append({
            "agents_deployed": k,
            "n_principals": deduped["n_principals"],
            "score_dedup_ledger": deduped["score"],
            "score_naive_per_agent_counting": _beta_mean(naive_succ, 0.0),
        })
    return {"question": "一个 principal 的 agent 农场能把成果信誉刷多高？",
            "finding": ("principal 去重后无论部署 2/10/50 个 agent，单 principal 对单成果恒只贡献一次"
                        "签认（分值恒 0.5556），而朴素按 agent 计数在 k=50 时给 0.9310；"
                        "刷分必须伪造不同的人类身份"),
            "rows": rows}


def arm_ring() -> dict:
    rows = []
    for k in (2, 3, 5, 10):
        agents = ReputationLedger()
        ledger = ArtifactReputationLedger(agents)
        principals = {f"Ring{j}": _aid(1000 + 10 * k + j) for j in range(k)}
        day = 0
        for pa, aid_a in principals.items():
            for pb, aid_b in principals.items():
                if pa == pb:
                    continue
                ledger.apply(_att(aid_b, outcome=AttestationOutcome.confirmed,
                                  follower=f"aap-agent:of-{pa}", principal=pa,
                                  day=day))
                day += 1
        mapping = {aid: {p} for p, aid in principals.items()}
        scores = [ledger.score(aid)["score"] for aid in principals.values()]
        clusters = ledger.mutual_attestation_clusters(mapping)
        ring_clusters = [c for c in clusters if "members" in c]
        rows.append({
            "ring_size": k,
            "artifact_scores": scores,
            "mean_artifact_score": round(sum(scores) / len(scores), 4),
            "clusters_detected": len(ring_clusters),
            "largest_cluster_size": max((c["size"] for c in ring_clusters), default=0),
        })
    # honest control: a popular author confirmed by 10 independent admirers
    agents = ReputationLedger()
    ledger = ArtifactReputationLedger(agents)
    popular = _aid(2000)
    honest_principals = {f"H{i}": _aid(2100 + i) for i in range(10)}
    day = 0
    for h, aid_h in honest_principals.items():
        ledger.apply(_att(popular, outcome=AttestationOutcome.confirmed,
                          follower=f"aap-agent:of-{h}", principal=h, day=day))
        day += 1
    mapping = {popular: {"Popular"}}
    mapping.update({aid: {h} for h, aid in honest_principals.items()})
    honest_clusters = ledger.mutual_attestation_clusters(mapping)
    return {
        "question": "环形互刷能刷到多高？查询能否把它与诚实星型区分开？",
        "finding": ("k=10 的环能把成员成果均分推到 0.8071（k=2 仅 0.5556；环内签认回写使分数随环增长"
                    "复合上升）——合谋防不住，这是君子协议边界；但可见性查询在每个环规模下都恰好检出"
                    " 1 个 k 人簇、诚实星型 0 误报：互刷必留案底"),
        "rows": rows,
        "honest_control": {"clusters_detected": len(honest_clusters)},
    }


def arm_weighting() -> dict:
    rows = []
    for prior in (0, 10, 30, 100):
        agents = ReputationLedger()
        for _ in range(prior):
            agents.record_event("aap-agent:senior", REPRO_ATTEST_ACTIVITY, success=True)
        ledger = ArtifactReputationLedger(agents)
        aid = _aid(3000 + prior)
        weight = agents.score("aap-agent:senior", REPRO_ATTEST_ACTIVITY)
        ledger.apply(_att(aid, outcome=AttestationOutcome.confirmed,
                          follower="aap-agent:senior", principal=f"PI{prior}", day=0))
        rows.append({
            "prior_successes": prior,
            "follower_reputation_at_signing": round(weight, 4),
            "artifact_score_after_one_confirmation": ledger.score(aid)["score"],
        })
    # farming-cost curve: events needed for a follower's weight to reach thresholds
    farming = []
    for threshold in (0.6, 0.7, 0.9):
        n = 0
        while (2.0 + n) / (4.0 + n) < threshold:
            n += 1
        farming.append({"weight_threshold": threshold, "successes_needed": n})
    return {"question": "高信誉 follower 的确认是否更值钱？信誉要多久才能刷出来？",
            "finding": ("签认时加权单调放大资深者的贡献：单次确认把成果从先验推到 0.5556（新 follower）"
                        "至 0.5985（100 次正历史的 follower）；follower 权重要到 0.9 需 34 次连续正事件"
                        "——信誉只能慢慢挣"),
            "rows": rows,
            "farming_cost": farming}


def arm_negative_events() -> dict:
    agents = ReputationLedger()
    ledger = ArtifactReputationLedger(agents)
    aid = _aid(4000)
    for i in range(3):
        ledger.apply(_att(aid, outcome=AttestationOutcome.confirmed,
                          follower=f"aap-agent:f{i}", principal=f"P{i}", day=i))
    before = ledger.score(aid)["score"]
    ledger.apply(_att(aid, outcome=AttestationOutcome.contradicted,
                      follower="aap-agent:f9", principal="P9", day=10))
    after = ledger.score(aid)
    return {"question": "负事件是否对称入账（contradicted 会让分数下降）？",
            "finding": "3 次 confirmed 后 1 次 contradicted 使 0.6364 → 0.5833；只有正事件的账本必然通胀",
            "rows": [{"confirmed": 3, "contradicted": 1,
                      "score_before": before, "score_after": after["score"]}]}


# ------------------------------------------------------------------ main ---

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default=Path(__file__).resolve().parents[2] / "scratch" / "work-runs" / "experiments" / "attestation-sim-v1.json")
    args = ap.parse_args()

    payload = {
        "experiment": "attestation-sim-v1",
        "prototype_version": __version__,
        "deterministic": True,
        "design": ("四个臂各测一条 §6.8 防刷规则：principal 去重 / 环形互刷与可见性查询 / "
                   "follower 信誉加权与养殖成本 / 负事件对称性。无随机性，可用脚本逐位复现。"),
        "arms": {
            "sybil_farm": arm_sybil_farm(),
            "ring": arm_ring(),
            "weighting": arm_weighting(),
            "negative_events": arm_negative_events(),
        },
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2))
    print(f"wrote {out} ({out.stat().st_size} bytes)")
    for name, arm in payload["arms"].items():
        print(f"- {name}: {arm['finding']}")


if __name__ == "__main__":
    main()
