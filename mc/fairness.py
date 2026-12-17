# FILE: mc/fairness.py (Marina)
#
# This file implements Weak Fairness (also called Justice) at the LTL level
# (Principles of Model Checking, Chapter 5).
#
# Instead of changing the model checking search algorithm, we take any LTL
# property `phi` and wrap it as `fair -> phi`, where `fair` states that every
# process `0 .. count-1` is scheduled weakly fairly.

# Import from our LTL module:
# - Syntax: AST (Abstract Syntax Tree) node class for building LTL formulas,
#           e.g. Syntax("&", (left, right)) or Syntax("->", (lhs, rhs)).
# - parse:  parses an LTL string like "G F (!en_0 | last_0)" into a Syntax AST.
from .ltl import Syntax, parse


def weak_fairness(phi: Syntax, count: int) -> Syntax:
    """Require phi on weakly fair paths (chapter 5).

    FG enabled implies GF moved is equivalent to GF (!enabled or moved).
    The latter needs fewer until formulas after rewriting.
    """

    # STEP 1: Edge case — if there are 0 processes, there are no fairness
    # constraints to add, so return the original property `phi` unchanged.
    if count == 0:
        return phi

    # STEP 2: Build one weak-fairness LTL clause for each process i in {0, ..., count - 1}.
    # Atomic propositions exposed by the Transition System for process i:
    # - `en_i`   : true in states where process i is ENABLED (has at least one valid move).
    # - `last_i` : true in states reached immediately after process i was SCHEDULED (just moved).
    #
    # Formula meaning: "Infinitely often, either process i is NOT enabled, or it just moved."
    # This is logically equivalent to: (F G en_i) -> (G F last_i),
    # i.e., "If process i stays continuously enabled forever, it must move infinitely often."
    conditions = [parse(f"G F (!en_{i} | last_{i})") for i in range(count)]

    # STEP 3: Take the conjunction (logical AND) of all per-process fairness clauses:
    #   fair = cond_0 & cond_1 & ... & cond_{count-1}
    # Start the accumulator with process 0's condition...
    fair = conditions[0]

    # ...and fold every remaining process's condition into `fair` using the "&" AST node.
    for condition in conditions[1:]:
        fair = Syntax("&", (fair, condition))

    # STEP 4: Wrap the original property `phi` in an implication: `fair -> phi`.
    # A path satisfies `fair -> phi` iff whenever the path is weakly fair, it satisfies `phi`.
    # Unfair paths (where `fair` is false) make the implication vacuously true, so the model
    # checker ignores them as counterexamples.
    return Syntax("->", (fair, phi))
