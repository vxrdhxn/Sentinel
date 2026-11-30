"""Finding lifecycle rules and status transitions.

This module is the single source of truth for how a finding's status may
change. It operates purely on ``FindingStatus`` values and has no knowledge of
FastAPI, database sessions, scanners, risk scoring, or authorization.
"""

from collections.abc import Mapping
from types import MappingProxyType

from pydantic import BaseModel, ConfigDict

from backend.app.models.finding import FindingStatus

ALLOWED_TRANSITIONS: Mapping[FindingStatus, frozenset[FindingStatus]] = MappingProxyType(
    {
        FindingStatus.DISCOVERED: frozenset(
            {
                FindingStatus.CONFIRMED,
                FindingStatus.FALSE_POSITIVE,
                FindingStatus.REMEDIATED,
            }
        ),
        FindingStatus.CONFIRMED: frozenset(
            {
                FindingStatus.REMEDIATED,
                FindingStatus.FALSE_POSITIVE,
            }
        ),
        FindingStatus.FALSE_POSITIVE: frozenset({FindingStatus.CONFIRMED}),
        FindingStatus.REMEDIATED: frozenset(),
    }
)

_STATUS_ORDER: tuple[FindingStatus, ...] = tuple(FindingStatus)


class InvalidFindingTransitionError(Exception):
    """Raised when a requested status change is not an allowed transition."""

    def __init__(self, current: FindingStatus, requested: FindingStatus) -> None:
        self.current = current
        self.requested = requested
        super().__init__(f"invalid finding status transition: {current.value} -> {requested.value}")


class FindingTransition(BaseModel):
    """The outcome of a validated status transition."""

    model_config = ConfigDict(frozen=True)

    previous_status: FindingStatus
    new_status: FindingStatus


class FindingLifecycle:
    """Validates and applies finding status transitions."""

    def __init__(
        self,
        transitions: Mapping[FindingStatus, frozenset[FindingStatus]] = ALLOWED_TRANSITIONS,
    ) -> None:
        self._transitions = transitions

    def allowed_transitions(self, current: FindingStatus) -> tuple[FindingStatus, ...]:
        """Return the statuses reachable from ``current`` in a stable order."""
        current = FindingStatus(current)
        targets = self._transitions.get(current, frozenset())
        return tuple(status for status in _STATUS_ORDER if status in targets)

    def can_transition(self, current: FindingStatus, requested: FindingStatus) -> bool:
        current = FindingStatus(current)
        requested = FindingStatus(requested)
        return requested in self._transitions.get(current, frozenset())

    def is_terminal(self, status: FindingStatus) -> bool:
        return not self.allowed_transitions(status)

    def transition(
        self,
        current: FindingStatus,
        requested: FindingStatus,
    ) -> FindingTransition:
        """Validate ``current -> requested`` and return the resulting transition.

        Raises ``InvalidFindingTransitionError`` for any transition that is not
        explicitly allowed, including transitions to the same status. The
        caller's current status is never modified.
        """
        current = FindingStatus(current)
        requested = FindingStatus(requested)

        if not self.can_transition(current, requested):
            raise InvalidFindingTransitionError(current, requested)

        return FindingTransition(previous_status=current, new_status=requested)
