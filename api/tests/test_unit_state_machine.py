"""Pure unit tests for the approval state machine (FR-APPR-1/2, NFR-9).

No DB, no HTTP — exercises the transition table directly so the legal-edge
matrix and role rules are locked down independently of the API layer.
"""

import pytest

from app.models.enums import BrandRole, ContentStatus
from app.services import state_machine

ALL = [s.value for s in ContentStatus]
D = ContentStatus


@pytest.mark.parametrize(
    ("frm", "to", "exists"),
    [
        (D.DRAFT.value, D.IN_REVIEW.value, True),
        (D.REVISION_REQUESTED.value, D.IN_REVIEW.value, True),
        (D.IN_REVIEW.value, D.APPROVED.value, True),
        (D.IN_REVIEW.value, D.REVISION_REQUESTED.value, True),
        (D.IN_REVIEW.value, D.REJECTED.value, True),
        (D.APPROVED.value, D.SCHEDULED.value, True),
        (D.APPROVED.value, D.PUBLISHED.value, True),
        (D.SCHEDULED.value, D.PUBLISHED.value, True),
        # Illegal jumps.
        (D.DRAFT.value, D.APPROVED.value, False),
        (D.DRAFT.value, D.PUBLISHED.value, False),
        (D.REJECTED.value, D.IN_REVIEW.value, False),
        (D.PUBLISHED.value, D.DRAFT.value, False),
        (D.IN_REVIEW.value, D.SCHEDULED.value, False),
    ],
)
def test_transition_existence(frm: str, to: str, exists: bool) -> None:
    assert (state_machine.rule_for(frm, to) is not None) is exists


def test_rejected_and_published_are_terminal() -> None:
    for terminal in (D.REJECTED.value, D.PUBLISHED.value):
        assert all(state_machine.rule_for(terminal, target) is None for target in ALL)


def test_submit_allows_author_but_reviews_do_not() -> None:
    submit = state_machine.rule_for(D.DRAFT.value, D.IN_REVIEW.value)
    approve = state_machine.rule_for(D.IN_REVIEW.value, D.APPROVED.value)

    # A creator who authored the draft may submit it.
    assert state_machine.is_permitted(submit, BrandRole.CREATOR.value, is_author=True)
    # But a creator can never approve, author or not.
    assert not state_machine.is_permitted(approve, BrandRole.CREATOR.value, is_author=True)
    assert state_machine.is_permitted(approve, BrandRole.MANAGER.value, is_author=False)


def test_non_author_creator_cannot_submit() -> None:
    submit = state_machine.rule_for(D.DRAFT.value, D.IN_REVIEW.value)
    assert not state_machine.is_permitted(submit, BrandRole.CREATOR.value, is_author=False)
    # A manager can submit someone else's draft.
    assert state_machine.is_permitted(submit, BrandRole.MANAGER.value, is_author=False)


def test_revision_and_reject_require_notes() -> None:
    for target in (D.REVISION_REQUESTED.value, D.REJECTED.value):
        assert state_machine.rule_for(D.IN_REVIEW.value, target).requires_note
    assert not state_machine.rule_for(D.IN_REVIEW.value, D.APPROVED.value).requires_note


def test_available_targets_by_role() -> None:
    creator_from_draft = state_machine.available_targets(
        D.DRAFT.value, BrandRole.CREATOR.value, is_author=True
    )
    assert creator_from_draft == [D.IN_REVIEW.value]

    manager_in_review = state_machine.available_targets(
        D.IN_REVIEW.value, BrandRole.MANAGER.value, is_author=False
    )
    assert sorted(manager_in_review) == [
        D.APPROVED.value,
        D.REJECTED.value,
        D.REVISION_REQUESTED.value,
    ]

    creator_in_review = state_machine.available_targets(
        D.IN_REVIEW.value, BrandRole.CREATOR.value, is_author=True
    )
    assert creator_in_review == []
