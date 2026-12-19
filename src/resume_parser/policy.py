"""The blank-over-wrong policy, in one place.

Every parser builds its candidate fields and passes them through
:meth:`Policy.admit`. A field below the confidence floor is not emitted; it is
recorded as *withheld* with its value and evidence, and its source line stays
visible in the conservation report. The consumer sees an honest blank plus a
paper trail, instead of a plausible guess.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TypeVar

from .schema import Field, Withheld

T = TypeVar("T")


@dataclass(slots=True)
class Policy:
    min_confidence: float = 0.5
    withheld: list[Withheld] = field(default_factory=list)

    def admit(self, name: str, candidate: Field[T] | None, reason: str = "low_confidence") -> Field[T] | None:
        if candidate is None:
            return None
        if candidate.confidence >= self.min_confidence:
            return candidate
        self.withheld.append(
            Withheld(name, str(candidate.value), candidate.confidence, reason, candidate.evidence[0])
        )
        return None
