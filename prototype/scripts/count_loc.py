"""Report module sizes for the reference-implementation tables in the paper.

Prints total and non-blank line counts for the module groups used in the
paper's implementation table, so the published numbers can never drift from
the code.

Usage:  python scripts/count_loc.py
"""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "aap"

GROUPS: list[tuple[str, list[Path]]] = [
    ("ids.py + models/", sorted([SRC / "ids.py", *sorted((SRC / "models").glob("*.py"))])),
    ("registry.py + search.py", [SRC / "registry.py", SRC / "search.py"]),
    ("prompts.py", [SRC / "prompts.py"]),
    ("verify/", sorted((SRC / "verify").glob("*.py"))),
    ("trust/", sorted((SRC / "trust").glob("*.py"))),
    ("citation/", sorted((SRC / "citation").glob("*.py"))),
    ("collab/", sorted((SRC / "collab").glob("*.py"))),
    ("corpus/", sorted((SRC / "corpus").glob("*.py"))),
    ("server/ + cli.py", [*sorted((SRC / "server").glob("*.py")), SRC / "cli.py"]),
    ("demo/", sorted((SRC / "demo").glob("*.py"))),
    ("scripts/ (analysis)", sorted((SRC.parents[1] / "scripts").glob("*.py"))),
]


def count(paths: list[Path]) -> tuple[int, int]:
    total = nblank = 0
    for p in paths:
        lines = p.read_text().splitlines()
        total += len(lines)
        nblank += sum(1 for ln in lines if ln.strip())
    return total, nblank


def main() -> None:
    print(f"{'module group':<26}{'lines':>8}{'non-blank':>11}")
    print("-" * 45)
    grand = grand_nb = 0
    for name, paths in GROUPS:
        total, nblank = count(paths)
        grand += total
        grand_nb += nblank
        print(f"{name:<26}{total:>8}{nblank:>11}")
    print("-" * 45)
    print(f"{'total':<26}{grand:>8}{grand_nb:>11}")

    tests = sorted((SRC.parents[1] / "tests").glob("test_*.py"))
    n_tests = sum(p.read_text().count("def test_") for p in tests)
    print(f"\ntest files: {len(tests)}   test functions: {n_tests}")


if __name__ == "__main__":
    main()
