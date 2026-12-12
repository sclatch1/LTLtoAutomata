# Person 5 — Marina
# What to be ready to explain
# Distinguish safety, liveness, weak fairness and strong fairness.
# Explain enabled versus scheduled using en_i and last_i.
# Derive GF (!en_i | last_i) from (FG en_i -> GF last_i).
# Explain why we check fairness -> property and demonstrate Peterson starvation.

from .ltl import Syntax, parse


def weak_fairness(phi: Syntax, count: int) -> Syntax:
    """Require phi on weakly fair paths (chapter 5).

    FG enabled implies GF moved is equivalent to GF (!enabled or moved).
    The latter needs fewer until formulas after rewriting.
    """
    if count == 0:
        return phi
    conditions = [parse(f"G F (!en_{i} | last_{i})") for i in range(count)]
    fair = conditions[0]
    for condition in conditions[1:]:
        fair = Syntax("&", (fair, condition))
    return Syntax("->", (fair, phi))
