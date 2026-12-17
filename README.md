# AAP — Academic Agent Protocol

AAP is a domain protocol for native scholarly communication involving personal research agents. It defines a structured, author-confirmed artifact envelope, four conservative checking layers (L1–L4), and separated decisions for attention, execution authorization, data access, private reporting, selective disclosure, and human attestation. Humans retain final discretion over problem posing, value judgment, and research direction; agents carry verification, comparison, and engineering execution within explicitly authorized scope.

This repository accompanies the preprint:

> **Personal research agents in scholarly communication: a vision and the AAP domain protocol**  
> Zhu Chao, Lin Sun, Zengwei Zheng, Zhengzhe Xiang  
> School of Computer and Computing Science, Hangzhou City University, Hangzhou 310025, China  
> Corresponding author: xiangzz@hzcu.edu.cn

The work studies protocol-level control semantics and evidence-flow mechanisms under controlled conditions. Real researcher benefit, cross-platform interoperability, production-grade security isolation, and multi-party identity governance remain open questions; see the paper for the exact scope of each claim.

## Repository layout

| Path | Contents |
|---|---|
| [`spec/AAP-Spec-v1.7.md`](spec/AAP-Spec-v1.7.md) | Protocol specification (working draft), with exported JSON Schema under [`spec/schema/`](spec/schema/) |
| [`prototype/`](prototype/) | Python reference implementation v0.7.0, tests, experiment drivers, controlled-study documentation, synthetic materials, and formal experiment archives under [`prototype/demos/`](prototype/demos/README.md) |
| [`paper/v7.2/`](paper/v7.2/) | The bilingual v7.2 paper sources (Chinese and English) |
| [`paper/evidence/`](paper/evidence/) | Claim-to-evidence index and historical evidence audit for the paper |
| [`arxiv/v1-revision/`](arxiv/v1-revision/) | The English arXiv candidate manuscript (source, PDF, figure sources, and revision changelog) |
| [`GLOSSARY.md`](GLOSSARY.md) | Shared terminology and project conventions |
| [`人类实验操作手册.md`](人类实验操作手册.md) | Human-participant study protocol (design and materials; the study has not been run) |

## Quick start (reference implementation)

Requires Python ≥ 3.11. From `prototype/`:

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -e . --group dev
python -m pytest
```

On Windows, activate with `.venv\Scripts\activate`. The test suite includes semantic invariants such as conservative routing, prompt-injection isolation, finite retry budgets, and the rule that artifact reputation never enters L1–L3 routing.

Reruns can be directed to a fresh output location; experiment drivers default to `../scratch/work-runs/experiments/`, which is ignored by Git:

```bash
python scripts/run_controlled_study.py \
  --workspace ../scratch/controlled-study-run \
  --output ../scratch/work-runs/experiments/controlled-study-rerun.json
```

## Evidence archives

The formal experiment archives cited by the paper are in [`prototype/demos/`](prototype/demos/README.md), organized by topic (controlled study, corpus studies, performance benchmarks, temporal studies, verification workflows, attestation simulation, robustness, evidence audit, and agent pilots). Archive bytes are preserved as run; historical archives under an `archive/` directory are not part of this public snapshot.

## Scope of this snapshot

This public repository is a clean snapshot of the formal research materials. Internal working data, build caches, historical paper archives, release tarballs, and most process records are intentionally excluded. The paper's T10 acceptance record is included under [`scratch/research-tasks/T10-final-delivery（ikvqx5-final）/`](scratch/research-tasks/T10-final-delivery（ikvqx5-final）/README.md), because the manuscript's reproducibility appendix refers to it.

## License

Code, specification, and paper sources are released under the [MIT License](LICENSE).

Copyright (c) 2026 Zhu Chao, Lin Sun, Zengwei Zheng, Zhengzhe Xiang.

Some example artifact envelopes stored in experiment archives declare `Apache-2.0` in their data fields. Those values are experimental data content, not a license of this repository, and are preserved because they are covered by archive hashes.
