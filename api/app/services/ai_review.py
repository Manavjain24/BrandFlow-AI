"""AI brand review orchestration (FR-AI-1..4).

Advisory by construction: this never blocks a transition or approval. On
submit-for-review it runs deterministic checks (forbidden words, CTA
presence, readability) that ALWAYS produce value, then asks the provider for
the five subjective scores + suggestions. Provider failure degrades
gracefully — deterministic findings and the readability score still persist,
the review is marked failed, and the workflow proceeds regardless.
"""

import logging
import re
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import AIReview, Brand, ContentVersion
from app.models.enums import AIReviewStatus
from app.schemas.ai_review import AIReviewResponse, AIReviewScores
from app.services.ai_provider import AIProvider, get_ai_provider

logger = logging.getLogger("brandflow.ai_review")

_WORD_RE = re.compile(r"[A-Za-z']+")
_SENTENCE_RE = re.compile(r"[.!?]+")
_VOWELS = "aeiouy"


def _count_syllables(word: str) -> int:
    word = word.lower()
    count = 0
    prev_vowel = False
    for char in word:
        is_vowel = char in _VOWELS
        if is_vowel and not prev_vowel:
            count += 1
        prev_vowel = is_vowel
    if word.endswith("e") and count > 1:
        count -= 1
    return max(count, 1)


def flesch_reading_ease(text: str) -> int | None:
    """Standard Flesch reading-ease, clamped 0–100 (higher = easier). Pure and
    deterministic — the review's floor value when the LLM is unavailable."""
    words = _WORD_RE.findall(text)
    sentences = [s for s in _SENTENCE_RE.split(text) if s.strip()]
    if not words or not sentences:
        return None
    syllables = sum(_count_syllables(word) for word in words)
    score = (
        206.835
        - 1.015 * (len(words) / len(sentences))
        - 84.6 * (syllables / len(words))
    )
    return max(0, min(100, round(score)))


def forbidden_word_findings(title: str, body: str, brand: Brand) -> list[dict]:
    text = f"{title} {body}".lower()
    findings: list[dict] = []
    for word in brand.forbidden_words:
        if re.search(rf"\b{re.escape(word.lower())}\b", text):
            findings.append(
                {
                    "type": "forbidden_word",
                    "value": word,
                    "message": f'Contains the forbidden word "{word}".',
                    "severity": "high",
                    "source": "deterministic",
                }
            )
    return findings


def cta_finding(body: str, brand: Brand) -> dict | None:
    if not brand.preferred_ctas:
        return None
    lowered = body.lower()
    if any(cta.lower() in lowered for cta in brand.preferred_ctas):
        return None
    return {
        "type": "missing_cta",
        "message": "None of the brand's preferred calls to action appear.",
        "severity": "medium",
        "source": "deterministic",
    }


def _now() -> datetime:
    return datetime.now(UTC)


def run_review(
    db: Session,
    content_brand_id: uuid.UUID,
    version: ContentVersion,
    provider: AIProvider | None = None,
) -> AIReview:
    """Create (or refresh) the review for a version and populate it. Never
    raises — a provider failure is captured, not propagated (FR-AI-3)."""
    provider = provider or get_ai_provider()
    brand = db.get(Brand, content_brand_id)

    review = db.scalar(
        select(AIReview).where(AIReview.content_version_id == version.id)
    )
    if review is None:
        review = AIReview(content_version_id=version.id)
        db.add(review)

    # Deterministic layer — always runs, always persists.
    findings = forbidden_word_findings(version.title, version.body, brand)
    cta = cta_finding(version.body, brand)
    if cta is not None:
        findings.append(cta)
    review.findings = findings
    review.readability = flesch_reading_ease(version.body)
    review.suggestions = []
    review.error = None

    # Advisory LLM layer — failure degrades gracefully.
    try:
        result = provider.score(brand, version.title, version.body)
        review.brand_consistency = result.brand_consistency
        review.originality = result.originality
        review.tone_match = result.tone_match
        review.cta_quality = result.cta_quality
        review.audience_match = result.audience_match
        review.suggestions = result.suggestions
        review.model = result.model
        review.status = AIReviewStatus.COMPLETE.value
    except Exception as exc:  # noqa: BLE001 — advisory: never block the workflow
        logger.warning("AI review provider failed for version %s: %s", version.id, exc)
        review.status = AIReviewStatus.FAILED.value
        review.error = "AI review is temporarily unavailable."
        review.brand_consistency = None
        review.originality = None
        review.tone_match = None
        review.cta_quality = None
        review.audience_match = None

    review.completed_at = _now()
    db.flush()
    return review


def to_response(review: AIReview) -> AIReviewResponse:
    return AIReviewResponse(
        id=review.id,
        content_version_id=review.content_version_id,
        status=AIReviewStatus(review.status),
        scores=AIReviewScores(
            brand_consistency=review.brand_consistency,
            originality=review.originality,
            tone_match=review.tone_match,
            readability=review.readability,
            cta_quality=review.cta_quality,
            audience_match=review.audience_match,
        ),
        findings=review.findings,
        suggestions=review.suggestions,
        model=review.model,
        error=review.error,
        created_at=review.created_at,
        completed_at=review.completed_at,
    )


def _latest_version(db: Session, content_id: uuid.UUID) -> ContentVersion:
    version = db.scalar(
        select(ContentVersion)
        .where(ContentVersion.content_id == content_id)
        .order_by(ContentVersion.version_number.desc())
        .limit(1)
    )
    if version is None:
        raise NotFoundError("No submitted version to review yet")
    return version


def get_review_for_content(db: Session, content_id: uuid.UUID) -> AIReviewResponse:
    version = _latest_version(db, content_id)
    review = db.scalar(
        select(AIReview).where(AIReview.content_version_id == version.id)
    )
    if review is None:
        raise NotFoundError("This version has not been reviewed")
    return to_response(review)


def get_review_for_version(
    db: Session, content_id: uuid.UUID, version_id: uuid.UUID
) -> AIReviewResponse:
    version = db.scalar(
        select(ContentVersion).where(
            ContentVersion.id == version_id, ContentVersion.content_id == content_id
        )
    )
    if version is None:
        raise NotFoundError("Version not found")
    review = db.scalar(
        select(AIReview).where(AIReview.content_version_id == version_id)
    )
    if review is None:
        raise NotFoundError("This version has not been reviewed")
    return to_response(review)


def retry_review(
    db: Session, content_brand_id: uuid.UUID, content_id: uuid.UUID
) -> AIReviewResponse:
    version = _latest_version(db, content_id)
    review = run_review(db, content_brand_id, version)
    return to_response(review)
