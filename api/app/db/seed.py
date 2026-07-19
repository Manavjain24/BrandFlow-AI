"""Demo seed data (database_design.md §5, plan.md M3 exit gate).

Idempotent: running twice does not duplicate. Produces one fully-profiled
brand, three users (admin/manager/creator), and a spread of content across
every type and status with realistic approval-event histories — enough for
the dashboard, analytics, and the trial demo to look alive.

Run:  python -m app.db.seed
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    ActivityLog,
    ApprovalEvent,
    Brand,
    BrandMember,
    Comment,
    ContentItem,
    ContentVersion,
    User,
)
from app.models.enums import BrandRole, ContentStatus, ContentType
from app.services import ai_review

DEMO_PASSWORD = "demo-pass-123"  # noqa: S105 — seed credential, documented in README

DEMO_USERS = [
    ("admin@brandflow.demo", "Sara Admin", BrandRole.ADMIN),
    ("manager@brandflow.demo", "Marco Manager", BrandRole.MANAGER),
    ("creator@brandflow.demo", "Priya Creator", BrandRole.CREATOR),
]


def _now() -> datetime:
    return datetime.now(UTC)


def _get_or_create_user(db: Session, email: str, name: str) -> User:
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, password_hash=hash_password(DEMO_PASSWORD), name=name)
        db.add(user)
        db.flush()
    return user


def _log(db: Session, brand_id: uuid.UUID, actor_id: uuid.UUID, action: str,
         entity_type: str, entity_id: uuid.UUID, when: datetime) -> None:
    entry = ActivityLog(
        brand_id=brand_id,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    entry.created_at = when
    db.add(entry)


def _transition(db: Session, content: ContentItem, actor_id: uuid.UUID,
                to_status: ContentStatus, when: datetime, note: str | None = None) -> None:
    """Record a status change as both an approval event and a log entry,
    mirroring how the M6 service will write the spine."""
    event = ApprovalEvent(
        content_id=content.id,
        brand_id=content.brand_id,
        actor_id=actor_id,
        from_status=content.status,
        to_status=to_status.value,
        note=note,
    )
    event.created_at = when
    db.add(event)
    _log(db, content.brand_id, actor_id, "content.transitioned", "content", content.id, when)
    content.status = to_status.value


def _content(db: Session, brand: Brand, author_id: uuid.UUID, *, title: str,
             content_type: ContentType, created_days_ago: int,
             expiry_at: datetime | None = None) -> ContentItem:
    created = _now() - timedelta(days=created_days_ago)
    item = ContentItem(
        brand_id=brand.id,
        title=title,
        body=f"Draft body for “{title}”. Replace with real copy.",
        content_type=content_type.value,
        status=ContentStatus.DRAFT.value,
        channel="Instagram",
        expiry_at=expiry_at,
        created_by=author_id,
    )
    item.created_at = created
    item.updated_at = created
    db.add(item)
    db.flush()
    # v1 snapshot at creation-for-review time.
    version = ContentVersion(
        content_id=item.id,
        version_number=1,
        title=item.title,
        body=item.body,
        created_by=author_id,
    )
    version.created_at = created
    db.add(version)
    db.flush()
    # Advisory AI review on the snapshot (heuristic provider — deterministic).
    ai_review.run_review(db, brand.id, version)
    _log(db, brand.id, author_id, "content.created", "content", item.id, created)
    return item


def seed(db: Session) -> None:
    if db.scalar(select(Brand).where(Brand.name == "Lumen Coffee Co.")):
        print("Seed already present; skipping.")
        return

    admin = _get_or_create_user(db, *DEMO_USERS[0][:2])
    manager = _get_or_create_user(db, *DEMO_USERS[1][:2])
    creator = _get_or_create_user(db, *DEMO_USERS[2][:2])

    brand = Brand(
        name="Lumen Coffee Co.",
        industry="Food & Beverage",
        target_audience="Urban professionals 25–40 who value ethical sourcing and design.",
        tone_of_voice="Warm, considered, a little witty. Never shouty.",
        mission="Make exceptional coffee an everyday ritual without compromise.",
        vision="A world where every cup is traceable to a fairly-paid grower.",
        personality="Crafted, honest, quietly confident.",
        guidelines="Lead with origin stories. Show the hands behind the beans. Avoid hype.",
        positioning="The specialty roaster for people who read the label.",
        usp="Single-origin, fully traceable, roasted to order.",
        competitors=["Blue Bottle", "Stumptown", "Intelligentsia"],
        products=["Single-origin beans", "Cold brew cans", "Subscription boxes"],
        services=["Wholesale supply", "Barista training"],
        forbidden_words=["cheap", "bargain", "instant"],
        preferred_ctas=["Taste the difference", "Meet the grower", "Start your ritual"],
        created_by=admin.id,
    )
    db.add(brand)
    db.flush()
    _log(db, brand.id, admin.id, "brand.created", "brand", brand.id, brand.created_at)

    for user, role in [(admin, BrandRole.ADMIN), (manager, BrandRole.MANAGER),
                       (creator, BrandRole.CREATOR)]:
        db.add(BrandMember(brand_id=brand.id, user_id=user.id, role=role.value))
        _log(db, brand.id, admin.id, "member.added", "user", user.id, brand.created_at)

    # A spread across every type and status, with plausible histories.
    now = _now()

    # 1–3: Published evergreen (full happy path, varying speeds).
    for idx, days in enumerate([28, 21, 14], start=1):
        item = _content(db, brand, creator.id, title=f"Origin story: Lot #{idx}",
                        content_type=ContentType.EVERGREEN, created_days_ago=days)
        _transition(db, item, creator.id, ContentStatus.IN_REVIEW, now - timedelta(days=days - 1))
        _transition(db, item, manager.id, ContentStatus.APPROVED, now - timedelta(days=days - 2),
                    note="On brand, ship it.")
        _transition(db, item, manager.id, ContentStatus.PUBLISHED, now - timedelta(days=days - 3))
        item.published_at = now - timedelta(days=days - 3)

    # 4–5: Published campaign, one after a revision round (bottleneck signal).
    camp = _content(db, brand, creator.id, title="Autumn subscription push",
                    content_type=ContentType.CAMPAIGN, created_days_ago=10)
    _transition(db, camp, creator.id, ContentStatus.IN_REVIEW, now - timedelta(days=9))
    _transition(db, camp, manager.id, ContentStatus.REVISION_REQUESTED, now - timedelta(days=8),
                note="Tighten the CTA; use a preferred one.")
    _transition(db, camp, creator.id, ContentStatus.IN_REVIEW, now - timedelta(days=6))
    _transition(db, camp, manager.id, ContentStatus.APPROVED, now - timedelta(days=5))
    _transition(db, camp, manager.id, ContentStatus.PUBLISHED, now - timedelta(days=4))
    camp.published_at = now - timedelta(days=4)
    db.add(Comment(content_id=camp.id, author_id=manager.id,
                   body="Great energy — just swap ‘bargain’ for a preferred CTA."))

    camp2 = _content(db, brand, creator.id, title="Holiday gift guide",
                     content_type=ContentType.CAMPAIGN, created_days_ago=7)
    _transition(db, camp2, creator.id, ContentStatus.IN_REVIEW, now - timedelta(days=6))
    _transition(db, camp2, manager.id, ContentStatus.APPROVED, now - timedelta(days=5))
    camp2.status = ContentStatus.SCHEDULED.value
    camp2.scheduled_for = now + timedelta(days=2)

    # 6–7: Trend content — one healthy, one escalating (expires within 24h).
    trend_ok = _content(db, brand, creator.id, title="Latte art challenge is trending",
                        content_type=ContentType.TREND, created_days_ago=2,
                        expiry_at=now + timedelta(days=4))
    _transition(db, trend_ok, creator.id, ContentStatus.IN_REVIEW, now - timedelta(days=1))

    trend_hot = _content(db, brand, creator.id, title="Viral cold-brew hack (react now)",
                        content_type=ContentType.TREND, created_days_ago=1,
                        expiry_at=now + timedelta(hours=18))
    _transition(db, trend_hot, creator.id, ContentStatus.IN_REVIEW, now - timedelta(hours=20))
    db.add(Comment(content_id=trend_hot.id, author_id=creator.id,
                   body="This one’s time-sensitive — can we fast-track?"))

    # 8: Rejected piece (terminal).
    rejected = _content(db, brand, creator.id, title="Competitor callout post",
                        content_type=ContentType.EVERGREEN, created_days_ago=12)
    _transition(db, rejected, creator.id, ContentStatus.IN_REVIEW, now - timedelta(days=11))
    _transition(db, rejected, manager.id, ContentStatus.REJECTED, now - timedelta(days=11),
                note="We don’t punch at competitors — off-brand.")

    # 9–11: Drafts and an in-review awaiting the manager (pending queue).
    _content(db, brand, creator.id, title="Barista spotlight: Nia",
             content_type=ContentType.EVERGREEN, created_days_ago=3)
    _content(db, brand, creator.id, title="New single-origin: Yirgacheffe",
             content_type=ContentType.EVERGREEN, created_days_ago=1)
    pending = _content(db, brand, creator.id, title="Wholesale partner feature",
                       content_type=ContentType.CAMPAIGN, created_days_ago=2)
    _transition(db, pending, creator.id, ContentStatus.IN_REVIEW, now - timedelta(hours=30))

    db.flush()
    counts = {
        "users": db.query(User).count(),
        "content_items": db.query(ContentItem).count(),
        "approval_events": db.query(ApprovalEvent).count(),
        "activity_logs": db.query(ActivityLog).count(),
    }
    print(f"Seeded brand 'Lumen Coffee Co.' — {counts}")
    print(f"Demo login: {DEMO_USERS[0][0]} / {DEMO_PASSWORD} (admin)")


def main() -> None:
    db = SessionLocal()
    try:
        seed(db)
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    main()
