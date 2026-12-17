"""Validate the exact staged deliverable, preserving the user's worktree."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
from urllib.parse import unquote

REPO = Path(__file__).resolve().parents[2]
TASK = REPO / "scratch/ikvqx5-final"
BASE = "3afea73446498cb3e44be0312720f6b5cd9198f2"
git = lambda *args: subprocess.check_output(["git", *args], cwd=REPO)
blob = lambda name: git("show", ":" + name)
sha = lambda data: hashlib.sha256(data).hexdigest()
assert git("rev-parse", "HEAD").decode().strip() == BASE
assert git("branch", "--show-current").decode().strip() == "main"
paths = git("diff", "--cached", "--name-only").decode().splitlines()
assert paths
allowed = {"AGENTS.md", "README.md", "prototype/README.md", "prototype/scripts/gen_paper_figures.py", "paper/aap-paper-v7.tex", "paper/aap-paper-v7-en.tex", "paper/aap-paper-v7.pdf", "paper/aap-paper-v7-en.pdf", "paper/aap-paper-v7-evidence-index.md"}
assert all(p in allowed or p.startswith(("paper/figs/v7/", "scratch/ikvqx5-final/")) for p in paths)
records = json.loads(blob("scratch/ikvqx5-final/pdf-validation.json"))
for lang, r in records.items():
    assert sha(blob(r["source"])) == r["source_sha256"]
    assert sha(blob(r["published_pdf"])) == r["sha256"]
    assert sha(blob(r["built_pdf"])) == r["sha256"]
    assert not any(r[k] for k in ["overfull_boxes", "undefined_citations_or_references", "missing_characters", "empty_pages", "replacement_character_pages"])
visual = json.loads(blob("scratch/ikvqx5-final/visual-review.json"))
for lang, pages in visual["images"].items():
    assert visual["pdf_sha256"][lang] == records[lang]["sha256"]
    for page, digest in pages.items():
        assert sha(blob(f"scratch/ikvqx5-final/render/{lang}-page-{page.zfill(2)}.png")) == digest
checks = json.loads(blob("scratch/ikvqx5-final/checks.json"))
assert checks["exit_code"] == 0
assert checks["pytest"]["tests"] == "243"
assert all(checks["pytest"][key] == "0" for key in ["errors", "failures", "skipped"])
assert sha(blob("prototype/scripts/gen_paper_figures.py")) == checks["figure_generator_sha256"]
source = json.loads(blob("scratch/ikvqx5-final/source-consistency.json"))
assert source["protected_files_count"] == 301 and not source["changed_protected_files"]
for lang, r in source["sources"].items():
    assert r["source_sha256"] == records[lang]["source_sha256"]
preservation = json.loads(blob("scratch/ikvqx5-final/user-change-preservation.json"))
assert sha(blob("AGENTS.md")) == preservation["staged_task_version_sha256"]
assert sha((REPO / "AGENTS.md").read_bytes()) == preservation["working_sha256"]
assert preservation["preserved"] and preservation["user_added_lines"] == 23
subprocess.run(["git", "diff", "--cached", "--check", "--", *[p for p in paths if p.endswith((".py", ".tex")) and "/build-" not in p], "AGENTS.md", "README.md", "prototype/README.md", "paper/aap-paper-v7-evidence-index.md", "scratch/ikvqx5-final/README.md", "scratch/ikvqx5-final/code-review.md"], cwd=REPO, check=True)
print(json.dumps({"branch": "main", "baseline": BASE, "task_paths": len(paths), "pdf_pages": {lang: r["pages"] for lang, r in records.items()}, "visual_images_verified": sum(len(p) for p in visual["images"].values()), "full_tests": 243, "preserved_user_added_lines": 23, "status": "passed"}, indent=2))
