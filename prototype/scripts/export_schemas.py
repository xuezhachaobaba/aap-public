"""Export normative JSON Schemas from the reference implementation's models.

Pydantic models are the single source of truth; this script regenerates the
schema attachments in spec/schema/ so they can never drift from the code.

Usage:  python scripts/export_schemas.py
"""

from __future__ import annotations

import json
from pathlib import Path

from aap.models import AgentIdentity, Artifact, Query, ReviewReport

SPEC_DIR = Path(__file__).resolve().parents[2] / "spec" / "schema"

TARGETS = {
    "aap-artifact.schema.json": (Artifact, "AAP Artifact Envelope (Layer 1)"),
    "aap-query.schema.json": (Query, "AAP Structured Query DSL (Layer 2)"),
    "aap-review.schema.json": (ReviewReport, "AAP Review Report (Layer 3)"),
    "aap-agent.schema.json": (AgentIdentity, "AAP Agent Identity (Layer 3)"),
}


def main() -> None:
    SPEC_DIR.mkdir(parents=True, exist_ok=True)
    for filename, (model, title) in TARGETS.items():
        schema = model.model_json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        schema["title"] = title
        schema["$id"] = f"https://aap.dev/schemas/v1/{filename}"
        path = SPEC_DIR / filename
        path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n")
        print(f"wrote {path} ({len(json.dumps(schema))} bytes)")


if __name__ == "__main__":
    main()
