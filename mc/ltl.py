# Person 2 — David
# Notes for demo:
# - parse() handles precedence and right-associative -> and U.
# - basic() rewrites F, G, |, ->, <-> and false to core LTL.
# - gnba() builds elementary sets from closure(phi); gpvw() builds the GPVW tableau.
# - Each positive Until formula adds one acceptance set so it cannot wait forever.

"""LTL parser, elementary-set GNBA (chapter 5) and GPVW tableau."""

import itertools
import re
from collections import deque
from dataclasses import dataclass

from .structures import AP, And, Formula, GNBA, Letter, Next, Not, TrueF, Until


@dataclass(frozen=True)
class _FalseF:
    pass


@dataclass(frozen=True)
class _Or:
    f: object
    g: object


@dataclass(frozen=True)
class _Release:
    f: object
    g: object


@dataclass(frozen=True)
class Syntax:
    token: str
    children: tuple["Syntax", ...] = ()


def parse(text: str) -> Syntax:
    """Parse LTL formula by precedence. -> and U associate to the right."""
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
    """Complement formula, cancelling double negation."""
    return f.f if isinstance(f, Not) else Not(f)


def format_formula(f: object) -> str:
    """Format a basic or NNF formula back to readable infix string."""
    if isinstance(f, TrueF):
        return "true"
    if isinstance(f, _FalseF):
        return "false"
    if isinstance(f, AP):
        return f.name
    if isinstance(f, Not):
        return "false" if isinstance(f.f, TrueF) else f"!{format_formula(f.f)}"
    if isinstance(f, And):
        return f"({format_formula(f.f)} & {format_formula(f.g)})"
    if isinstance(f, _Or):
        return f"({format_formula(f.f)} | {format_formula(f.g)})"
    if isinstance(f, Next):
        return f"X {format_formula(f.f)}"
    if isinstance(f, Until):
        return f"({format_formula(f.f)} U {format_formula(f.g)})"
    if isinstance(f, _Release):
        return f"({format_formula(f.f)} R {format_formula(f.g)})"
    raise TypeError(f"Unsupported formula node: {f!r}")


def formula_key(f: object) -> tuple[int, int, str, str]:
    """Stable sort key putting positive and shorter formulas first."""
    text = format_formula(f)
    return (1 if isinstance(f, Not) else 0, len(text), text, type(f).__name__)


def elementary_key(b: frozenset) -> tuple[tuple[int, int, str, str], ...]:
    """Stable sort key for an elementary set."""
    return tuple(formula_key(f) for f in sorted(b, key=formula_key))


def format_elementary(b: frozenset) -> str:
    """Format an elementary set without redundant 'true'."""
    items = [format_formula(f) for f in sorted(b, key=formula_key) if not isinstance(f, TrueF)]
    return ", ".join(items) if items else "true"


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
    """Return immediate subformulas of a basic LTL node."""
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
    """Build consistent elementary sets bottom-up, optionally fixing observed letters."""
    order: list[Formula] = []

    def visit(f: Formula) -> None:
        if f in order:
            return
        for child in children(f):
            visit(child)
        order.append(f)

    for f in sorted(forms, key=formula_key):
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
                    choices = [False, True]
                for val in choices:
                    extended.append(b | {f} if val else b)
            partial = extended
        result.update(frozenset(b) for b in partial)
    return result


def gnba(phi: Formula, letters: set[Letter] | None = None) -> GNBA:
    """Build GNBA from elementary sets of closure(phi) (chapter 5)."""
    forms = closure(phi)
    atoms = sorted((f for f in forms if isinstance(f, AP)), key=formula_key)
    ap = frozenset(f.name for f in atoms)
    if letters is not None:
        letters = {lt & ap for lt in letters}
    states = elementary(forms, letters)
    initial = {b for b in states if phi in b}
    untils = sorted((f for f in forms if isinstance(f, Until)), key=formula_key)
    nexts = sorted((f for f in forms if isinstance(f, Next)), key=formula_key)
    accept = [{b for b in states if u not in b or u.g in b} for u in untils]

    # Group targets by truth values of Next-children and Until formulas.
    groups: dict[tuple[bool, ...], set[frozenset[Formula]]] = {}
    for target in states:
        key = tuple(x.f in target for x in nexts) + tuple(u in target for u in untils)
        groups.setdefault(key, set()).add(target)

    trans = {}
    for b in states:
        letter = frozenset(a.name for a in atoms if a in b)
        succs = set()
        for key, targets in groups.items():
            if any((x in b) != key[i] for i, x in enumerate(nexts)):
                continue
            if all((u in b) == (u.g in b or (u.f in b and key[i]))
                   for i, u in enumerate(untils, start=len(nexts))):
                succs.update(targets)
        if succs:
            trans[b, letter] = succs
    return GNBA(states, initial, trans, accept, ap)


def explain_ltl(phi: Formula, letters: set[Letter] | None = None, *,
                max_rows: int | None = 32) -> str:
    """Format closure, elementary sets and acceptance sets for demos and slides."""
    forms = sorted(closure(phi), key=formula_key)
    atoms = sorted((f for f in forms if isinstance(f, AP)), key=formula_key)
    untils = sorted((f for f in forms if isinstance(f, Until)), key=formula_key)
    graph = gnba(phi, letters)
    ordered = sorted(graph.states, key=elementary_key)
    index = {b: i for i, b in enumerate(ordered)}

    lines = [
        f"Basic LTL: {format_formula(phi)}",
        f"Closure ({len(forms)}): {', '.join(format_formula(f) for f in forms)}",
        f"Elementary sets ({len(ordered)}):",
    ]
    shown = ordered if max_rows is None else ordered[:max_rows]
    for b in shown:
        mark = "*" if b in graph.init else " "
        lt = sorted(a.name for a in atoms if a in b)
        lt_str = "{" + ", ".join(lt) + "}" if lt else "{}"
        acc = [f"F{j}" for j, goal in enumerate(graph.accept) if b in goal]
        lines.append(f"  q{index[b]:<2} [{mark}] letter={lt_str:<14} accept=[{', '.join(acc)}]  {{{format_elementary(b)}}}")
    if len(ordered) > len(shown):
        lines.append(f"  ... ({len(ordered) - len(shown)} more elementary sets omitted)")

    lines.append(f"Acceptance sets ({len(untils)}):")
    if not untils:
        lines.append("  (none: all states accept)")
    else:
        for j, u in enumerate(untils):
            ids = [f"q{index[b]}" for b in ordered if b in graph.accept[j]]
            if max_rows is not None and len(ids) > max_rows:
                text = f"{', '.join(ids[:max_rows])}, ... ({len(ids)} total)"
            else:
                text = ", ".join(ids)
            lines.append(f"  F{j} for {format_formula(u)}: {{{text}}}")
    return "\n".join(lines)


def syntax_atoms(tree: Syntax) -> frozenset[str]:
    """Collect atomic proposition names from a parsed syntax tree."""
    if not tree.children:
        return frozenset() if tree.token in ("true", "false") else frozenset({tree.token})
    atoms: set[str] = set()
    for child in tree.children:
        atoms.update(syntax_atoms(child))
    return frozenset(atoms)


def eval_state_syntax(tree: Syntax, letter: Letter) -> bool:
    """Evaluate a propositional state formula against one state label."""
    op = tree.token
    if not tree.children:
        return True if op == "true" else False if op == "false" else op in letter
    if op in ("X", "F", "G", "U"):
        raise ValueError(f"Temporal operator {op!r} is not allowed inside a state invariant")
    if op == "!":
        return not eval_state_syntax(tree.children[0], letter)
    left = eval_state_syntax(tree.children[0], letter)
    right = eval_state_syntax(tree.children[1], letter)
    ops = {"&": left and right, "|": left or right, "->": (not left) or right, "<->": left == right}
    if op in ops:
        return ops[op]
    raise ValueError(f"Unknown operator {op}")


def _nnf(f: object, neg: bool = False) -> object:
    """Push negations down to atoms using De Morgan and Until/Release duality."""
    if isinstance(f, TrueF):
        return _FalseF() if neg else TrueF()
    if isinstance(f, AP):
        return Not(f) if neg else f
    if isinstance(f, Not):
        return _nnf(f.f, not neg)
    if isinstance(f, Next):
        return Next(_nnf(f.f, neg))
    if isinstance(f, And):
        op = _Or if neg else And
        return op(_nnf(f.f, neg), _nnf(f.g, neg))
    if isinstance(f, Until):
        op = _Release if neg else Until
        return op(_nnf(f.f, neg), _nnf(f.g, neg))
    raise TypeError(f"Unsupported formula node: {f!r}")


def _collect_nnf(root: object) -> tuple[frozenset[str], list[Until]]:
    seen = set()
    stack = [root]
    atoms: set[str] = set()
    untils: set[Until] = set()
    while stack:
        node = stack.pop()
        if node in seen:
            continue
        seen.add(node)
        if isinstance(node, AP):
            atoms.add(node.name)
        elif isinstance(node, Until):
            untils.add(node)
            stack.extend((node.f, node.g))
        elif isinstance(node, (And, _Or, _Release)):
            stack.extend((node.f, node.g))
        elif isinstance(node, (Next, Not)):
            stack.append(node.f)
    return frozenset(atoms), sorted(untils, key=formula_key)


def gpvw(phi: Formula, letters: set[Letter] | None = None) -> GNBA:
    """Build GNBA using the GPVW (1995) on-the-fly tableau translation."""
    nnf_phi = _nnf(phi)
    ap, untils = _collect_nnf(nnf_phi)

    if letters is not None:
        alphabet = sorted({lt & ap for lt in letters}, key=lambda lt: (len(lt), sorted(lt)))
    else:
        names = sorted(ap)
        alphabet = [
            frozenset(comb)
            for size in range(len(names) + 1)
            for comb in itertools.combinations(names, size)
        ]

    memo: dict[tuple, frozenset] = {}
    expanded_seeds: set[frozenset] = set()
    work: deque[frozenset] = deque()

    def expand(new: frozenset, old: frozenset, nxt: frozenset) -> frozenset:
        key = (new, old, nxt)
        if key in memo:
            return memo[key]
        if not new:
            node = (old, nxt)
            if nxt not in expanded_seeds:
                expanded_seeds.add(nxt)
                work.append(nxt)
            memo[key] = frozenset((node,))
            return memo[key]

        psi = min(new, key=formula_key)
        rest = new - {psi}

        if isinstance(psi, _FalseF):
            res: frozenset = frozenset()
        elif isinstance(psi, TrueF):
            res = expand(rest, old | {psi}, nxt)
        elif isinstance(psi, AP):
            res = frozenset() if Not(psi) in old else expand(rest, old | {psi}, nxt)
        elif isinstance(psi, Not) and isinstance(psi.f, AP):
            res = frozenset() if psi.f in old else expand(rest, old | {psi}, nxt)
        elif isinstance(psi, And):
            res = expand(rest | ({psi.f, psi.g} - old), old | {psi}, nxt)
        elif isinstance(psi, Next):
            res = expand(rest, old | {psi}, nxt | {psi.f})
        elif isinstance(psi, _Or):
            res = expand(rest | ({psi.f} - old), old | {psi}, nxt) | expand(rest | ({psi.g} - old), old | {psi}, nxt)
        elif isinstance(psi, Until):
            # Branch 1: postpone Until to next step; Branch 2: fulfill right side now.
            res = expand(rest | ({psi.f} - old), old | {psi}, nxt | {psi}) | expand(rest | ({psi.g} - old), old | {psi}, nxt)
        elif isinstance(psi, _Release):
            res = expand(rest | ({psi.g} - old), old | {psi}, nxt | {psi}) | expand(rest | ({psi.f, psi.g} - old), old | {psi}, nxt)
        else:
            raise TypeError(f"Unexpected NNF node: {psi!r}")

        memo[key] = res
        return res

    initial = set(expand(frozenset({nnf_phi}), frozenset(), frozenset()))
    seed_targets: dict[frozenset, frozenset] = {}
    while work:
        seed = work.popleft()
        seed_targets[seed] = expand(seed, frozenset(), frozenset())

    states = set(initial)
    for targets in seed_targets.values():
        states.update(targets)

    accept = [{node for node in states if u not in node[0] or u.g in node[0]} for u in untils]
    trans = {}
    for node in states:
        old, nxt = node
        targets = seed_targets.get(nxt, frozenset())
        if not targets:
            continue
        pos = {f.name for f in old if isinstance(f, AP)}
        neg = {f.f.name for f in old if isinstance(f, Not) and isinstance(f.f, AP)}
        for letter in alphabet:
            if pos <= letter and neg.isdisjoint(letter):
                trans[node, letter] = set(targets)

    return GNBA(states, initial, trans, accept, ap)
