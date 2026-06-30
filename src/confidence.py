"""
Confidence scoring.

Policy (explainable, deterministic):
- Each source has a base reliability weight (schema.SOURCE_WEIGHTS).
- A field's confidence = the weight of the source that "won" that field,
  boosted if multiple sources agree on the same normalized value, and
  reduced if sources actively conflict (we still pick a winner, but the
  conflict is recorded and reflected in confidence).
- overall_confidence = mean of all populated field confidences.

Wrong-but-confident is worse than honestly-empty, so we never inflate
confidence for a field that came from a single weak source.
"""

from src.schema import SOURCE_WEIGHTS

AGREEMENT_BONUS = 0.08
CONFLICT_PENALTY = 0.15
MAX_CONFIDENCE = 0.99


def base_weight(source):
    return SOURCE_WEIGHTS.get(source, 0.4)


def score_field(winning_source, agreeing_sources_count, had_conflict):
    score = base_weight(winning_source)
    if agreeing_sources_count > 1:
        score += AGREEMENT_BONUS * (agreeing_sources_count - 1)
    if had_conflict:
        score -= CONFLICT_PENALTY
    return round(max(0.05, min(MAX_CONFIDENCE, score)), 3)
