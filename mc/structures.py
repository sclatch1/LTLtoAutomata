"""Shared types. Formulas and state keys must be hashable."""

from __future__ import annotations

from collections.abc import Hashable
from dataclasses import dataclass

Prop = str
Letter = frozenset[Prop]
State = Hashable


@dataclass
class TS:
    states: set[State]
    init: set[State]
    trans: dict[State, set[State]]
    label: dict[State, Letter]
    ap: frozenset[Prop]


@dataclass
class NBA:
    states: set[State]
    init: set[State]
    trans: dict[tuple[State, Letter], set[State]]
    accept: set[State]
    ap: frozenset[Prop]


@dataclass
class GNBA:
    states: set[State]
    init: set[State]
    trans: dict[tuple[State, Letter], set[State]]
    accept: list[set[State]]
    ap: frozenset[Prop]


@dataclass(frozen=True)
class TrueF:
    pass


@dataclass(frozen=True)
class AP:
    name: Prop


@dataclass(frozen=True)
class Not:
    f: Formula


@dataclass(frozen=True)
class And:
    f: Formula
    g: Formula


@dataclass(frozen=True)
class Next:
    f: Formula


@dataclass(frozen=True)
class Until:
    f: Formula
    g: Formula


Formula = TrueF | AP | Not | And | Next | Until
