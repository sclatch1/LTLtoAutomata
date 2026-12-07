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
