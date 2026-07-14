"""Pure unit tests for the AI review's deterministic layer (FR-AI-2, NFR-9).

These functions are the review's floor value — they must produce correct
flags with no database and no LLM.
"""

from app.models import Brand
from app.services import ai_review


def _brand(**overrides) -> Brand:
    """A detached Brand instance — no session needed for the pure checks."""
    defaults = {
        "forbidden_words": [],
        "preferred_ctas": [],
    }
    return Brand(**{**defaults, **overrides})


# ---------------------------------------------------------------- forbidden words

def test_forbidden_words_flagged_case_insensitively() -> None:
    brand = _brand(forbidden_words=["cheap", "bargain"])
    findings = ai_review.forbidden_word_findings("A CHEAP win", "Real bargain inside", brand)
    values = {f["value"] for f in findings}
    assert values == {"cheap", "bargain"}
    assert all(f["source"] == "deterministic" and f["severity"] == "high" for f in findings)


def test_forbidden_words_respect_word_boundaries() -> None:
    brand = _brand(forbidden_words=["cheap"])
    # "cheaper" should not trip the "cheap" rule.
    assert ai_review.forbidden_word_findings("cheaper seats", "", brand) == []
    assert ai_review.forbidden_word_findings("it is cheap", "", brand)


def test_no_forbidden_words_configured() -> None:
    assert ai_review.forbidden_word_findings("anything goes", "cheap bargain", _brand()) == []


# ---------------------------------------------------------------- CTA presence

def test_cta_finding_when_none_present() -> None:
    brand = _brand(preferred_ctas=["Taste the difference", "Meet the grower"])
    finding = ai_review.cta_finding("Great coffee, no ask here.", brand)
    assert finding is not None
    assert finding["type"] == "missing_cta"


def test_cta_satisfied_when_preferred_present() -> None:
    brand = _brand(preferred_ctas=["Taste the difference"])
    assert ai_review.cta_finding("Come in and taste the difference today.", brand) is None


def test_cta_not_expected_without_preferred_ctas() -> None:
    assert ai_review.cta_finding("No CTA anywhere.", _brand()) is None


# ---------------------------------------------------------------- readability

def test_readability_returns_none_for_empty() -> None:
    assert ai_review.flesch_reading_ease("") is None
    assert ai_review.flesch_reading_ease("   ") is None


def test_readability_in_range_and_ordered() -> None:
    simple = ai_review.flesch_reading_ease("The cat sat. The dog ran. We had fun.")
    complex_text = ai_review.flesch_reading_ease(
        "Notwithstanding the aforementioned considerations, the organization's "
        "multifaceted operational infrastructure necessitates comprehensive evaluation."
    )
    assert simple is not None and complex_text is not None
    assert 0 <= complex_text <= 100
    assert 0 <= simple <= 100
    # Plain sentences read easier than dense ones.
    assert simple > complex_text


def test_syllable_counter_contract() -> None:
    # A vowel-group approximation: always >= 1, counts vowel runs, and drops a
    # silent trailing 'e'. Good enough for Flesch; not a perfect dictionary.
    assert ai_review._count_syllables("cat") == 1
    assert ai_review._count_syllables("banana") == 3
    assert ai_review._count_syllables("computer") == 3
    # Silent trailing 'e' does not add a syllable.
    assert ai_review._count_syllables("make") == 1
    # Never returns zero, even for words with no a/e/i/o/u.
    assert ai_review._count_syllables("rhythm") >= 1
