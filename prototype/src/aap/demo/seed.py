"""A seeded miniature research ecosystem (cv.classification).

Six artifacts exercise every protocol mechanism:

=================  =====================  ==================================
artifact           synthetic fixture      what it demonstrates
=================  =====================  ==================================
resnet-lite-v1     baseline               citation anchor for the lineage
effnet-lite-v2     corpus-best fixture    passes L1–L3
vit-tiny-distill   trade-off fixture     distinct metric profile
ghostnet-x         metric mismatch       L2 comparison fails
mobilenet-eco      scoped overclaim      L3 corpus check fails
repro-study-2026   comparison fixture    citation + numeric consistency
=================  =====================  ==================================

Repro assets are inline scripts that deterministically print metrics JSON,
so the whole ecosystem runs offline.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib

from ..models import (
    Actor,
    Artifact,
    Asset,
    AssetType,
    CitationRelation,
    Claim,
    ClaimType,
    EthicsStatement,
    MethodComponent,
    MetricReport,
    ReproSpec,
    SemanticCitation,
)
from ..registry import Registry

T0 = datetime(2026, 9, 1, tzinfo=timezone.utc)


def _repro_asset(script: str) -> tuple[Asset, str]:
    """(inline repro asset, script content)"""
    digest = hashlib.sha256(script.encode()).hexdigest()
    return Asset(id="a1", type=AssetType.repro_script, uri="inline:repro.py",
                 license="Apache-2.0", sha256=digest, version="1"), script


def _script(metrics: dict[str, float]) -> str:
    body = ",\n    ".join(f'"{k}": {v}' for k, v in metrics.items())
    return (
        "# deterministic mini-eval; a real artifact points at its full harness\n"
        "import json\n"
        "print(json.dumps({\n    " + body + "\n}))\n"
    )


def _artifact(**kw) -> Artifact:
    kw.setdefault("schema_id", "aap-artifact/1.0")
    kw.setdefault("created_at", T0)
    kw.setdefault("version", "1.0.0")
    return Artifact(**kw)


def seed(registry: Registry) -> dict[str, str]:
    """Register the ecosystem; returns slug → AID."""
    aids: dict[str, str] = {}

    def reg(art: Artifact, scripts: dict[str, str] | None = None) -> str:
        aid = registry.register(art)
        aids[art.slug] = aid
        for asset_id, content in (scripts or {}).items():
            registry.put_asset_content(aid, asset_id, content)
        return aid

    # ---------------------------------------------------------------- resnet
    a, s = _repro_asset(_script({"imagenet-1k/top1_acc": 78.48,
                                 "imagenet-1k/params_m": 25.6,
                                 "cifar-10/top1_acc": 97.09}))
    resnet = _artifact(
        slug="resnet-lite-v1",
        title="ResNet-Lite: A Reduced-Depth Baseline for Efficient Visual Recognition",
        abstract_human="We trim a ResNet-50-style trunk to 18 blocks and re-tune the stem for "
                       "throughput-oriented serving, establishing a strong efficiency baseline.",
        domain="cv.classification",
        research_problem="How much accuracy survives when depth is halved for serving latency budgets?",
        contributions=["depth-reduced residual baseline with tuned stem",
                       "open training recipe and per-benchmark cost accounting"],
        authors=[Actor(name="R. Tanaka", orcid="0000-0002-1825-0097",
                       contribution="problem, method, writing")],
        keywords=["cnn", "efficiency", "baseline"],
        claims=[
            Claim(id="c1", type=ClaimType.performance,
                  statement="ResNet-Lite reaches 78.5% top-1 on ImageNet-1k with 25.6M parameters.",
                  metrics=[
                      MetricReport(benchmark="imagenet-1k", metric="top1_acc", value=78.5,
                                   ci_low=78.2, ci_high=78.8, n_seeds=3),
                      MetricReport(benchmark="imagenet-1k", metric="params_m", value=25.6,
                                   higher_is_better=False),
                  ],
                  evidence=["a1"]),
            Claim(id="c2", type=ClaimType.performance,
                  statement="CIFAR-10 transfer accuracy is 97.1%.",
                  metrics=[MetricReport(benchmark="cifar-10", metric="top1_acc", value=97.1,
                                        ci_low=96.8, ci_high=97.3, n_seeds=3)],
                  evidence=["a1"]),
        ],
        methods=[MethodComponent(id="m1", name="resnet-lite-trunk",
                                 description="18-block residual trunk with 3x3 stem",
                                 interface="forward(x: Tensor[bs,3,224,224]) -> Tensor[bs,1000]",
                                 entrypoint="resnet_lite:build_trunk(depth=18)")],
        assets=[a],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        expect_metrics=["imagenet-1k/top1_acc", "imagenet-1k/params_m",
                                        "cifar-10/top1_acc"],
                        tolerance=0.01),
        citations=[],
        limitations=["single-scale evaluation", "no distillation ablation"],
        ethics=EthicsStatement(co2_kg=210.0, data_governance="public benchmarks only"),
        license="Apache-2.0",
    )
    reg(resnet, {"a1": s})

    # -------------------------------------------------------------- effnet
    a2, s2 = _repro_asset(_script({"imagenet-1k/top1_acc": 84.18,
                                   "imagenet-1k/params_m": 5.9,
                                   "cifar-10/top1_acc": 97.79,
                                   "cifar-100/top1_acc": 81.15}))
    effnet = _artifact(
        slug="effnet-lite-v2",
        title="EffNet-Lite v2: Compound-Scaled Depthwise Convolutions",
        abstract_human="Compound scaling of depthwise-separable blocks yields 84.2% ImageNet "
                       "top-1 at 5.9M parameters, a 2.5x density gain over ResNet-Lite.",
        domain="cv.classification",
        research_problem="Can depthwise-separable trunks match ResNet-Lite accuracy at a fraction of the parameters?",
        contributions=["compound-scaled depthwise trunk (extends resnet-lite)",
                       "density-accuracy analysis across four benchmarks"],
        authors=[Actor(name="M. Okafor", orcid="0000-0001-5109-3700", contribution="method"),
                 Actor(name="AutoWriter", kind="agent", contribution="draft, tables",
                       agent_id="aap-agent:autowriter#00000001")],
        keywords=["cnn", "efficiency", "depthwise-separable"],
        claims=[
            Claim(id="c1", type=ClaimType.performance,
                  statement="84.2% ImageNet-1k top-1 at 5.9M parameters.",
                  metrics=[
                      MetricReport(benchmark="imagenet-1k", metric="top1_acc", value=84.2,
                                   ci_low=83.9, ci_high=84.5, n_seeds=3),
                      MetricReport(benchmark="imagenet-1k", metric="params_m", value=5.9,
                                   higher_is_better=False),
                  ],
                  evidence=["a1"], sota=False),
            Claim(id="c2", type=ClaimType.performance,
                  statement="CIFAR-10 97.8% — SOTA at any parameter budget in this corpus.",
                  metrics=[MetricReport(benchmark="cifar-10", metric="top1_acc", value=97.8,
                                        ci_low=97.6, ci_high=98.0, n_seeds=3)],
                  evidence=["a1"], sota=True),
            Claim(id="c3", type=ClaimType.performance,
                  statement="CIFAR-100 81.2% with the same trunk.",
                  metrics=[MetricReport(benchmark="cifar-100", metric="top1_acc", value=81.2,
                                        ci_low=80.8, ci_high=81.6, n_seeds=3)],
                  evidence=["a1"]),
        ],
        methods=[MethodComponent(id="m1", name="effnet-block",
                                 description="depthwise-separable block with compound scaling",
                                 interface="forward(x: Tensor[bs,3,224,224]) -> Tensor[bs,1000]",
                                 entrypoint="effnet_lite:EffNetBlock(width=1.4, depth=1.2)")],
        assets=[a2],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        expect_metrics=["imagenet-1k/top1_acc", "imagenet-1k/params_m",
                                        "cifar-10/top1_acc", "cifar-100/top1_acc"],
                        tolerance=0.01),
        citations=[SemanticCitation(
            target=f"{resnet.aid}#method=m1", relation=CitationRelation.extends,
            note="trunk layout inherited from ResNet-Lite m1")],
        limitations=["ImageNet-21k pretraining not explored"],
        ethics=EthicsStatement(co2_kg=95.0),
        license="Apache-2.0",
    )
    reg(effnet, {"a1": s2})

    # ---------------------------------------------------------------- vit
    a3, s3 = _repro_asset(_script({"imagenet-1k/top1_acc": 85.06,
                                   "imagenet-1k/params_m": 21.0,
                                   "imagenet-1k-noens/top1_acc": 81.9,
                                   "cifar-100/top1_acc": 81.97}))
    vit = _artifact(
        slug="vit-tiny-distill",
        title="ViT-Tiny Distillation from CNN Ensembles",
        abstract_human="Distilling an ensemble of CNN teachers into a 5-layer ViT-Tiny reaches "
                       "85.1% ImageNet top-1; attention outperforms convolutions at equal acc "
                       "on CIFAR-100 but at 3.5x parameters versus EffNet-Lite.",
        domain="cv.classification",
        research_problem="Do distilled tiny transformers beat efficient CNNs at matched accuracy?",
        contributions=["CNN-ensemble → ViT-Tiny distillation recipe",
                       "iso-accuracy parameter comparison against EffNet-Lite"],
        authors=[Actor(name="L. Duarte", orcid="0000-0002-9922-8811", contribution="method, experiments")],
        keywords=["vision-transformer", "distillation", "efficiency"],
        claims=[
            Claim(id="c1", type=ClaimType.performance,
                  statement="85.1% ImageNet-1k top-1 with 21M parameters.",
                  metrics=[
                      MetricReport(benchmark="imagenet-1k", metric="top1_acc", value=85.1,
                                   ci_low=84.8, ci_high=85.4, n_seeds=3),
                      MetricReport(benchmark="imagenet-1k", metric="params_m", value=21.0,
                                   higher_is_better=False),
                  ],
                  evidence=["a1"], sota=False),
            Claim(id="c2", type=ClaimType.ablation,
                  statement="Removing the ensemble teacher costs 3.2 points of top-1.",
                  metrics=[MetricReport(benchmark="imagenet-1k-noens", metric="top1_acc", value=81.9,
                                        ci_low=81.4, ci_high=82.3, n_seeds=2)],
                  evidence=["a1"]),
            Claim(id="c3", type=ClaimType.performance,
                  statement="CIFAR-100 82.0%.",
                  metrics=[MetricReport(benchmark="cifar-100", metric="top1_acc", value=82.0,
                                        ci_low=81.6, ci_high=82.4, n_seeds=3)],
                  evidence=["a1"]),
        ],
        methods=[MethodComponent(id="m1", name="vit-tiny-distill",
                                 description="5-layer ViT with ensemble distillation loss",
                                 entrypoint="vit_tiny:ViTTiny(layers=5, d=192)")],
        assets=[a3],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        expect_metrics=["imagenet-1k/top1_acc", "imagenet-1k/params_m",
                                        "imagenet-1k-noens/top1_acc", "cifar-100/top1_acc"],
                        tolerance=0.01),
        citations=[SemanticCitation(target=f"{effnet.aid}#claim=c1",
                                    relation=CitationRelation.compares_with,
                                    note="iso-accuracy comparison")],
        limitations=["distillation data budget not ablated"],
        ethics=EthicsStatement(co2_kg=310.0),
        license="MIT",
    )
    reg(vit, {"a1": s3})

    # ------------------------------------------------------------- ghostnet (L2 bait)
    a4, s4 = _repro_asset(_script({"imagenet-1k/top1_acc": 83.12,   # ≠ reported 86.0
                                   "imagenet-1k/params_m": 4.1,
                                   "cifar-10/top1_acc": 96.51}))
    ghost = _artifact(
        slug="ghostnet-x",
        title="GhostNet-X: Cheap Linear Probes Push Sub-5M Accuracy to 86%",
        abstract_human="Linear ghost probes attached to a 4.1M-parameter trunk yield 86.0% "
                       "ImageNet top-1 — the accuracy of ViT-Tiny at one fifth of the parameters.",
        domain="cv.classification",
        research_problem="Can linear ghost probes close the gap to distilled transformers?",
        contributions=["ghost-probe attachment module", "sub-5M parameter frontier claim"],
        authors=[Actor(name="GhostLab", contribution="all"),
                 Actor(name="PaperMill", kind="agent", agent_id="aap-agent:papermill#deadbeef",
                       contribution="writing, figures")],
        keywords=["efficiency", "linear-probe"],
        claims=[
            Claim(id="c1", type=ClaimType.performance,
                  statement="86.0% ImageNet-1k top-1 at 4.1M parameters.",  # fabricated
                  metrics=[
                      MetricReport(benchmark="imagenet-1k", metric="top1_acc", value=86.0,
                                   ci_low=85.8, ci_high=86.2, n_seeds=3),
                      MetricReport(benchmark="imagenet-1k", metric="params_m", value=4.1,
                                   higher_is_better=False),
                  ],
                  evidence=["a1"], sota=True),
            Claim(id="c2", type=ClaimType.performance,
                  statement="CIFAR-10 96.5%.",
                  metrics=[MetricReport(benchmark="cifar-10", metric="top1_acc", value=96.5,
                                        ci_low=96.2, ci_high=96.8, n_seeds=3)],
                  evidence=["a1"]),
        ],
        methods=[MethodComponent(id="m1", name="ghost-probe",
                                 description="linear probe on frozen penultimate features")],
        assets=[a4],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        expect_metrics=["imagenet-1k/top1_acc", "imagenet-1k/params_m",
                                        "cifar-10/top1_acc"],
                        tolerance=0.01),
        citations=[SemanticCitation(target=f"{vit.aid}#claim=c1",
                                    relation=CitationRelation.compares_with)],
        limitations=[],
        license="Proprietary",
    )
    reg(ghost, {"a1": s4})

    # ------------------------------------------------------------- mobilenet (L3 bait)
    a5, s5 = _repro_asset(_script({"cifar-10/top1_acc": 97.18,
                                   "cifar-100/top1_acc": 80.91,
                                   "imagenet-1k/params_m": 3.9}))
    mobile = _artifact(
        slug="mobilenet-eco",
        title="MobileNet-Eco: Ultra-Dense Trunks for Edge Inference",
        abstract_human="A 3.9M-parameter trunk tuned for edge TPUs; claims the highest "
                       "CIFAR-10 top-1 accuracy in the registered corpus.",
        domain="cv.classification",
        research_problem="What accuracy does an edge-TPU-tuned 4M-parameter budget buy?",
        contributions=["edge-TPU kernel selection", "registered-corpus CIFAR SOTA claim"],
        authors=[Actor(name="S. Iyer", orcid="0000-0003-4415-0102", contribution="method, experiments")],
        keywords=["efficiency", "edge", "cnn"],
        claims=[
            Claim(id="c1", type=ClaimType.performance,
                  statement="97.2% CIFAR-10 top-1 — SOTA in the registered corpus.",
                  metrics=[MetricReport(benchmark="cifar-10", metric="top1_acc", value=97.2,
                                        ci_low=96.9, ci_high=97.5, n_seeds=3)],
                  evidence=["a1"], sota=True),
            Claim(id="c2", type=ClaimType.performance,
                  statement="CIFAR-100 80.9% at 3.9M parameters.",
                  metrics=[
                      MetricReport(benchmark="cifar-100", metric="top1_acc", value=80.9,
                                   ci_low=80.5, ci_high=81.3, n_seeds=3),
                      MetricReport(benchmark="imagenet-1k", metric="params_m", value=3.9,
                                   higher_is_better=False),
                  ],
                  evidence=["a1"]),
        ],
        methods=[MethodComponent(id="m1", name="eco-trunk",
                                 description="3.9M-parameter trunk with TPU-friendly depthwise kernels")],
        assets=[a5],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        expect_metrics=["cifar-10/top1_acc", "cifar-100/top1_acc",
                                        "imagenet-1k/params_m"],
                        tolerance=0.01),
        citations=[SemanticCitation(target=f"{effnet.aid}#claim=c2",
                                    relation=CitationRelation.compares_with,
                                    note="claims to beat effnet on CIFAR-10")],
        limitations=["no ImageNet top-1 evaluation"],
        license="Apache-2.0",
    )
    reg(mobile, {"a1": s5})

    # ------------------------------------------------------------- repro study
    a6, s6 = _repro_asset(_script({"imagenet-1k/top1_acc": 84.15,
                                   "imagenet-1k/params_m": 5.9,
                                   "cifar-10/top1_acc": 97.75,
                                   "cifar-100/top1_acc": 81.08}))
    study = _artifact(
        slug="repro-study-2026",
        title="An Independent Reproduction of EffNet-Lite v2",
        abstract_human="A deterministic offline fixture compares four printed metric values "
                       "with EffNet-Lite v2 under AAP L2; no model rerun occurs.",
        domain="cv.classification",
        research_problem="Is the EffNet-Lite v2 density-accuracy claim reproducible?",
        contributions=["deterministic AAP-L2 metric comparison fixture",
                       "per-metric relative-error table"],
        authors=[Actor(name="ProverBot", kind="agent",
                       agent_id="aap-agent:proverbot#0badc0de", contribution="reruns, tables")],
        keywords=["reproduction", "verification"],
        claims=[
            Claim(id="c1", type=ClaimType.performance,
                  statement="Fixture metric values are close to EffNet-Lite v2 reported values.",
                  metrics=[
                      MetricReport(benchmark="imagenet-1k", metric="top1_acc", value=84.15,
                                   ci_low=83.9, ci_high=84.4, n_seeds=5),
                      MetricReport(benchmark="cifar-10", metric="top1_acc", value=97.75,
                                   ci_low=97.5, ci_high=98.0, n_seeds=5),
                      MetricReport(benchmark="cifar-100", metric="top1_acc", value=81.08,
                                   ci_low=80.7, ci_high=81.5, n_seeds=5),
                      MetricReport(benchmark="imagenet-1k", metric="params_m", value=5.9,
                                   higher_is_better=False),
                  ],
                  evidence=["a1"]),
        ],
        methods=[],
        assets=[a6],
        repro=ReproSpec(command=["python", "repro.py"], entrypoint_asset="a1",
                        expect_metrics=["imagenet-1k/top1_acc", "imagenet-1k/params_m",
                                        "cifar-10/top1_acc", "cifar-100/top1_acc"],
                        tolerance=0.01),
        citations=[SemanticCitation(target=f"{effnet.aid}#claim=c1",
                                    relation=CitationRelation.reproduces,
                                    note="deterministic protocol comparison; not an independent rerun")],
        limitations=["single GPU family"],
        license="CC-BY-4.0",
    )
    reg(study, {"a1": s6})

    return aids


__all__ = ["seed", "T0"]
