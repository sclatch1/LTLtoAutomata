# Person 2 — David
# What to be ready to explain
# Parse a formula by hand. Explain precedence, associativity and the syntax tree.
# Rewrite F, G, implication, equivalence and disjunction using basic LTL.
# Build the closure and explain how elementary sets enforce local consistency.
# Derive the GNBA initial states, input letters and next/until transition rules.
# Explain why each until needs an acceptance set to prevent endless postponement.
# Use Exercises 5.17 and 5.18 to explain the counts and accepted words.
# Discuss exponential growth and why restricting letters to model labels is safe.

"""LTL syntax and the elementary-set construction (chapter 5)."""

import re
from dataclasses import dataclass

from .structures import AP, And, Formula, GNBA, Letter, Next, Not, TrueF, Until


@dataclass(frozen=True)
class Syntax:
    token: str
    children: tuple["Syntax", ...] = ()


def parse(text: str) -> Syntax:
    """Parse LTL by precedence. Implication and until associate to the right."""
    tokens = re.findall(r"<->|->|[A-Za-z_]\w*|\S", text)
    precedence = {"<->": 1, "->": 2, "|": 3, "&": 4, "U": 5}
    pos = 0

    def expression(minimum: int) -> Syntax:
        nonlocal pos
        if pos == len(tokens):
            raise ValueError("Expected a formula")
        token = tokens[pos]
        pos += 1
        if token == "(":
            left = expression(1)
            if pos == len(tokens) or tokens[pos] != ")":
                raise ValueError("Missing closing parenthesis")
            pos += 1
        elif token in ("!", "X", "F", "G"):
            left = Syntax(token, (expression(6),))
        elif token.isidentifier() and token != "U":
            left = Syntax(token)
        else:
            raise ValueError(f"Unexpected token {token}")

        while pos < len(tokens) and precedence.get(tokens[pos], 0) >= minimum:
            op = tokens[pos]
            pos += 1
            level = precedence[op]
            right = expression(level if op in ("->", "U") else level + 1)
            left = Syntax(op, (left, right))
        return left

    result = expression(1)
    if pos != len(tokens):
        raise ValueError(f"Unexpected token {tokens[pos]}")
    return result


def negate(f: Formula) -> Formula:
    """Take the complementary formula, cancelling double negation."""
    return f.f if isinstance(f, Not) else Not(f)


def basic(tree: Syntax) -> Formula:
    """Rewrite derived operators to basic LTL (chapter 5)."""
    op = tree.token
    if not tree.children:
        if op == "true":
            return TrueF()
        if op == "false":
            return Not(TrueF())
        return AP(op)
    f = basic(tree.children[0])
    if op == "!":
        return negate(f)
    if op == "X":
        return Next(f)
    if op == "F":
        return Until(TrueF(), f)
    if op == "G":
        return Not(Until(TrueF(), negate(f)))
    g = basic(tree.children[1])
    if op == "&":
        return And(f, g)
    if op == "U":
        return Until(f, g)
    if op == "|":
        return Not(And(negate(f), negate(g)))
    if op == "->":
        return Not(And(f, negate(g)))
    if op == "<->":
        return And(Not(And(f, negate(g))), Not(And(g, negate(f))))
    raise ValueError(f"Unknown operator {op}")


def children(f: Formula) -> tuple[Formula, ...]:
    """Immediate subformulas in basic LTL."""
    if isinstance(f, (And, Until)):
        return (f.f, f.g)
    if isinstance(f, (Next, Not)):
        return (f.f,)
    return ()


def closure(phi: Formula) -> set[Formula]:
    """Collect all subformulas and their complements (chapter 5)."""
    forms = {phi, negate(phi)}
    for child in children(phi):
        forms.update(closure(child))
    return forms


def elementary(forms: set[Formula], letters: set[Letter] | None = None) -> set[frozenset[Formula]]:
    """Build consistent sets from children upwards, optionally fixing observed letters."""
    # Explicit Not nodes are evaluated from their child, including an outer
    # double negation introduced when checking a property.
    order: list[Formula] = []

    def visit(f: Formula) -> None:
        if f in order:
            return
        for child in children(f):
            visit(child)
        order.append(f)

    for f in forms:
        visit(f)

    result = set()
    for letter in [None] if letters is None else letters:
        partial: list[set[Formula]] = [set()]
        for f in order:
            extended = []
            for b in partial:
                if isinstance(f, TrueF):
                    choices = [True]
                elif isinstance(f, AP) and letter is not None:
                    choices = [f.name in letter]
                elif isinstance(f, Not):
                    choices = [f.f not in b]
                elif isinstance(f, And):
                    choices = [f.f in b and f.g in b]
                elif isinstance(f, Until) and f.g in b:
                    choices = [True]
                elif isinstance(f, Until) and f.f not in b:
                    choices = [False]
                else:
                    # Free atom, next formula, or until awaiting a future answer.
                    choices = [False, True]
                for value in choices:
                    extended.append(b | {f} if value else b)
            partial = extended
        result.update(frozenset(b) for b in partial)
    return result


def gnba(phi: Formula, letters: set[Letter] | None = None) -> GNBA:
    """Build the elementary-set GNBA, with one acceptance set per until (chapter 5)."""
    forms = closure(phi)
    atoms = [f for f in forms if isinstance(f, AP)]
    ap = frozenset(f.name for f in atoms)
    if letters is not None:
        letters = {letter & ap for letter in letters}
    states = elementary(forms, letters)
    initial = {b for b in states if phi in b}
    untils = [f for f in forms if isinstance(f, Until)]
    nexts = [f for f in forms if isinstance(f, Next)]
    accept = [{b for b in states if u not in b or u.g in b} for u in untils]

    # Group targets by the only truth values the transition rules inspect.
    groups = {}
    for target in states:
        key = tuple(x.f in target for x in nexts) + tuple(u in target for u in untils)
        groups.setdefault(key, set()).add(target)

    trans = {}
    for b in states:
        letter = frozenset(a.name for a in atoms if a in b)
        successors = set()
        for key, targets in groups.items():
            if any((x in b) != key[i] for i, x in enumerate(nexts)):
                continue
            # u holds now iff its goal holds now, or its left side holds
            # now and u holds at the next position.
            if all((u in b) == (u.g in b or (u.f in b and key[i]))
                   for i, u in enumerate(untils, start=len(nexts))):
                successors.update(targets)
        if successors:
            trans[b, letter] = successors
    return GNBA(states, initial, trans, accept, ap)
