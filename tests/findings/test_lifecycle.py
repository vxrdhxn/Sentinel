import itertools

import pytest
from pydantic import ValidationError

from backend.app.findings.lifecycle import (
    ALLOWED_TRANSITIONS,
    FindingLifecycle,
    FindingTransition,
    InvalidFindingTransitionError,
)
from backend.app.models.finding import FindingStatus

VALID_TRANSITIONS = {
    (FindingStatus.DISCOVERED, FindingStatus.CONFIRMED),
    (FindingStatus.DISCOVERED, FindingStatus.FALSE_POSITIVE),
    (FindingStatus.DISCOVERED, FindingStatus.REMEDIATED),
    (FindingStatus.CONFIRMED, FindingStatus.REMEDIATED),
    (FindingStatus.CONFIRMED, FindingStatus.FALSE_POSITIVE),
    (FindingStatus.FALSE_POSITIVE, FindingStatus.CONFIRMED),
}

ALL_PAIRS = set(itertools.product(FindingStatus, repeat=2))
INVALID_TRANSITIONS = ALL_PAIRS - VALID_TRANSITIONS


@pytest.fixture
def lifecycle() -> FindingLifecycle:
    return FindingLifecycle()


def test_every_status_has_transition_rules() -> None:
    assert set(ALLOWED_TRANSITIONS) == set(FindingStatus)


def test_transition_table_matches_specification() -> None:
    defined = {
        (current, target) for current, targets in ALLOWED_TRANSITIONS.items() for target in targets
    }

    assert defined == VALID_TRANSITIONS


def test_transition_table_is_read_only() -> None:
    with pytest.raises(TypeError):
        ALLOWED_TRANSITIONS[FindingStatus.REMEDIATED] = frozenset(  # type: ignore[index]
            {FindingStatus.DISCOVERED}
        )


@pytest.mark.parametrize(("current", "requested"), sorted(VALID_TRANSITIONS))
def test_valid_transitions_succeed(
    lifecycle: FindingLifecycle,
    current: FindingStatus,
    requested: FindingStatus,
) -> None:
    result = lifecycle.transition(current, requested)

    assert result == FindingTransition(previous_status=current, new_status=requested)
    assert lifecycle.can_transition(current, requested) is True


@pytest.mark.parametrize(("current", "requested"), sorted(INVALID_TRANSITIONS))
def test_invalid_transitions_are_rejected(
    lifecycle: FindingLifecycle,
    current: FindingStatus,
    requested: FindingStatus,
) -> None:
    assert lifecycle.can_transition(current, requested) is False

    with pytest.raises(InvalidFindingTransitionError) as exc_info:
        lifecycle.transition(current, requested)

    assert exc_info.value.current == current
    assert exc_info.value.requested == requested
    assert current.value in str(exc_info.value)
    assert requested.value in str(exc_info.value)


@pytest.mark.parametrize("status", list(FindingStatus))
def test_self_transitions_are_rejected(
    lifecycle: FindingLifecycle,
    status: FindingStatus,
) -> None:
    with pytest.raises(InvalidFindingTransitionError):
        lifecycle.transition(status, status)


def test_remediated_is_terminal(lifecycle: FindingLifecycle) -> None:
    assert lifecycle.is_terminal(FindingStatus.REMEDIATED) is True
    assert lifecycle.allowed_transitions(FindingStatus.REMEDIATED) == ()


@pytest.mark.parametrize(
    "status",
    [FindingStatus.DISCOVERED, FindingStatus.CONFIRMED, FindingStatus.FALSE_POSITIVE],
)
def test_non_remediated_statuses_are_not_terminal(
    lifecycle: FindingLifecycle,
    status: FindingStatus,
) -> None:
    assert lifecycle.is_terminal(status) is False


@pytest.mark.parametrize(
    ("current", "expected"),
    [
        (
            FindingStatus.DISCOVERED,
            (FindingStatus.CONFIRMED, FindingStatus.FALSE_POSITIVE, FindingStatus.REMEDIATED),
        ),
        (
            FindingStatus.CONFIRMED,
            (FindingStatus.FALSE_POSITIVE, FindingStatus.REMEDIATED),
        ),
        (FindingStatus.FALSE_POSITIVE, (FindingStatus.CONFIRMED,)),
        (FindingStatus.REMEDIATED, ()),
    ],
)
def test_allowed_transitions_are_deterministically_ordered(
    lifecycle: FindingLifecycle,
    current: FindingStatus,
    expected: tuple[FindingStatus, ...],
) -> None:
    assert lifecycle.allowed_transitions(current) == expected
    assert lifecycle.allowed_transitions(current) == lifecycle.allowed_transitions(current)


def test_accepts_raw_status_values(lifecycle: FindingLifecycle) -> None:
    result = lifecycle.transition("discovered", "confirmed")  # type: ignore[arg-type]

    assert result.previous_status is FindingStatus.DISCOVERED
    assert result.new_status is FindingStatus.CONFIRMED


def test_unknown_status_value_is_rejected(lifecycle: FindingLifecycle) -> None:
    with pytest.raises(ValueError):
        lifecycle.transition("discovered", "closed")  # type: ignore[arg-type]


def test_rejected_transition_preserves_current_status(lifecycle: FindingLifecycle) -> None:
    current = FindingStatus.REMEDIATED

    with pytest.raises(InvalidFindingTransitionError):
        lifecycle.transition(current, FindingStatus.CONFIRMED)

    assert current is FindingStatus.REMEDIATED


def test_false_positive_can_be_reopened_then_remediated(lifecycle: FindingLifecycle) -> None:
    status = FindingStatus.DISCOVERED

    for requested in (
        FindingStatus.FALSE_POSITIVE,
        FindingStatus.CONFIRMED,
        FindingStatus.REMEDIATED,
    ):
        status = lifecycle.transition(status, requested).new_status

    assert status is FindingStatus.REMEDIATED
    assert lifecycle.is_terminal(status)


def test_transition_result_is_immutable(lifecycle: FindingLifecycle) -> None:
    result = lifecycle.transition(FindingStatus.DISCOVERED, FindingStatus.CONFIRMED)

    with pytest.raises(ValidationError):
        result.new_status = FindingStatus.REMEDIATED  # type: ignore[misc]


def test_custom_transition_table_can_be_injected() -> None:
    lifecycle = FindingLifecycle(
        transitions={FindingStatus.DISCOVERED: frozenset({FindingStatus.REMEDIATED})}
    )

    assert lifecycle.can_transition(FindingStatus.DISCOVERED, FindingStatus.REMEDIATED)
    assert not lifecycle.can_transition(FindingStatus.DISCOVERED, FindingStatus.CONFIRMED)
    assert lifecycle.allowed_transitions(FindingStatus.CONFIRMED) == ()
