"""External corpus ingestion (analysis-mode evidence from third-party archives).

The builders here convert structured third-party archives — currently the
Papers with Code evaluation-tables dump (CC-BY-SA, mirrored on Hugging Face)
— into AAP envelopes registered as ``external-evidence``: reported numbers
stay comparable at L3, but without reproduction contracts they can never
become "verified" (L1 warns, L2 escalates to humans).
"""

from .pwc import build_pwc_corpus, infer_direction, iter_leaderboard_rows, slugify

__all__ = ["build_pwc_corpus", "infer_direction", "iter_leaderboard_rows", "slugify"]
