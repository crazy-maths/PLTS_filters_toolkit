"""Exceptions shared by the mathematical core."""

from typing import Iterable, List


class ValidationError(ValueError):
    """Raised when a mathematical object violates its definition.

    `errors` holds every violated condition, so a dialog can list them all
    instead of only the first one.
    """

    def __init__(self, errors: Iterable[str]):
        self.errors: List[str] = list(errors)
        super().__init__("\n".join(self.errors))


def raise_if(errors: List[str]) -> None:
    if errors:
        raise ValidationError(errors)
