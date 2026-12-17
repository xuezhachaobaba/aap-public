"""Inspect final PDFs and render pages before explicit publication."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import sys
import pymupdf

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
render = HERE / "render"
render.mkdir(exist_ok=True)
records = {}
for lang, stem in [("zh", "aap-paper-v7"), ("en", "aap-paper-v7-en")]:
    build = HERE / ("build-" + lang)
    pdf = build / (stem + ".pdf")
    assert pdf.read_bytes().startswith(b"%PDF-")
    log = (build / (stem + ".log")).read_text(errors="replace")
    aux = (build / (stem + ".aux")).read_text(errors="replace")
    pages = dict(re.findall(r"\\newlabel\{([^}]+)\}\{\{[^}]*\}\{([^}]+)\}", aux))
    source_digest = hashlib.sha256((REPO / "paper" / (stem + ".tex")).read_bytes()).hexdigest()
    compilation = json.loads((HERE / f"compile-{lang}.json").read_text())
    assert compilation["exit_code"] == 0 and compilation["source_sha256"] == source_digest, "PDF source changed after compilation"
    doc = pymupdf.open(pdf)
    record = {
        "source": str((REPO / "paper" / (stem + ".tex")).relative_to(REPO)),
        "source_sha256": hashlib.sha256((REPO / "paper" / (stem + ".tex")).read_bytes()).hexdigest(),
        "built_pdf": str(pdf.relative_to(REPO)),
        "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "bytes": pdf.stat().st_size,
        "pages": len(doc),
        "label_pages": pages,
        "undefined_citations_or_references": re.findall(r"[^\n]*(?:Citation|Reference)[^\n]*undefined[^\n]*|[^\n]*undefined (?:citations|references)[^\n]*", log, re.I),
        "overfull_boxes": re.findall(r"Overfull \\[hv]box[^\n]*", log),
        "missing_characters": re.findall(r"Missing character:[^\n]*", log),
        "empty_pages": [i + 1 for i, page in enumerate(doc) if not page.get_text().strip()],
        "replacement_character_pages": [i + 1 for i, page in enumerate(doc) if "\ufffd" in page.get_text()],
        "renders": [],
    }
    (HERE / (stem + "-text.txt")).write_text("\n\n".join(f"PAGE {i+1}\n" + page.get_text() for i, page in enumerate(doc)))
    targets = {1, len(doc)}
    for label, page in pages.items():
        if label.startswith(("fig:", "tab:", "sec:implementation", "sec:offline", "sec:negative", "sec:human", "sec:conclusion")) and page.isdigit():
            targets.add(int(page))
            if label in ("tab:claims", "tab:offline", "sec:conclusion"):
                targets.add(min(len(doc), int(page) + 1))
    for number in sorted(targets):
        path = render / f"{lang}-page-{number:02d}.png"
        doc[number - 1].get_pixmap(dpi=115, alpha=False).save(path)
        record["renders"].append(str(path.relative_to(REPO)))
    final = REPO / "paper" / (stem + ".pdf")
    if final.exists():
        previous = final.read_bytes()
        record["previous_pdf_sha256"] = hashlib.sha256(previous).hexdigest()
        record["previous_pdf_pages"] = len(pymupdf.open(stream=previous, filetype="pdf"))
    if "--publish" in sys.argv:
        assert not any(record[k] for k in ["undefined_citations_or_references", "missing_characters", "empty_pages", "replacement_character_pages"]), record
        assert not record["overfull_boxes"], record["overfull_boxes"]
        shutil.copyfile(pdf, final)
        assert hashlib.sha256(final.read_bytes()).hexdigest() == record["sha256"]
        record["published_pdf"] = str(final.relative_to(REPO))
    records[lang] = record
(HERE / "pdf-validation.json").write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n")
for lang, record in records.items():
    print(lang, json.dumps({k: record[k] for k in ["pages", "bytes", "label_pages", "overfull_boxes", "undefined_citations_or_references", "missing_characters", "empty_pages"]}, ensure_ascii=False))
