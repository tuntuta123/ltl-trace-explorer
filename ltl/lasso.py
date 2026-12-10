"""Finite representations of infinite ultimately periodic traces."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Lasso:
    """Represent an infinite word as prefix followed by an endlessly repeating loop.

    Each position is a frozenset of atomic propositions that are true there.
    Atomic propositions absent from that set are false.
    """

    prefix: tuple[frozenset[str], ...]
    loop: tuple[frozenset[str], ...]

    def __post_init__(self) -> None:
        if not isinstance(self.prefix, tuple) or not isinstance(self.loop, tuple):
            raise TypeError("prefix and loop must be tuples")
        if not self.loop:
            raise ValueError("a lasso must have a nonempty repeating loop")
        for valuation in self.prefix + self.loop:
            if not isinstance(valuation, frozenset):
                raise TypeError("each valuation must be a frozenset of proposition names")
            if any(not isinstance(p, str) for p in valuation):
                raise TypeError("atomic proposition names must be strings")

    @property
    def loop_start(self) -> int:
        return len(self.prefix)

    @property
    def states(self) -> tuple[frozenset[str], ...]:
        return self.prefix + self.loop

    @property
    def length(self) -> int:
        return len(self.prefix) + len(self.loop)

    def next_index(self, index: int) -> int:
        """Successor in the finite graph representing the infinite word."""
        if not 0 <= index < self.length:
            raise IndexError("lasso position out of range")
        return self.loop_start if index == self.length - 1 else index + 1

    def __str__(self) -> str:
        """Readable notation, e.g. ``{p}, {} · ({}, {q})^ω``."""

        def show(valuation: frozenset[str]) -> str:
            return "{" + ", ".join(sorted(valuation)) + "}"

        loop = "(" + ", ".join(show(v) for v in self.loop) + ")^ω"
        if not self.prefix:
            return loop
        return ", ".join(show(v) for v in self.prefix) + " · " + loop
