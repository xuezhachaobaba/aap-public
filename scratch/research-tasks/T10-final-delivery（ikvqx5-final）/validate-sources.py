"""Check paired sources, archived-data geometry, links, and historical integrity."""
from pathlib import Path
import hashlib
import json
import re
import subprocess

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
texts = {lang: (REPO / "paper" / name).read_text() for lang, name in [("zh", "aap-paper-v7.tex"), ("en", "aap-paper-v7-en.tex")]}
bibkeys = set(re.findall(r"@\w+\{([^,]+),", (REPO / "paper/aap-paper-v7-background-sources.bib").read_text()))
records = {}
for lang, text in texts.items():
    labels = re.findall(r"\\label\{([^}]+)\}", text)
    links = sorted(set(re.findall(r"\\localref\{([^}]+)\}", text)))
    citations = sorted({key for group in re.findall(r"\\cite\{([^}]+)\}", text) for key in group.split(",")})
    records[lang] = {
        "source_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "section_labels": re.findall(r"\\section\{[^}]+\}\\label\{([^}]+)\}", text),
        "subsection_labels": re.findall(r"\\subsection\{[^}]+\}\\label\{([^}]+)\}", text),
        "labels": labels,
        "citations": citations,
        "links": links,
        "claims": re.findall(r"^C(\d+) &", text, re.M),
        "missing_links": [p for p in links if not (REPO / p).is_file()],
        "unknown_citations": sorted(set(citations) - bibkeys),
        "unresolved_labels": sorted(set(re.findall(r"\\(?:ref|eqref)\{([^}]+)\}", text)) - set(labels)),
        "duplicate_labels": sorted({p for p in labels if labels.count(p) > 1}),
        "unfinished_placeholders": re.findall(r"\\pending|待\s*T10|留待\s*T10|(?:pending|awaiting|left for)\s+T10", text, re.I),
    }
paired = {key: records["zh"][key] == records["en"][key] for key in ["section_labels", "subsection_labels", "labels", "citations", "links", "claims"]}
figure_checks = {}
for name in ["scale-fig", "temporal-fig"]:
    paths = [REPO / "paper/figs/v7" / (name + suffix + ".tex") for suffix in ["", "-en"]]
    # Replace only node text. All paths, positions, widths, legends and axes remain.
    geometry = lambda text: [line.rsplit(" {", 1)[0] + " {};" if "\\node" in line else line for line in text.splitlines()]
    shared = geometry(paths[0].read_text()) == geometry(paths[1].read_text())
    old = subprocess.check_output(["git", "show", "HEAD:paper/figs/" + name + ".tex"], cwd=REPO, text=True)
    draws = lambda text: [line.strip() for line in text.splitlines() if "\\draw" in line]
    unchanged_data = draws(old) == draws(paths[0].read_text())
    figure_checks[name] = {"same_bilingual_geometry": shared, "unchanged_archived_data_draws": unchanged_data, "files": {str(p.relative_to(REPO)): sha(p) for p in paths}}
base = json.loads((HERE / "baseline.json").read_text())
protected = [n for n in base["tracked_sha256"] if n.startswith(("spec/", "prototype/src/", "prototype/tests/", "prototype/demos/", "prototype/archive/", "paper/archive/")) or (n.startswith("paper/aap-paper-v") and not n.startswith("paper/aap-paper-v7")) or (n.startswith("paper/figs/") and not n.startswith("paper/figs/v7/"))]
changed = [n for n in protected if not (REPO / n).is_file() or sha(REPO / n) != base["tracked_sha256"][n]]
source_validation = json.loads((HERE / "source-validation.json").read_text())
checks = json.loads((HERE / "checks.json").read_text())
result = {"sources": records, "paired": paired, "figures": figure_checks, "protected_files_count": len(protected), "changed_protected_files": changed, "T08_source_manifest_applicable": source_validation["all_match"], "full_regression_exit_code": checks["exit_code"], "figure_generator_tested_sha_matches": sha(REPO / "prototype/scripts/gen_paper_figures.py") == checks["figure_generator_sha256"], "archive_inputs_sha256": {"prototype/demos/" + n: sha(REPO / "prototype/demos" / n) for n in ["pwc-studies-v1.json", "pwc-experiment-v1.json", "scale-benchmark-v1.json", "controlled-study-v1.json", "controlled-study-validation-v1.json", "legacy-evidence-audit-v1.json"]}}
(HERE / "source-consistency.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
assert all(paired.values()), paired
for record in records.values():
    for key in ["missing_links", "unknown_citations", "unresolved_labels", "duplicate_labels", "unfinished_placeholders"]:
        assert not record[key], (key, record[key])
    assert record["claims"] == [str(i) for i in range(1, 13)]
assert not changed, changed
assert source_validation["all_match"]
assert checks["exit_code"] == 0
assert result["figure_generator_tested_sha_matches"]
assert all(all(r[k] for k in ["same_bilingual_geometry", "unchanged_archived_data_draws"]) for r in figure_checks.values()), figure_checks
print(json.dumps({"paired": paired, "figures": figure_checks, "protected_files": len(protected)}, ensure_ascii=False, indent=2))
