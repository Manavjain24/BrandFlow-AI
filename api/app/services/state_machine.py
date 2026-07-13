"""The approval state machine (FR-APPR-1/2, architecture.md ADR-4).

Pure module — no database, no framework. The single source of truth for
which transitions exist, who may perform them, and what they require.
Both the transitions endpoint and the tests read this table; adding a
state (e.g. client approval if assumption A8 validates) means adding
rows here plus a CHECK-constraint swap.
"""

from dataclasses import dataclass

from app.models.enums import ROLE_RANK, BrandRole, ContentStatus


@dataclass(frozen=True)
class TransitionRule:
    """Who may move content along this edge, and what the move needs."""

    min_role: BrandRole
    # The content's author may perform this regardless of `min_role`
    # (creators submit their own work).
    author_allowed: bool = False
    requires_note: bool = False


_SUBMIT = TransitionRule(min_role=BrandRole.MANAGER, author_allowed=True)
_REVIEW_DECISION = TransitionRule(min_role=BrandRole.MANAGER)
_REVIEW_DECISION_WITH_NOTE = TransitionRule(min_role=BrandRole.MANAGER, requires_note=True)

TRANSITIONS: dict[tuple[str, str], TransitionRule] = {
    # Submission (FR-APPR-1): author or manager+.
    (ContentStatus.DRAFT.value, ContentStatus.IN_REVIEW.value): _SUBMIT,
    (ContentStatus.REVISION_REQUESTED.value, ContentStatus.IN_REVIEW.value): _SUBMIT,
    # Review decisions (FR-APPR-4): manager+; feedback decisions need a note.
    (ContentStatus.IN_REVIEW.value, ContentStatus.APPROVED.value): _REVIEW_DECISION,
    (ContentStatus.IN_REVIEW.value, ContentStatus.REVISION_REQUESTED.value): (
        _REVIEW_DECISION_WITH_NOTE
    ),
    (ContentStatus.IN_REVIEW.value, ContentStatus.REJECTED.value): _REVIEW_DECISION_WITH_NOTE,
    # Publication (FR-APPR-8): manager+.
    (ContentStatus.APPROVED.value, ContentStatus.SCHEDULED.value): _REVIEW_DECISION,
    (ContentStatus.APPROVED.value, ContentStatus.PUBLISHED.value): _REVIEW_DECISION,
    (ContentStatus.SCHEDULED.value, ContentStatus.PUBLISHED.value): _REVIEW_DECISION,
    # REJECTED and PUBLISHED are terminal.
}


def rule_for(from_status: str, to_status: str) -> TransitionRule | None:
    return TRANSITIONS.get((from_status, to_status))


def is_permitted(rule: TransitionRule, role: str, *, is_author: bool) -> bool:
    if rule.author_allowed and is_author:
        return True
    return ROLE_RANK[role] >= ROLE_RANK[rule.min_role.value]


def available_targets(from_status: str, role: str, *, is_author: bool) -> list[str]:
    """Legal next states for this user — drives the UI's action buttons."""
    return [
        to_status
        for (source, to_status), rule in TRANSITIONS.items()
        if source == from_status and is_permitted(rule, role, is_author=is_author)
    ]
