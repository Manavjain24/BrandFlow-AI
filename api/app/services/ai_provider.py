"""AI review provider interface (FR-AI-1/4, architecture.md ADR-5).

The provider produces the five subjective 0–100 scores and improvement
suggestions. Two implementations:

- HeuristicProvider (default): deterministic scoring from the brand's own
  signals. Not a test double — it is the shipped fallback, so dev, tests,
  CI, and the demo all run with no external API or key, and it stays the
  floor if the Claude adapter is ever unavailable.
- ClaudeAIProvider: the real LLM adapter, selected only when AI_PROVIDER=claude.

Readability is NOT produced here — it is computed deterministically in
ai_review.py so it survives provider failure (FR-AI-2/3).
"""

import hashlib
from dataclasses import dataclass
from typing import Protocol

from app.core.settings import settings
from app.models import Brand


@dataclass(frozen=True)
class AIProviderResult:
    brand_consistency: int
    originality: int
    tone_match: int
    cta_quality: int
    audience_match: int
    suggestions: list[str]
    model: str


class AIProvider(Protocol):
    name: str

    def score(self, brand: Brand, title: str, body: str) -> AIProviderResult: ...


def _has_preferred_cta(body: str, brand: Brand) -> bool:
    lowered = body.lower()
    return any(cta.lower() in lowered for cta in brand.preferred_ctas)


def _forbidden_hits(text: str, brand: Brand) -> int:
    lowered = text.lower()
    return sum(1 for word in brand.forbidden_words if word.lower() in lowered)


class HeuristicProvider:
    """Deterministic scoring — stable per content, driven by the brand's own
    signals (forbidden words, CTA presence) so results are explainable and
    tests are repeatable."""

    name = "heuristic"

    def score(self, brand: Brand, title: str, body: str) -> AIProviderResult:
        seed = int(
            hashlib.sha256(f"{title}\n{body}".encode()).hexdigest(),
            16,
        )

        def band(index: int, low: int = 58, high: int = 92) -> int:
            return low + (seed >> (index * 6)) % (high - low)

        forbidden = _forbidden_hits(f"{title} {body}", brand)
        has_cta = _has_preferred_cta(body, brand)
        cta_expected = bool(brand.preferred_ctas)

        brand_consistency = max(20, band(1) - 18 * forbidden)
        cta_quality = (88 if has_cta else 44) if cta_expected else band(4)

        suggestions: list[str] = []
        if forbidden:
            suggestions.append("Remove off-brand wording flagged below.")
        if cta_expected and not has_cta:
            example = brand.preferred_ctas[0]
            suggestions.append(f'Add a clear call to action, e.g. "{example}".')
        if len(body.split()) < 20:
            suggestions.append("Expand the body — it reads thin for social copy.")
        suggestions.append("Tighten the opening line to hook the target audience.")

        return AIProviderResult(
            brand_consistency=brand_consistency,
            originality=band(2),
            tone_match=band(3),
            cta_quality=cta_quality,
            audience_match=band(5),
            suggestions=suggestions[:5],
            model="heuristic-v1",
        )


class ClaudeAIProvider:
    """Real provider using the Anthropic Messages API (Claude Opus 4.8) with a
    strict JSON schema. Selected only when AI_PROVIDER=claude and a key is
    present; the import is lazy so `anthropic` is not required for dev/tests."""

    name = "claude"
    MODEL = "claude-opus-4-8"

    def score(self, brand: Brand, title: str, body: str) -> AIProviderResult:
        import anthropic

        client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from env
        schema = {
            "type": "object",
            "properties": {
                "brand_consistency": {"type": "integer"},
                "originality": {"type": "integer"},
                "tone_match": {"type": "integer"},
                "cta_quality": {"type": "integer"},
                "audience_match": {"type": "integer"},
                "suggestions": {"type": "array", "items": {"type": "string"}},
            },
            "required": [
                "brand_consistency",
                "originality",
                "tone_match",
                "cta_quality",
                "audience_match",
                "suggestions",
            ],
            "additionalProperties": False,
        }
        prompt = (
            f"You are reviewing marketing content for the brand \"{brand.name}\".\n"
            f"Industry: {brand.industry}\n"
            f"Target audience: {brand.target_audience}\n"
            f"Tone of voice: {brand.tone_of_voice}\n"
            f"Mission: {brand.mission or 'n/a'}\n"
            f"Preferred CTAs: {', '.join(brand.preferred_ctas) or 'none'}\n\n"
            f"Content title: {title}\n"
            f"Content body:\n{body}\n\n"
            "Score each dimension 0-100 (higher is better) for how well this "
            "content fits the brand, and give 3-5 short, concrete improvement "
            "suggestions. Return JSON only."
        )
        message = client.messages.create(
            model=self.MODEL,
            max_tokens=1024,
            output_config={"format": {"type": "json_schema", "schema": schema}},
            messages=[{"role": "user", "content": prompt}],
        )
        import json

        text = next(block.text for block in message.content if block.type == "text")
        data = json.loads(text)

        def clamp(value: int) -> int:
            return max(0, min(100, int(value)))

        return AIProviderResult(
            brand_consistency=clamp(data["brand_consistency"]),
            originality=clamp(data["originality"]),
            tone_match=clamp(data["tone_match"]),
            cta_quality=clamp(data["cta_quality"]),
            audience_match=clamp(data["audience_match"]),
            suggestions=[str(s) for s in data["suggestions"]][:5],
            model=self.MODEL,
        )


def _build_default_provider() -> AIProvider:
    # Anything other than the explicit opt-in falls back to the heuristic —
    # a typo in AI_PROVIDER should degrade to the safe default, not crash.
    if settings.ai_provider == "claude":
        return ClaudeAIProvider()
    return HeuristicProvider()


active_provider: AIProvider = _build_default_provider()


def get_ai_provider() -> AIProvider:
    return active_provider
